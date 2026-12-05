# M17 — Historical Trends & Export

## Scope
M17 delivers the Historical Trends product page and export workflow using the existing M12 history API. It does not add backend routes or generate historical records.

## API
`GET /api/v1/history` accepts optional `start`, `end`, `city`, and `pollutant` filters, plus bounded `limit` (1–500) and `offset` pagination. The backend rejects an inverted date range with HTTP 422.

The frontend requests 25 rows per page. It uses the API's pagination total when present and falls back to returned row count only when pagination metadata is absent.

## Filters and export
- Date controls are optional. Start is sent at 00:00:00 and end at 23:59:59.
- City choices come from `/cities`; pollutant choices come from `/overview`.
- CSV export includes the currently loaded page only, up to 25 rows. It does not silently fetch an unbounded dataset.
- CSV cells are quoted and embedded quotes are escaped.

## Integrity
No values, stations, dates, AQI values, trends or missing fields are invented. Missing fields export as blank cells. The UI identifies the export scope and displays API empty/error states.

## Verification
Run `npm run typecheck` and `npm run build` in `frontend`. Runtime behavior must be checked against the user's local API/database; a successful frontend build does not prove the API contains records.
