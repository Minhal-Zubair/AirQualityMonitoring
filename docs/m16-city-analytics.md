# M16 — City Monitoring and Air Quality Analytics

## Scope

M16 implements two product pages on top of the M14/M15 React application: City Monitoring and Air Quality Analytics. It consumes the existing M12 read-only API; no backend schema or database migration is introduced.

## API usage

| Endpoint | Use | Interpretation |
|---|---|---|
| `GET /api/v1/cities` | Discover cities | Names found in `air-quality-processed` observations only |
| `GET /api/v1/latest?topic=air-quality-processed&city=...&limit=1` | City summary | API pagination total and latest processed observation |
| `GET /api/v1/latest?topic=air-quality-processed&city=...&limit=12` | Selected city details | Latest processed observations for that city |
| `GET /api/v1/latest?topic=air-quality-processed&limit=500` | Overview charts and city comparisons | Bounded observation sample, independent of table filters |
| `GET /api/v1/analytics` | Pollutant chart | Counts grouped by pollutant within the bounded processed-record sample |
| `GET /api/v1/alerts` | Spark window output | Persisted M10 threshold-qualified window events only |

## UI behavior

- Navigation switches between Overview & Map, City Monitoring and Air Quality Analytics without adding a routing dependency.
- City cards are created only from names returned by `/cities`.
- The selected city detail table uses records returned by `/latest`.
- The analytics chart sorts pollutant groups by record count and scales bars relative to the largest returned group.
- The overview pollutant pie uses an unfiltered sample of up to 500 processed observations; table filters do not affect it.
- PM2.5 means and analytics city rankings use bounded processed-record samples and keep pollutant, unit, provider, and data type groups separate. They are not presented as full-history or Spark-computed results.
- M10 window results are shown only when threshold-qualified events have been persisted to `air-quality-alerts`. Non-alert window aggregates are not persisted by the current pipeline.
- Loading, API error, and empty states are separate.

## Data integrity

The M12 analytics service samples at most 500 `air-quality-processed` observations and returns `records_sampled`, `records_by_pollutant`, and a note that counts do not synthesize AQI or trend values. M16 preserves that meaning. The chart is a record-count chart, not a concentration chart. AQI, health impact, forecasts, trend lines, and source confidence are not inferred.

## Verification

From `frontend/` run:

```bash
npm install
npm run typecheck
npm run build
```

Runtime verification requires the user's existing backend and database. A successful frontend build does not prove that real city records are present. If the database is empty, the pages should display empty states.
