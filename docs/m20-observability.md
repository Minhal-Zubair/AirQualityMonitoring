# M20 observability and metric definitions

## PDC benchmark page

The backend reads only valid `data/benchmarks/m19-*/summary.json` files; malformed or incomplete JSON files are skipped. The page uses the sequential and Spark partition measurements saved by M19. Speedup is the measured ratio against the sequential baseline; values below `1×` mean Spark took longer in that run. Parallel efficiency is shown only when the artifact contains it.

The benchmark dataset is a deterministic workload, not actual air-quality observations. The dashboard presents those rows as benchmark input and never labels them as live city pollution data. Live Spark UI counters and streaming progress are queried separately and are never substituted from a benchmark artifact.

The page polls each local Spark UI every five seconds. UI application queries request `status=running`. Query-poller snapshots older than 30 seconds are stale; last-batch rates and durations are shown only when the batch timestamp is also within 30 seconds. A current query heartbeat can therefore be active while batch rates are unavailable.

## System health page

| Component | Evidence | Possible status |
|---|---|---|
| API | The `/system` request was served by FastAPI | available |
| Database | `SQLiteRepository.database_available()` | available / unavailable |
| Kafka | Live Kafka admin-client cluster description | available / degraded / unavailable / unknown |
| Spark | Running Spark UI applications and fresh query-poller heartbeats | available / degraded / unavailable / unknown |
| Collector | Most recent persisted collector cycle and its completion time | available / degraded / unknown |
| WebSocket | Live endpoint and connected-client counter | available / unavailable / unknown |

Spark health does not count an old progress file as an active query. A fresh query heartbeat with an unreachable Spark UI is degraded, not unavailable. Collector health is based on the newest cycle; failures elsewhere in lifetime history do not by themselves make a recent successful cycle degraded. A latest cycle older than 15 minutes is degraded.

`Unknown` means evidence is unavailable; it is not equivalent to `Unavailable`. Overview service checks refresh every 15 seconds and the full System Health page polls at the same interval.

## Dashboard data freshness

Overview counts, city lists, maps, history, analytics, and charts use only `air-quality-processed` observation records. The API reports the latest stored observation timestamp separately from the time at which the health endpoint was checked. Stored data is not described as live merely because the API is reachable.

Alerts are persisted `air-quality-alerts` events and refresh when the shared live-update stream reports a new record. Threshold relation labels compare values with the configured project threshold; they are not AQI or health-severity categories.
