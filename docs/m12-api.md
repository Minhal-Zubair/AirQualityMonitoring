# M12 FastAPI REST contract

Base prefix: `/api/v1`. Interactive OpenAPI documentation: `/docs`; machine-readable schema: `/openapi.json`.

| Endpoint | Purpose |
|---|---|
| `GET /health` | API/database availability and UTC timestamp |
| `GET /overview` | Processed-observation count, cities/pollutants and latest stored observation timestamp |
| `GET /cities` | Cities present in `air-quality-processed` observations |
| `GET /latest` | Latest persisted records; `city`, `pollutant`, `topic`, `limit`, `offset` filters |
| `GET /history` | Processed observations by default; optional `topic`, ISO date-time `start`/`end`, city, pollutant, pagination |
| `GET /map` | Processed observations containing stored coordinates |
| `GET /analytics` | Counts by pollutant in a bounded sample of `air-quality-processed` observations; not an AQI calculation |
| `GET /alerts` | Rows from `air-quality-alerts` topic |
| `GET /sources` | Explicit source-log availability; does not infer source health |
| `GET /pdc` | Reports benchmark artifacts unavailable until measured M19 results exist |
| `GET /system` | API/database status; Kafka/Spark/collector remain unknown absent live probes |

## Data contract and limitations
- The repository opens SQLite in read-only mode and reads M11's `records` table (`topic`, `record_id`, `payload_json`, plus optional indexed columns).
- JSON payload fields are returned alongside stored metadata. No record is generated when the database is empty or missing.
- Overview counts, city/pollutant lists, history defaults, and map points exclude `air-quality-alerts`; alerts are queried separately by `/alerts`.
- `limit` is 1–500; `offset` must be non-negative. Invalid values receive FastAPI 422 responses.
- `start` later than `end` returns 422 with `INVALID_DATE_RANGE`.
- The current M11 schema does not guarantee a source-log table, so `/sources` reports its absence rather than showing a healthy source.
- `/map` requires stored coordinates; records without coordinates are omitted.
- The API is read-only. No CORS wildcard is enabled; default frontend origin is `http://localhost:5173`, configurable with `AIRPULSE_CORS_ORIGINS`.
- Set `AIRPULSE_DB_PATH` to the M11 SQLite file. Relative paths resolve from the repository working directory.

## Acceptance checks
1. All listed routes are present in OpenAPI.
2. Tests use a temporary SQLite database and do not depend on real observations.
3. Bad pagination/date ranges return 4xx.
4. Missing database/table produces explicit empty/degraded states, not fabricated data.
5. API does not modify M11 database contents.
