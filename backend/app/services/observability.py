"""Read measured benchmark artifacts and report conservative service health."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
import os

from backend.app.services.spark_telemetry import spark_telemetry_snapshot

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




def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _probe_kafka() -> dict[str, Any]:
    servers = os.getenv("AIRPULSE_KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    try:
        from kafka.admin import KafkaAdminClient
    except ImportError:
        return {"status": "unknown", "basis": "Kafka probe unavailable: kafka-python is not installed in the API environment.", "metrics": {"bootstrap_servers": servers}}
    client = None
    try:
        client = KafkaAdminClient(
            bootstrap_servers=servers,
            request_timeout_ms=1800,
            api_version_auto_timeout_ms=1800,
            client_id="airpulse-m20-health",
        )
        cluster = client.describe_cluster()
        brokers = cluster.get("brokers", []) if isinstance(cluster, dict) else []
        return {
            "status": "available" if brokers else "degraded",
            "basis": "KafkaAdminClient successfully contacted the configured broker and described the cluster.",
            "metrics": {"bootstrap_servers": servers, "broker_count": len(brokers)},
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "basis": f"Kafka broker connection probe failed ({type(exc).__name__}).",
            "metrics": {"bootstrap_servers": servers},
        }
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def _probe_collector(repository: Any, now: datetime) -> dict[str, Any]:
    method = getattr(repository, "source_logs", None)
    if not callable(method):
        return {"status": "unknown", "basis": "Repository does not expose persisted collector source logs."}
    try:
        items, summary = method(limit=1)
    except Exception as exc:
        return {"status": "unknown", "basis": f"Collector log probe failed ({type(exc).__name__})."}
    if not summary.get("table_available"):
        return {"status": "unknown", "basis": "SQLite source_logs table is not available; collector activity cannot be verified."}
    latest = items[0] if items else None
    last_success = summary.get("last_success_at_utc")
    last_dt = _parse_time(last_success)
    age_seconds = max(0, int((now - last_dt).total_seconds())) if last_dt else None
    latest_completed = latest.get("completed_at_utc") if latest else None
    latest_dt = _parse_time(latest_completed)
    latest_age_seconds = max(0, int((now - latest_dt).total_seconds())) if latest_dt else None
    latest_status = latest.get("status") if latest else None
    metrics = {
        "total_cycles": summary.get("total_cycles", 0),
        "successful_cycles": summary.get("successful_cycles", 0),
        "partial_cycles": summary.get("partial_cycles", 0),
        "failed_cycles": summary.get("failed_cycles", 0),
        "records_collected": summary.get("records_collected", 0),
        "kafka_acknowledged": summary.get("kafka_acknowledged", 0),
        "last_success_at_utc": last_success,
        "last_success_age_seconds": age_seconds,
        "latest_cycle_status": latest_status,
        "latest_cycle_completed_at_utc": latest_completed,
        "latest_cycle_age_seconds": latest_age_seconds,
    }
    if latest_dt is None:
        status = "unknown"
        basis = "Collector logs exist, but the latest cycle has no valid completion timestamp."
    elif latest_age_seconds is not None and latest_age_seconds > 900:
        status = "degraded"
        basis = "The latest collector cycle is older than 15 minutes."
    elif latest_status in {"failed", "partial"}:
        status = "degraded"
        basis = f"The latest collector cycle completed with status '{latest_status}'."
    elif latest_status == "success":
        status = "available"
        basis = "The latest collector cycle succeeded within the last 15 minutes."
    else:
        status = "unknown"
        basis = "The latest collector cycle has an unrecognized status."
    return {"status": status, "basis": basis, "metrics": metrics}


def _probe_spark() -> dict[str, Any]:
    try:
        snapshot = spark_telemetry_snapshot()
        items = snapshot.get("items", [])
    except Exception as exc:
        return {"status": "unknown", "basis": f"Spark telemetry probe failed ({type(exc).__name__})."}
    if not items:
        return {"status": "unknown", "basis": "No M8/M10/M11 Spark telemetry entries were returned."}
    active = [
        item for item in items
        if (item.get("ui", {}).get("available") and item.get("ui", {}).get("active"))
        or (item.get("streaming", {}).get("available") and item.get("query_status") == "active")
    ]
    reachable = [item for item in items if item.get("ui", {}).get("available")]
    fresh_progress = [item for item in items if item.get("streaming", {}).get("available")]
    metrics = {
        "applications_active": len(active),
        "applications_reachable": len(reachable),
        "streaming_progress_fresh": len(fresh_progress),
        "applications_checked": len(items),
        "applications": [
            {
                "name": item.get("name"),
                "port": item.get("port"),
                "ui_available": bool(item.get("ui", {}).get("available")),
                "active": bool(item.get("ui", {}).get("active")),
                "query_status": item.get("query_status", "unknown"),
                "streaming_progress_available": bool(item.get("streaming", {}).get("available")),
                "streaming_progress_stale": bool(item.get("streaming", {}).get("stale")),
            }
            for item in items
        ],
    }
    if len(active) == len(items) and len(reachable) == len(items):
        status = "available"
        basis = "All configured M8/M10/M11 Spark applications are active and their UIs are reachable."
    elif active:
        status = "degraded"
        basis = "Live query or UI evidence exists, but at least one configured Spark UI or application is unavailable."
    elif reachable:
        status = "degraded"
        basis = "Spark UI endpoints respond, but no active application is reported."
    else:
        status = "unavailable"
        basis = "None of the configured M8/M10/M11 Spark UI endpoints could be reached."
    return {"status": status, "basis": basis, "metrics": metrics}


def system_snapshot(
    repository: Any,
    *,
    kafka_probe: Callable[[], dict[str, Any]] | None = None,
    spark_probe: Callable[[], dict[str, Any]] | None = None,
    websocket_probe: Callable[[], dict[str, Any]] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return live probes; unknown is reserved for missing evidence."""
    observed = now or _utc_now()
    try:
        database_available = bool(repository.database_available())
    except Exception:
        database_available = False
    kafka = (kafka_probe or _probe_kafka)()
    spark = (spark_probe or _probe_spark)()
    collector = _probe_collector(repository, observed)
    if websocket_probe:
        websocket = websocket_probe()
    else:
        websocket = {"status": "unknown", "basis": "WebSocket connection tracker is not available."}
    components = {
        "api": "available",
        "database": "available" if database_available else "unavailable",
        "kafka": kafka.get("status", "unknown"),
        "spark": spark.get("status", "unknown"),
        "collector": collector.get("status", "unknown"),
        "websocket": websocket.get("status", "unknown"),
    }
    details = {
        "api": {"status": "available", "basis": "This system-health request was served by the FastAPI application."},
        "database": {"status": components["database"], "basis": "SQLiteRepository.database_available() live probe."},
        "kafka": kafka,
        "spark": spark,
        "collector": collector,
        "websocket": websocket,
    }
    return {
        "components": components,
        "details": details,
        "observed_at_utc": observed.isoformat(),
        "note": "Statuses are based on live probes or persisted collector-cycle evidence. Unknown means evidence is unavailable, not that a service is down.",
    }
