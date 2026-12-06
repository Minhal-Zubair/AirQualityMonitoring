"""Persist latest Structured Streaming progress without changing query/checkpoint semantics."""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "telemetry"
LOGGER = logging.getLogger("airpulse.spark.telemetry")


def _progress_dict(progress: Any) -> dict[str, Any] | None:
    """Normalize PySpark progress across versions (dict or StreamingQueryProgress)."""
    if isinstance(progress, dict):
        return progress

    raw = getattr(progress, "json", None)
    if raw is None:
        raw = progress if isinstance(progress, str) else None

    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            LOGGER.warning("Spark returned unparseable streaming progress")
    return None


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
    temporary.replace(path)


def start_telemetry_poller(query: Any, job_key: str, interval_seconds: float = 2.0) -> None:
    """Poll Spark's public query progress/status APIs in a daemon thread."""
    target = OUTPUT / f"{job_key}.json"

    def poll() -> None:
        while True:
            try:
                progress = query.lastProgress
                status = query.status
                captured_at = datetime.now(timezone.utc).isoformat()
                payload: dict[str, Any] = {
                    "job": job_key,
                    "query_status": "active" if query.isActive else "inactive",
                    "status": status,
                    "observed_at_utc": captured_at,
                }
                parsed = _progress_dict(progress) if progress is not None else None
                if parsed is not None:
                    payload.update(parsed)
                payload["observed_at_utc"] = captured_at
                _atomic_write(target, payload)
                if not query.isActive:
                    break
            except Exception:
                LOGGER.exception("Unable to capture %s streaming progress", job_key)
            time.sleep(interval_seconds)

    threading.Thread(target=poll, name=f"{job_key}-telemetry", daemon=True).start()
