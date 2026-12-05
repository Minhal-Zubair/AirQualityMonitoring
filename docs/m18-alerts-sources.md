# M18 — Alerts & Data Sources

## Alerts
The page requests `GET /api/v1/alerts?limit=25&offset=...`. This endpoint is backed by the `air-quality-alerts` topic and the existing dashboard records service. The UI renders returned records only, supports API pagination, and shows a clear empty state. High/critical and moderate counts refer only to the currently loaded page and only to severity fields present in the returned records.

## Data sources
The page requests `GET /api/v1/sources`. The current service checks for the SQLite `source_logs` table and responds with `available`, an empty `items` array, and a note. If the table is absent, the note says so. If present, the note says source-log rows are not exposed by the current API contract. The UI surfaces this response without fabricating provider cards or connection metrics.

## Validation boundary
Frontend typecheck/build must be run in the user's project environment. The ZIP is an overlay and retains M17 History and its CSV export implementation.
