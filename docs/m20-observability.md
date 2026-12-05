# M20 observability and metric definitions

## PDC benchmark page

The backend reads only valid `data/benchmarks/m19-*/summary.json` files. Each item is the measured JSON summary; malformed or incomplete JSON files are skipped. The page uses the sequential and Spark partition measurements saved by M19. Speedup is the artifact's measured ratio against the sequential baseline; values below `1×` mean Spark took longer in that run. Parallel efficiency is shown only when the artifact contains it.

The benchmark dataset is classified as a deterministic test fixture, not actual air-quality observations. The dashboard does not relabel it as live city pollution data.

The M19 summary does not contain live Spark jobs, stages, tasks or streaming-query state. Those values are intentionally shown as unavailable.

## System health page

| Component | Evidence | Possible status |
|---|---|---|
| API | The `/system` request was served by FastAPI | available |
| Database | `SQLiteRepository.database_available()` | available / unavailable |
| Kafka | No live broker probe configured | unknown |
| Spark | No active Spark application probe configured | unknown |
| Collector | No heartbeat or last-success probe exposed | unknown |
| WebSocket | No active connection/heartbeat metric exposed | unknown |

`Unknown` means no probe exists; it is not equivalent to `Unavailable`. The frontend polls the system endpoint every 15 seconds, which is a UI refresh interval only.
