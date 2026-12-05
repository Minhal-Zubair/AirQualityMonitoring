from pathlib import Path
from datetime import datetime, timezone
import shutil

ROOT = Path.cwd()
required = [
    'backend/app/services/observability.py',
    'backend/app/api/routes.py',
    'backend/app/api/websocket.py',
    'frontend/src/pages/SystemHealthPage.tsx',
    'frontend/src/api/observability.ts',
    'backend/tests/test_m12_api.py',
    'backend/tests/test_observability.py',
]
missing = [p for p in required if not (ROOT / p).is_file()]
if missing:
    raise SystemExit('Run this script from the AirPulse project root. Missing: ' + ', '.join(missing))

stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
backup = ROOT / 'run' / 'backups' / f'm20-live-health-{stamp}'
for rel in required:
    dest = backup / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / rel, dest)

observability = r'''"""Measured, read-only service health checks for AirPulse Pakistan."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Callable

from backend.app.services.spark_telemetry import spark_telemetry_snapshot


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
        _items, summary = method(limit=1)
    except Exception as exc:
        return {"status": "unknown", "basis": f"Collector log probe failed ({type(exc).__name__})."}
    if not summary.get("table_available"):
        return {"status": "unknown", "basis": "SQLite source_logs table is not available; collector activity cannot be verified."}
    last_success = summary.get("last_success_at_utc")
    last_dt = _parse_time(last_success)
    age_seconds = max(0, int((now - last_dt).total_seconds())) if last_dt else None
    metrics = {
        "total_cycles": summary.get("total_cycles", 0),
        "successful_cycles": summary.get("successful_cycles", 0),
        "partial_cycles": summary.get("partial_cycles", 0),
        "failed_cycles": summary.get("failed_cycles", 0),
        "records_collected": summary.get("records_collected", 0),
        "kafka_acknowledged": summary.get("kafka_acknowledged", 0),
        "last_success_at_utc": last_success,
        "last_success_age_seconds": age_seconds,
    }
    if last_dt is None:
        status = "unavailable" if summary.get("failed_cycles", 0) else "unknown"
        basis = "Collector logs exist, but no successful cycle timestamp is recorded."
    elif age_seconds is not None and age_seconds > 900:
        status = "degraded"
        basis = "A successful collector cycle exists, but its last success is older than 15 minutes."
    elif summary.get("failed_cycles", 0) or summary.get("partial_cycles", 0):
        status = "degraded"
        basis = "Recent collector success is recorded, but the log history also contains failed or partial cycles."
    else:
        status = "available"
        basis = "SQLite source_logs records a successful collector cycle within the last 15 minutes."
    return {"status": status, "basis": basis, "metrics": metrics}


def _probe_spark() -> dict[str, Any]:
    try:
        snapshot = spark_telemetry_snapshot()
        items = snapshot.get("items", [])
    except Exception as exc:
        return {"status": "unknown", "basis": f"Spark telemetry probe failed ({type(exc).__name__})."}
    if not items:
        return {"status": "unknown", "basis": "No M8/M10/M11 Spark telemetry entries were returned."}
    active = [item for item in items if item.get("ui", {}).get("available") and item.get("ui", {}).get("active")]
    reachable = [item for item in items if item.get("ui", {}).get("available")]
    metrics = {
        "applications_active": len(active),
        "applications_reachable": len(reachable),
        "applications_checked": len(items),
        "applications": [
            {
                "name": item.get("name"),
                "port": item.get("port"),
                "ui_available": bool(item.get("ui", {}).get("available")),
                "active": bool(item.get("ui", {}).get("active")),
                "query_status": item.get("query_status", "unknown"),
                "streaming_progress_available": bool(item.get("streaming", {}).get("available")),
            }
            for item in items
        ],
    }
    if len(active) == len(items):
        status = "available"
        basis = "All configured M8/M10/M11 Spark UIs report a reachable active application."
    elif active:
        status = "degraded"
        basis = "Some configured Spark applications are active, while others are stopped or unreachable."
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
'''
(ROOT / 'backend/app/services/observability.py').write_text(observability, encoding='utf-8')

