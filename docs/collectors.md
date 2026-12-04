# Provider collectors (M4)

Code: `collectors/` (import with `backend/` on `sys.path`, as `backend/tests/_paths.py` does). Standard library only (`urllib`).

Shared behaviour (`collectors/http.py`): per-request timeout (`AIRPULSE_HTTP_TIMEOUT_SECONDS`, default 20 s); bounded retries with
backoff for timeouts, network errors, 5xx and 429 (`Retry-After` honoured, capped); 4xx other than 429 are not retried; empty body,
non-JSON and non-object bodies raise distinct errors; a sliding-window rate limiter that sleeps briefly or raises `ProviderRateLimited`
instead of blocking for minutes, and which honours `x-ratelimit-remaining/reset` headers when sent. Logs contain redacted URLs only,
never headers or keys; error text never includes response bodies.

## Open-Meteo (`collectors/open_meteo.py`)
`GET https://air-quality-api.open-meteo.com/v1/air-quality` with the same parameters as the M2 probe (`current=...`, `timezone=UTC`).
All output is `MODELLED`, country `PK` from the candidate-city registry. Absent variables emit no record (never 0); `null` variables
emit a `MISSING` record. Attribution (Open-Meteo / Copernicus CAMS, CC BY 4.0) is stored on every record. No key needed for the free
non-commercial endpoint; the commercial endpoint is **not** implemented.

## OpenAQ v3 (`collectors/openaq.py`)
Needs `OPENAQ_API_KEY` in the environment (checked at construction, before any HTTP). `X-API-Key` header only. Flow: `/v3/locations`
(coordinates + radius + `iso=PK`) -> verify each location (country PK, coordinates in Pakistan and near the city, not mobile, has sensor
metadata and an owner/provider name) -> `/v3/locations/{id}/latest` for the nearest verified locations only (default cap 10) ->
sensor id mapped to parameter/unit from the *location's* metadata -> canonical `GROUND_SENSOR` records. Unsupported parameters
(temperature, pm1, ...) are skipped with a warning. Local limits follow the published 60/min and 2,000/hour.

## Running
```bash
python3 -m unittest discover -s backend/tests -v      # from the repo root; no network needed
```
`backend/tests/test_real_samples.py` automatically runs any real `data/samples/*.json` captured by `scripts/validate_sources.py`
through the adapters; it is skipped until such files exist.
