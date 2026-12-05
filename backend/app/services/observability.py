"""Read measured benchmark artifacts and report conservative service health."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def load_benchmark_summaries(project_root: Path | None = None) -> list[dict[str, Any]]:
    """Load valid M19 summary.json artifacts; never synthesize benchmark values."""
    root = project_root or PROJECT_ROOT
    benchmark_root = root / "data" / "benchmarks"
    summaries: list[dict[str, Any]] = []
    if not benchmark_root.is_dir():
        return summaries

    for path in benchmark_root.glob("m19-*/summary.json"):
        try:
            with path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if not isinstance(payload, dict) or not payload.get("run_id"):
                continue
            payload["artifact_file"] = path.relative_to(root).as_posix()
            summaries.append(payload)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
            # An incomplete/invalid run is not exposed as a measured benchmark.
            continue

    summaries.sort(key=lambda item: str(item.get("created_at_utc") or item.get("run_id") or ""), reverse=True)
    return summaries


def pdc_snapshot(project_root: Path | None = None) -> dict[str, Any]:
    items = load_benchmark_summaries(project_root)
    return {
        "benchmark_artifacts_available": bool(items),
        "items": items,
        "latest_run_id": items[0].get("run_id") if items else None,
        "note": (
            "Values are read from saved M19 benchmark summary artifacts. Fixture rows are not real air-quality observations."
            if items
            else "No valid M19 summary.json benchmark artifacts were found under data/benchmarks/m19-*/."
        ),
    }


def system_snapshot(repository: Any) -> dict[str, Any]:
    """Return only checks supported by the running API/repository; unknown stays unknown."""
    try:
        database_available = bool(repository.database_available())
    except Exception:  # A failed health probe must be represented, not hidden.
        database_available = False

    components = {
        "api": "available",
        "database": "available" if database_available else "unavailable",
        "kafka": "unknown",
        "spark": "unknown",
        "collector": "unknown",
        "websocket": "unknown",
    }
    details = {
        "api": {"status": "available", "basis": "This system-health request was served by the FastAPI application."},
        "database": {
            "status": components["database"],
            "basis": "SQLiteRepository.database_available() live probe.",
        },
        "kafka": {"status": "unknown", "basis": "No live Kafka broker probe is configured."},
        "spark": {"status": "unknown", "basis": "No active Spark application probe is configured."},
        "collector": {"status": "unknown", "basis": "No collector heartbeat/last-success probe is configured."},
        "websocket": {"status": "unknown", "basis": "No active WebSocket connection/heartbeat metric is exposed."},
    }
    return {
        "components": components,
        "details": details,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Unknown means no live probe is available; it does not mean the component is down.",
    }