websocket = r'''"""WebSocket endpoint for live updates from records persisted by M11."""
from __future__ import annotations

import asyncio
import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.app.services.websocket_stream import fetch_new_records, latest_rowid

router = APIRouter(tags=["live-stream"])
DEFAULT_DB_PATH = "data/airpulse.db"
POLL_SECONDS = 2.0
_tracker_lock = threading.Lock()
_active_connections = 0
_last_connected_at_utc: str | None = None
_last_disconnected_at_utc: str | None = None


def websocket_snapshot() -> dict[str, Any]:
    with _tracker_lock:
        count = _active_connections
        connected = _last_connected_at_utc
        disconnected = _last_disconnected_at_utc
    return {
        "status": "available",
        "basis": "The FastAPI WebSocket endpoint is registered and active sessions are counted in-process.",
        "metrics": {
            "active_connections": count,
            "last_connected_at_utc": connected,
            "last_disconnected_at_utc": disconnected,
        },
    }


def _connection_opened() -> None:
    global _active_connections, _last_connected_at_utc
    with _tracker_lock:
        _active_connections += 1
        _last_connected_at_utc = datetime.now(timezone.utc).isoformat()


def _connection_closed() -> None:
    global _active_connections, _last_disconnected_at_utc
    with _tracker_lock:
        _active_connections = max(0, _active_connections - 1)
        _last_disconnected_at_utc = datetime.now(timezone.utc).isoformat()


def _database_path() -> str:
    return os.getenv("AIRPULSE_DB_PATH", DEFAULT_DB_PATH)


def _matches_filters(record: dict[str, Any], city: str | None, topic: str | None) -> bool:
    if city and str(record.get("city") or "").casefold() != city.casefold():
        return False
    if topic and str(record.get("topic") or "").casefold() != topic.casefold():
        return False
    return True


@router.websocket("/ws/v1/stream")
async def live_stream(websocket: WebSocket) -> None:
    """Stream newly persisted records and track currently connected clients."""
    await websocket.accept()
    _connection_opened()
    try:
        city = websocket.query_params.get("city")
        topic = websocket.query_params.get("topic")
        db_path = _database_path()
        database_state = "unknown"
        try:
            try:
                cursor = latest_rowid(db_path)
                database_state = "available"
            except (FileNotFoundError, sqlite3.Error):
                cursor = 0
                database_state = "unavailable"
            await websocket.send_json({
                "type": "connected",
                "message": "Live stream connected; waiting for newly persisted records.",
                "database": database_state,
                "filters": {"city": city, "topic": topic},
                "poll_interval_seconds": POLL_SECONDS,
            })
            while True:
                try:
                    message = await asyncio.wait_for(websocket.receive_text(), timeout=POLL_SECONDS)
                    if message.strip().casefold() in {"ping", '{"type":"ping"}'}:
                        await websocket.send_json({"type": "pong"})
                except asyncio.TimeoutError:
                    pass
                try:
                    records = fetch_new_records(db_path, cursor)
                    if database_state != "available":
                        database_state = "available"
                        await websocket.send_json({"type": "status", "database": "available"})
                    if records:
                        cursor = max(cursor, max(int(item["rowid"]) for item in records))
                        for record in records:
                            if _matches_filters(record, city, topic):
                                await websocket.send_json({"type": "record", "record": record})
                except (FileNotFoundError, sqlite3.Error) as exc:
                    if database_state != "unavailable":
                        database_state = "unavailable"
                        await websocket.send_json({"type": "status", "database": "unavailable", "detail": str(exc)})
                except (RuntimeError, OSError):
                    break
        except WebSocketDisconnect:
            pass
        except (RuntimeError, OSError):
            pass
    finally:
        _connection_closed()
'''
(ROOT / 'backend/app/api/websocket.py').write_text(websocket, encoding='utf-8')

routes_path = ROOT / 'backend/app/api/routes.py'
routes = routes_path.read_text(encoding='utf-8')
if 'from backend.app.api.websocket import websocket_snapshot' not in routes:
    routes = routes.replace('from backend.app.services.spark_telemetry import spark_telemetry_snapshot\n', 'from backend.app.services.spark_telemetry import spark_telemetry_snapshot\nfrom backend.app.api.websocket import websocket_snapshot\n')
