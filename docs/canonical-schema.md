# Canonical record schema v1 (M3)

Code: `backend/app/schemas/` (`canonical.py`, `pollutants.py`, `geo.py`, `timeutil.py`). Standard library only.
One record = one pollutant at one place and time. Build records only through `make_record(...)`; reload stored dicts with
`CanonicalRecord.from_dict(...)` / `validate_record_dict(...)`, which recompute derived fields and reject tampering.

| Field | Notes |
|---|---|
| `schema_version` | `1` |
| `record_id` | `ap1-` + 32 hex of SHA-256 over provider, data_type, city, station_id, sensor_id, pollutant, `observed_at_utc` (+ requested lat/lon for MODELLED). **Value is excluded**, so re-fetching or correcting the same observation yields the same ID. |
| `data_type` | `GROUND_SENSOR` or `MODELLED`. `open-meteo` may only emit `MODELLED`; `openaq` only `GROUND_SENSOR`. |
| `provider`, `source{}` | `source.provider` must equal `provider`; `source.attribution` is mandatory; ground records also need `source.data_owner` or `source.upstream_provider`. |
| `city`, `country_code`, `latitude`, `longitude` | Country must be `PK`, coordinates must lie in the Pakistan box, and for the six candidate cities within 60 km of the city centre. Ghana (and any non-PK) records are rejected. |
| `pollutant` | `pm25, pm10, no2, o3, co, so2` (aliases such as `pm2_5`, `PM2.5`, `ozone` are normalised). |
| `value`, `unit` | Canonical value/unit. **`null` stays `null`** (quality `MISSING`), never 0. |
| `original_value`, `original_unit` | Exactly as supplied by the provider. |
| `observed_at_utc`, `observed_at_original`, `ingested_at_utc` | UTC `...Z`. Offset-less timestamps are rejected unless the adapter states the zone it requested (flag `TIMESTAMP_TZ_ASSUMED_UTC`). |
| `station_id`, `station_name`, `sensor_id` | Required for ground records; must be absent for modelled. |
| `quality_status`, `quality_flags` | `OK` / `SUSPECT` / `MISSING`; flags: `MISSING_VALUE`, `VALUE_ABOVE_PLAUSIBLE_MAX`, `UNIT_CONVERTED`, `TIMESTAMP_TZ_ASSUMED_UTC`, `CITY_NOT_IN_REGISTRY`. |
| `provenance{}` | Retrieval time, redacted request URL, grid/station details. Keys/values that look like credentials are rejected. |

## Units
Only exact conversions are done: `mg/m³`, `ng/m³` -> `µg/m³`; `ppm` -> `ppb`. **`ppb` <-> `µg/m³` is never converted** (needs temperature and pressure); such values keep their own unit. Particulates must be mass concentrations. Negative, NaN/inf, boolean and string values are rejected.

## Validation
Hard errors (record rejected, all reasons reported): unknown pollutant/unit/provider, non-numeric or negative value, bad/ambiguous/future/pre-2000 timestamp, wrong country/coordinates/city mismatch, missing station/sensor/source/attribution, credential-like metadata. Soft flags: value above heuristic plausible maximum (`SUSPECT`, kept), unit converted, timezone assumed.
Plausible maxima in `pollutants.MAX_PLAUSIBLE` are heuristics, not standards. Provider `us_aqi` is only stored in provenance; no AQI is computed (D-005).
