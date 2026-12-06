"""Read-only live telemetry from local Spark UIs and Structured Streaming progress files."""
from __future__ import annotations

import ast
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
TELEMETRY_DIR = ROOT / "data" / "telemetry"
TELEMETRY_STALE_AFTER_SECONDS = 30
PROGRESS_STALE_AFTER_SECONDS = 30
APPS = (
    {"key": "m8", "name": "M8 Kafka validation", "port": 4040},
    {"key": "m10", "name": "M10 event-time windows", "port": 4041},
    {"key": "m11", "name": "M11 persistence", "port": 4042},
)


def _get_json(url: str, timeout: float = 2.8) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _read_progress(key: str) -> dict[str, Any] | None:
    path = TELEMETRY_DIR / f"{key}.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            return None

        # Backward compatibility: older poller versions wrote Python dict repr
        # into progress_raw instead of storing the progress object as JSON.
        raw = value.get("progress_raw")
        if isinstance(raw, str):
            parsed = None
            try:
                candidate = json.loads(raw)
                parsed = candidate if isinstance(candidate, dict) else None
            except json.JSONDecodeError:
                try:
                    candidate = ast.literal_eval(raw)
                    parsed = candidate if isinstance(candidate, dict) else None
                except (ValueError, SyntaxError):
                    parsed = None
            if parsed:
                value.update(parsed)
                value.pop("progress_raw", None)
        return value
    except (OSError, json.JSONDecodeError):
        return None


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _spark_app(port: int) -> dict[str, Any]:
    host = (
        os.getenv("AIRPULSE_SPARK_UI_HOST")
        or os.getenv("SPARK_LOCAL_IP")
        or "127.0.0.1"
    ).strip()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    base = f"http://{host}:{port}"
    try:
        apps = _get_json(f"{base}/api/v1/applications?status=running")
        if not isinstance(apps, list) or not apps:
            return {"available": True, "active": False, "note": "Spark UI is reachable; no active application is listed."}
        app = apps[0]
        app_id = app.get("id")
        if not app_id:
            return {"available": True, "active": True, "application": app, "note": "Spark application ID was not returned."}
        jobs = _get_json(f"{base}/api/v1/applications/{app_id}/jobs")
        stages = _get_json(f"{base}/api/v1/applications/{app_id}/stages")
        executors = _get_json(f"{base}/api/v1/applications/{app_id}/executors")
        job_rows = jobs if isinstance(jobs, list) else []
        stage_rows = stages if isinstance(stages, list) else []
        executor_rows = executors if isinstance(executors, list) else []
        task_total = sum(int(row.get("numTasks", 0) or 0) for row in stage_rows)
        task_completed = sum(int(row.get("numCompleteTasks", 0) or 0) for row in stage_rows)
        task_active = sum(int(row.get("numActiveTasks", 0) or 0) for row in stage_rows)
        return {
            "available": True,
            "active": True,
            "application": {"id": app_id, "name": app.get("name"), "attempts": app.get("attempts", [])},
            "jobs": {
                "total": len(job_rows),
                "running": sum(row.get("status") == "RUNNING" for row in job_rows),
                "succeeded": sum(row.get("status") == "SUCCEEDED" for row in job_rows),
                "failed": sum(row.get("status") == "FAILED" for row in job_rows),
            },
            "stages": {
                "total": len(stage_rows),
                "active": sum(row.get("status") == "ACTIVE" for row in stage_rows),
                "complete": sum(row.get("status") == "COMPLETE" for row in stage_rows),
                "failed": sum(row.get("status") == "FAILED" for row in stage_rows),
            },
            "tasks": {"total": task_total, "completed": task_completed, "active": task_active},
            "executors": len([row for row in executor_rows if row.get("id") != "driver"]),
        }
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        return {"available": False, "active": False, "note": f"Spark UI not reachable on port {port}: {type(exc).__name__}"}


def _batch(progress: dict[str, Any] | None, now: datetime | None = None) -> dict[str, Any]:
    if not progress:
        return {"available": False, "note": "No query progress snapshot has been written yet."}

    observed_at = _parse_time(progress.get("observed_at_utc"))
    if observed_at is None:
        return {
            "available": False,
            "stale": True,
            "last_batch_id": progress.get("batchId"),
            "last_batch_timestamp": progress.get("timestamp"),
            "note": "Query snapshot has no valid capture time; current Spark state cannot be verified.",
        }

    observed = now or datetime.now(timezone.utc)
    heartbeat_age = max(0, int((observed - observed_at).total_seconds()))
    if heartbeat_age > TELEMETRY_STALE_AFTER_SECONDS:
        return {
            "available": False,
            "stale": True,
            "last_batch_id": progress.get("batchId"),
            "last_batch_timestamp": progress.get("timestamp"),
            "last_observed_at_utc": observed_at.isoformat(),
            "age_seconds": heartbeat_age,
            "note": f"Spark query snapshot is stale ({heartbeat_age} seconds old); current query state is unavailable.",
        }

    batch_at = _parse_time(progress.get("timestamp"))
    batch_age = max(0, int((observed - batch_at).total_seconds())) if batch_at else None
    batch_fresh = batch_age is not None and batch_age <= PROGRESS_STALE_AFTER_SECONDS
    duration = progress.get("durationMs") or {}
    result = {
        "available": True,
        "stale": False,
        "batch_fresh": batch_fresh,
        "query_id": progress.get("id"),
        "run_id": progress.get("runId"),
        "name": progress.get("name"),
        "batch_id": progress.get("batchId"),
        "timestamp": progress.get("timestamp"),
        "last_observed_at_utc": observed_at.isoformat(),
        "age_seconds": heartbeat_age,
        "batch_age_seconds": batch_age,
        "event_time": progress.get("eventTime"),
        "state_operators": progress.get("stateOperators"),
        "sources": progress.get("sources"),
        "sinks": progress.get("sink"),
    }
    if batch_fresh:
        result.update({
            "input_rows_per_second": progress.get("inputRowsPerSecond"),
            "processed_rows_per_second": progress.get("processedRowsPerSecond"),
            "num_input_rows": progress.get("numInputRows"),
            "trigger_execution_ms": duration.get("triggerExecution"),
            "add_batch_ms": duration.get("addBatch"),
            "latest_offset_ms": duration.get("latestOffset"),
        })
    else:
        result["note"] = (
            f"Query heartbeat is current; the last micro-batch is "
            f"{batch_age if batch_age is not None else 'undated'} seconds old, "
            "so its rates are not shown as current."
        )
    return result


def spark_telemetry_snapshot() -> dict[str, Any]:
    items = []
    for config in APPS:
        ui = _spark_app(config["port"])
        progress = _read_progress(config["key"])
        streaming = _batch(progress)
        query_status = (progress or {}).get("query_status", "unknown")
        if streaming.get("stale"):
            query_status = "stale"
        items.append({
            **config,
            "ui": ui,
            "streaming": streaming,
            "query_status": query_status,
        })
    return {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "items": items,
        "note": "Spark query snapshots expire after 30 seconds without a poller heartbeat. Batch rates are shown only while the last batch is fresh.",
    }