routes = routes.replace('    """Return live API/database checks and explicit unknowns for unprobed services."""\n    return system_snapshot(request.app.state.repository)', '    """Return measured health for API, storage, streaming and live updates."""\n    return system_snapshot(request.app.state.repository, websocket_probe=websocket_snapshot)')
routes_path.write_text(routes, encoding='utf-8')

api_path = ROOT / 'frontend/src/api/observability.ts'
api = api_path.read_text(encoding='utf-8')
api = api.replace("export type ComponentStatus = 'available' | 'unavailable' | 'unknown' | string\nexport type SystemResponse = {\n  components: Record<string, ComponentStatus>\n  details?: Record<string, { status?: string; basis?: string }>\n  observed_at_utc?: string\n  note?: string\n}", "export type ComponentStatus = 'available' | 'unavailable' | 'degraded' | 'unknown' | string\nexport type SystemDetail = { status?: ComponentStatus; basis?: string; metrics?: Record<string, unknown> }\nexport type SystemResponse = {\n  components: Record<string, ComponentStatus>\n  details?: Record<string, SystemDetail>\n  observed_at_utc?: string\n  note?: string\n}")
api_path.write_text(api, encoding='utf-8')

page = r'''import { useCallback, useEffect, useState } from 'react'
import { Activity, Database, Radio, RefreshCw, Server, Wifi } from 'lucide-react'
import StatusPill from '../components/StatusPill'
import { observabilityApi, type SystemResponse } from '../api/observability'

const components = [
  { key: 'api', label: 'FastAPI service', description: 'Current request is being served by the API.', icon: Server },
  { key: 'database', label: 'SQLite database', description: 'Read-only database availability check.', icon: Database },
  { key: 'kafka', label: 'Kafka broker', description: 'Broker connection and topic-list probe.', icon: Radio },
  { key: 'spark', label: 'Spark runtime', description: 'M8, M10 and M11 Spark application telemetry.', icon: Activity },
  { key: 'collector', label: 'Data collector', description: 'Persisted collector-cycle success and freshness.', icon: Wifi },
  { key: 'websocket', label: 'WebSocket updates', description: 'Live endpoint and connected-client counter.', icon: Wifi },
] as const

function labelFor(status?: string) {
  if (status === 'available') return 'Available'
  if (status === 'unavailable') return 'Unavailable'
  if (status === 'degraded') return 'Degraded'
  return 'Unknown'
}
function toneFor(status?: string): 'good' | 'warning' | 'neutral' {
  if (status === 'available') return 'good'
  if (status === 'unavailable' || status === 'degraded') return 'warning'
  return 'neutral'
}
function formatTime(value?: unknown) {
  if (typeof value !== 'string' || !value) return 'Not reported'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}
function metricLabel(key: string) {
  return key.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}
function formatMetric(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'Not reported'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export default function SystemHealthPage() {
  const [snapshot, setSnapshot] = useState<SystemResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const result = await observabilityApi.system(signal)
      setSnapshot(result)
      setError(null)
    } catch (reason) {
      if (!signal?.aborted) setError(reason instanceof Error ? reason.message : 'Unable to query system health.')
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    const timer = window.setInterval(() => void refresh(), 15000)
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [refresh])

  return <>
    <section className="page-heading">
      <div><div className="eyebrow">PLATFORM OBSERVABILITY</div><h1>System health</h1><p className="page-subtitle">Live service checks with supporting evidence and explicit unknown states.</p></div>
      <div className="heading-meta"><StatusPill label={error ? 'Health API issue' : loading ? 'Checking services' : 'Health snapshot loaded'} tone={error ? 'warning' : snapshot ? 'good' : 'neutral'} /><span>Module 20 · System Health</span></div>
    </section>
    {error && <section className="notice-panel notice-error" role="alert"><div><strong>System health could not be refreshed</strong><p>{error}</p></div></section>}
    <section className="m20-toolbar">
      <div><strong>Last health check</strong><span>{formatTime(snapshot?.observed_at_utc)} · Refresh interval: 15 seconds</span></div>
      <button className="refresh-button" type="button" onClick={() => void refresh()} disabled={loading}><RefreshCw size={14} /> Refresh now</button>
    </section>
    <section className="m20-health-grid" aria-label="Component health status">
      {components.map(({ key, label, description, icon: Icon }) => {
        const status = snapshot?.components?.[key] || 'unknown'
        const detail = snapshot?.details?.[key]
        const metrics = detail?.metrics ? Object.entries(detail.metrics) : []
        return <article className="panel m20-health-card" key={key}>
          <div className="m20-health-card-top"><span className="m20-health-icon"><Icon size={19} /></span><StatusPill label={labelFor(status)} tone={toneFor(status)} /></div>
          <h2>{label}</h2>
          <p>{description}</p>
          <div className="m20-health-evidence"><strong>Evidence</strong><span>{detail?.basis || 'No health evidence returned by the API.'}</span></div>
          {metrics.length > 0 && <div className="m20-health-evidence"><strong>Live metrics</strong><span>{metrics.map(([name, value]) => `${metricLabel(name)}: ${formatMetric(value)}`).join(' · ')}</span></div>}
        </article>
      })}
    </section>
    <section className="m20-provenance-note m20-unknown-note"><strong>How to read service states</strong><p>Available means the probe succeeded. Degraded means the service responds but has a partial, stale or inactive pipeline state. Unavailable means a configured live probe failed. Unknown means there is not enough evidence; it does not mean the service is down.</p></section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M20 System Health <span>·</span> Live probes and persisted evidence</footer>
  </>
}
'''
(ROOT / 'frontend/src/pages/SystemHealthPage.tsx').write_text(page, encoding='utf-8')

