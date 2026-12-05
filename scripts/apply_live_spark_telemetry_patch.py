#!/usr/bin/env python3
"""Idempotently wire live Spark UI + query progress into existing AirPulse jobs/routes."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def update_job(relative: str, job_key: str, port: int) -> None:
    path = ROOT / relative
    text = path.read_text(encoding="utf-8")
    # Jobs are launched as file paths (python spark/jobs/<job>.py), so Python's
    # sys.path starts at spark/jobs rather than the repository root. Bootstrap
    # the root explicitly before importing the shared telemetry package.
    bootstrap_import = (
        "import sys as _airpulse_sys\n"
        "from pathlib import Path as _airpulse_Path\n"
        "_airpulse_sys.path.insert(0, str(_airpulse_Path(__file__).resolve().parents[2]))\n"
        "from spark.telemetry import start_telemetry_poller"
    )
    import_pattern = r"(?:import sys as _airpulse_sys\nfrom pathlib import Path as _airpulse_Path\n_airpulse_sys\.path\.insert\(0, str\(_airpulse_Path\(__file__\)\.resolve\(\)\.parents\[2\]\)\)\n)?from spark\.telemetry import start_telemetry_poller"
    if re.search(import_pattern, text):
        text = re.sub(import_pattern, bootstrap_import, text, count=1)
    else:
        # Add bootstrap after the PySpark import block's first simple import line.
        match = re.search(r"^(from pyspark\.sql import .*|from pyspark\.sql\.types import \()", text, re.M)
        if not match:
            raise RuntimeError(f"Cannot locate PySpark imports in {relative}")
        text = text[:match.end()] + "\n" + bootstrap_import + text[match.end():]
    app_names = {
        "m8": "AirPulse-M8-Kafka-Streaming",
        "m10": "AirPulse-M10-Event-Time-Windows",
        "m11": "AirPulse-M11-Persistence",
    }
    app_name = app_names[job_key]
    marker = f'.appName("{app_name}")'
    if marker not in text:
        raise RuntimeError(f"Cannot locate Spark app name in {relative}")
    # Only replace this application's disabled UI setting.
    start = text.index(marker)
    tail = text[start:]
    tail = tail.replace(
        '.config("spark.ui.enabled", "false")',
        f'.config("spark.ui.enabled", "true")\n        .config("spark.ui.port", "{port}")\n        .config("spark.port.maxRetries", "0")',
        1,
    )
    if '.config("spark.ui.enabled", "true")' not in tail:
        raise RuntimeError(f"Could not enable Spark UI in {relative}")
    text = text[:start] + tail
    call = f'    start_telemetry_poller(query, "{job_key}")\n'
    if call.strip() not in text:
        marker2 = "    try:\n        query.awaitTermination()"
        if marker2 not in text:
            raise RuntimeError(f"Cannot locate query.awaitTermination() in {relative}")
        text = text.replace(marker2, call + marker2, 1)
    path.write_text(text, encoding="utf-8")
    print(f"[PATCHED] {relative}: Spark UI :{port}, progress file {job_key}.json")


def update_routes() -> None:
    path = ROOT / "backend/app/api/routes.py"
    text = path.read_text(encoding="utf-8")
    import_line = "from backend.app.services.spark_telemetry import spark_telemetry_snapshot"
    if import_line not in text:
        anchor = "from backend.app.services.observability import pdc_snapshot, system_snapshot"
        if anchor not in text:
            raise RuntimeError("Cannot locate observability imports in routes.py")
        text = text.replace(anchor, anchor + "\n" + import_line, 1)
    route = '\n\n@router.get("/spark-telemetry")\ndef spark_telemetry():\n    """Return live Spark UI counters and latest Structured Streaming progress."""\n    return spark_telemetry_snapshot()\n'
    if '@router.get("/spark-telemetry")' not in text:
        anchor = '\n\n@router.get("/system")'
        if anchor not in text:
            raise RuntimeError("Cannot locate /system route in routes.py")
        text = text.replace(anchor, route + anchor, 1)
    path.write_text(text, encoding="utf-8")
    print("[PATCHED] backend/app/api/routes.py: GET /api/v1/spark-telemetry")



def update_styles() -> None:
    path = ROOT / "frontend/src/styles/m18.css"
    if not path.exists():
        print("[SKIP] frontend/src/styles/m18.css not found; telemetry remains functional without added card styling")
        return
    text = path.read_text(encoding="utf-8")
    marker = "/* AirPulse live Spark telemetry patch */"
    if marker not in text:
        styles = r"""

/* AirPulse live Spark telemetry patch */
.m20-live-summary { display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px 18px; margin:14px 0 18px; color:var(--muted, #8792a2); font-size:12px; }
.m20-live-summary span { display:inline-flex; align-items:center; gap:7px; }
.m20-spark-job-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr)); gap:14px; }
.m20-spark-job { min-width:0; padding:16px; border:1px solid var(--border, #2b3442); border-radius:12px; background:var(--surface, rgba(255,255,255,.02)); }
.m20-spark-job-head { display:flex; align-items:flex-start; justify-content:space-between; gap:12px; }
.m20-spark-job-head h3 { margin:0 0 4px; font-size:15px; }
.m20-spark-job-head small,.m20-spark-app,.m20-spark-note { color:var(--muted, #8792a2); font-size:12px; }
.m20-spark-app { overflow-wrap:anywhere; margin:12px 0 0; }
.m20-spark-metrics { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin-top:14px; }
.m20-live-metric { min-width:0; padding:11px; border-radius:9px; background:var(--panel, rgba(127,127,127,.08)); }
.m20-live-metric span,.m20-live-metric small { display:block; color:var(--muted, #8792a2); font-size:11px; }
.m20-live-metric strong { display:block; margin:5px 0; overflow-wrap:anywhere; font-size:17px; }
.m20-live-metric small { line-height:1.45; }
.m20-spark-note { margin:12px 0 0; }
@media (max-width:560px) { .m20-spark-metrics { grid-template-columns:1fr; } .m20-spark-job { padding:12px; } }
"""
        path.write_text(text + styles, encoding="utf-8")
        print("[PATCHED] frontend/src/styles/m18.css: live telemetry cards")
    else:
        print("[OK] telemetry styles already present")


def main() -> None:
    update_job("spark/jobs/m8_streaming.py", "m8", 4040)
    update_job("spark/jobs/m10_windows.py", "m10", 4041)
    update_job("spark/jobs/m11_persistence.py", "m11", 4042)
    update_routes()
    update_styles()
    print("Patch applied. Existing database and checkpoints were not modified.")


if __name__ == "__main__":
    main()
