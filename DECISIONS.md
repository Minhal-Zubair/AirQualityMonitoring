# Decision Register

## D-001 — Blueprint is the source of truth
**Decision:** Preserve the complete blueprint's architecture, required UI pages and PDC evidence. The uploaded repository is reference material only.
**Reason:** User explicitly asked to use the blueprint's features and the repository as a reference.

## D-002 — Resource-conscious local execution
**Decision:** Start Spark at `local[2]`, driver memory 1 GiB, shuffle partitions 2. Use one Kafka KRaft broker without Zookeeper or Kafka UI. Start only the service needed for the current development/test task.
**Reason:** Ryzen 5 7430U, 8 GB RAM, WSL2 and Docker Desktop resource budget. Reassess from measured resource usage before increasing concurrency.
**Impact:** No multi-machine cluster claims. Full Kafka/Spark architecture remains in scope.

## D-003 — Data source classification
**Decision:** Open-Meteo/CAMS values are `MODELLED`, not ground measurements. OpenAQ is a ground-measurement aggregator where station metadata confirms it, but needs an API key and city coverage validation. Punjab EPA is a candidate official ground-monitoring source; public API access remains unverified. Hawanama reports station readings for some districts and satellite estimates elsewhere; data interface/terms and station-level evidence must be validated. Saans documents its primary feed as modelled CAMS data.
**Impact:** Do not label all six city values as ground observations. Do not calculate a final AQI from inputs unless the required averaging and pollutant conditions are met.

## D-004 — Six cities remain candidates
Lahore, Karachi, Islamabad, Faisalabad, Multan and Peshawar are candidate locations, not guaranteed ground-station coverage. Modelled coordinate data can be shown only with a clear MODELLED label after a real API response is captured.

## D-005 — AQI methodology not frozen in Phase 1
The blueprint proposes US EPA AQI but requires official pollutant-specific breakpoints and averaging periods to be confirmed. Do not hard-code an unverified formula in M0–M2.

## D-006 — No auto-install during verification
Environment script only inspects versions and reports pass/fail. User retains control over package installation and system changes.

## D-007 — M3/M4 started while M2 is still PARTIAL
**Decision:** On the user's explicit instruction (2026-12-04) M3 and M4 were implemented before M2 evidence was complete. M2 stays PARTIAL: no real response fixtures, no OpenAQ key run, no probe report existed in the package.
**Impact:** M3/M4 are validated against synthetic fixtures and mocked HTTP only. Ground-source coverage for the six cities is still unverified.

## D-008 — Canonical schema rules (v1)
**Decision:** `record_id` excludes the value (idempotent re-ingest). Only exact unit conversions (mg/m³, ng/m³ -> µg/m³; ppm -> ppb); ppb <-> µg/m³ is never converted. Nulls stay null. Records need country PK + Pakistan coordinates (+ city proximity for the six cities). Provider `us_aqi` is stored in provenance only (D-005). Plausible-range maxima are heuristics that flag, not drop.

## D-009 — Synthetic test fixtures
**Decision:** `backend/tests/fixtures/synthetic_*.json` are hand-written to match documented response shapes, carry a `_fixture_notice`, use fictional IDs/names, and live outside `data/samples/`, which is reserved for real captured responses. `test_real_samples.py` runs real samples automatically once they exist.
**Impact:** passing tests prove the code handles the documented shapes, not that the live APIs behave this way.

## D-010 — OpenAQ request parameters need live confirmation
**Decision:** Discovery uses `coordinates`, `radius` (25 km), `iso=PK`, `limit`, `page` on `/v3/locations` and `/v3/locations/{id}/latest`, from the documented v3 API as best known. These could not be checked (no network access when written) and the M2 probe used a `city=` parameter instead. Confirm with one real key-backed call and adjust `collectors/openaq.py` if the response differs.

## D-011 — Conservative location handling
**Decision:** OpenAQ mobile locations are rejected (a fixed location cannot be verified). Open-Meteo country `PK` comes from the candidate-city registry (recorded as `country_source`). Location pagination is not implemented; at most the nearest 10 verified OpenAQ locations per city are queried to stay within rate limits.


## D-012 — M5 single-broker Kafka topology
**Decision:** Use `apache/kafka:3.9.2` in single-node KRaft mode, with broker/controller roles on one node. Keep the host listener at `localhost:9092`, an internal Compose listener at `kafka:29092`, and the controller listener at `kafka:9093`.
**Reason:** Supports both WSL-host processes and future containers without advertising an address that is unreachable from one of those contexts.
**Resource profile:** Docker container limit 1 GiB; JVM heap 256–512 MiB; one persistent named volume; 2 partitions and replication factor 1 for project topics.
**Impact:** Development-only plaintext broker; no high availability or production security claim. Runtime compatibility and persistence still require verification on the user's Docker Desktop.


## D-013 — M6 canonical Kafka producer
**Decision:** Publish validated `CanonicalRecord` objects to `air-quality-raw` using a small synchronous `kafka-python` producer. Use `record_id` as message key, canonical JSON as value, and `acks=all`. M6 CLI currently collects Open-Meteo current data only; records remain `MODELLED`. OpenAQ can be added after its M2 live access/coverage validation is accepted.
**Reason:** Minimal, auditable bridge between the existing M4 collectors and M5 Kafka broker without introducing a scheduler or extra service.
**Impact:** The CLI requires a live Open-Meteo request and a healthy Kafka broker. Unit tests use a fake producer and make no network/broker calls.