# Update the old test contract so the new live probes are isolated from network access.
api_test_path = ROOT / 'backend/tests/test_m12_api.py'
api_test = api_test_path.read_text(encoding='utf-8')
old = "def test_sources_and_system_are_explicit_about_unknowns(tmp_path):\n    client = make_client(tmp_path)"
new = "def test_sources_and_system_are_explicit_about_unknowns(tmp_path, monkeypatch):\n    from backend.app.services import observability\n    monkeypatch.setattr(observability, '_probe_kafka', lambda: {'status': 'unknown', 'basis': 'test probe'})\n    monkeypatch.setattr(observability, '_probe_spark', lambda: {'status': 'unknown', 'basis': 'test probe'})\n    client = make_client(tmp_path)"
api_test = api_test.replace(old, new)
api_test = api_test.replace('    assert system["spark"] == "unknown"', '    assert system["spark"] == "unknown"\n    assert system["websocket"] == "available"')
api_test_path.write_text(api_test, encoding='utf-8')

test_path = ROOT / 'backend/tests/test_observability.py'
if test_path.exists():
    test = test_path.read_text(encoding='utf-8')
    start = test.find('def test_system_snapshot_keeps_unprobed_services_unknown():')
    end = test.find('\ndef test_system_snapshot_reports_database_failure():', start)
    if start != -1 and end != -1:
        test = test[:start] + '''def test_system_snapshot_uses_injected_live_probe_evidence():
    result = system_snapshot(
        HealthyRepository(),
        kafka_probe=lambda: {"status": "available", "basis": "mock broker probe"},
        spark_probe=lambda: {"status": "degraded", "basis": "mock Spark probe"},
        websocket_probe=lambda: {"status": "available", "basis": "mock WebSocket tracker", "metrics": {"active_connections": 0}},
    )
    assert result["components"]["api"] == "available"
    assert result["components"]["database"] == "available"
    assert result["components"]["kafka"] == "available"
    assert result["components"]["spark"] == "degraded"
    assert result["components"]["websocket"] == "available"

''' + test[end:]
        test_path.write_text(test, encoding='utf-8')

print(f'M20 live-health patch applied. Original files backed up at: {backup.relative_to(ROOT)}')
print('Next: run backend tests and frontend build before committing.')
