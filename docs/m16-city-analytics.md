# M16 — City Monitoring and Air Quality Analytics

## Scope

M16 implements two product pages on top of the M14/M15 React application: City Monitoring and Air Quality Analytics. It consumes the existing M12 read-only API; no backend schema or database migration is introduced.

## API usage

| Endpoint | Use | Interpretation |
|---|---|---|
| `GET /api/v1/cities` | Discover cities | Names found in persisted records only |
| `GET /api/v1/latest?city=...&limit=1` | City summary | API pagination total and latest returned record |
| `GET /api/v1/latest?city=...&limit=12` | Selected city details | Latest stored observations for that city |
| `GET /api/v1/analytics` | Pollutant chart | Counts grouped by pollutant within the API's bounded sample |

## UI behavior

- Navigation switches between Overview & Map, City Monitoring and Air Quality Analytics without adding a routing dependency.
- City cards are created only from names returned by `/cities`.
- The selected city detail table uses records returned by `/latest`.
- The analytics chart sorts pollutant groups by record count and scales bars relative to the largest returned group.
- Loading, API error, and empty states are separate.

## Data integrity

The M12 analytics service samples at most 500 stored records and returns `records_sampled`, `records_by_pollutant`, and a note that counts do not synthesize AQI or trend values. M16 preserves that meaning. The chart is a record-count chart, not a concentration chart. AQI, health impact, forecasts, trend lines, and source confidence are not inferred.

## Verification

From `frontend/` run:

```bash
npm install
npm run typecheck
npm run build
```

Runtime verification requires the user's existing backend and database. A successful frontend build does not prove that real city records are present. If the database is empty, the pages should display empty states.
