# AirPulse Pakistan — Module 18: Alerts & Data Sources

This overlay adds two frontend sections while preserving the existing M17 History page and its API behavior.

## Included
- Alerts page backed by `GET /api/v1/alerts`, with pagination and explicit empty/error states.
- Data Sources page backed by `GET /api/v1/sources`, displaying the backend's availability flag and note.
- Sidebar navigation for Alerts and Data Sources.
- Typed API client methods and M18 styles.

## Data integrity
The backend currently returns alert records from the `air-quality-alerts` topic. The source service checks whether the SQLite `source_logs` table exists, returns an empty `items` list, and explicitly notes that source-log rows are not exposed by the current API contract. The UI reports those limitations and does not invent provider status, sync times, alert events, or pollution conditions.

## Apply
Extract this ZIP into the existing `airpulse-pakistan` project root and allow files to merge/replace. Then run the frontend checks from `frontend`:

```bash
npm run typecheck
npm run build
```

The ZIP contains only M18 overlay files; it does not include `node_modules`, the Python environment, or the database.
