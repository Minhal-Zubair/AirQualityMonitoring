# Module 13 — WebSocket live stream

## Purpose

Expose newly persisted M11 SQLite records to connected dashboard clients. The REST API remains responsible for the initial dashboard snapshot; this WebSocket sends records inserted after the client connects.

## Endpoint

`ws://127.0.0.1:8000/ws/v1/stream`

Optional query filters:

- `city=Lahore`
- `topic=air-quality-processed`

Both filters are exact case-insensitive matches. The server polls the M11 SQLite database every two seconds. The path defaults to `data/airpulse.db`; set `AIRPULSE_DB_PATH` if the database is elsewhere.

## Integration into the existing M12 app

Add these two lines to `backend/app/main.py` after the existing imports and after the FastAPI app has been created (the `include_router` line can be placed after app creation):

```python
from backend.app.api.websocket import router as websocket_router
app.include_router(websocket_router)
```

Do not replace the existing M12 app factory, REST routes, CORS configuration, or settings. This is an additive integration.

## Message shapes

Connected:

```json
{"type":"connected","message":"Live stream connected; waiting for newly persisted records.","database":"available","filters":{"city":null,"topic":null},"poll_interval_seconds":2.0}
```

New record:

```json
{"type":"record","record":{"rowid":2,"topic":"air-quality-processed","record_id":"...","payload":{"...":"..."},"city":"Lahore","pollutant":"pm2_5","batch_id":"...","stored_at_utc":"..."}}
```

Status changes report whether the database is available. Send `ping` to receive `{"type":"pong"}`.

## Important behavior and limitations

- SQLite access is read-only. This module never inserts, updates, or deletes records.
- Existing records are not replayed on connect; call the M12 REST endpoints for the initial snapshot.
- Only newly persisted rows are streamed. A record must first be written by M11.
- The stream uses SQLite `rowid` as its per-connection cursor; the M11 `records` table must remain a normal SQLite rowid table.
- This is a single-process polling implementation suitable for the project MVP. Multi-worker fan-out/message brokers are outside M13 scope.
- If the DB file or `records` table is unavailable, the socket reports `database: unavailable`; it does not fabricate updates.

## Frontend integration

The React app opens one shared WebSocket connection to `/ws/v1/stream`. The initial REST requests on each page provide the current snapshot because the socket intentionally does not replay existing rows. When a `record` message arrives, the active Overview, City Monitoring, Analytics, Historical Trends, or Live Map page refreshes its REST data; bursts are coalesced rather than issuing one request per message.

The client sends the documented JSON `ping`, reconnects with bounded exponential backoff, and displays its connection state in the dashboard header. While disconnected, it refreshes the active page through REST every 30 seconds; reconnection also triggers a refresh to catch records written during the outage. WebSocket delivery therefore improves update latency, while REST remains the source of truth and fallback.
