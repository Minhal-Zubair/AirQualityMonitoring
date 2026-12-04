# M10 — Windows, Watermarks, and Analytical Outputs

## Architecture

`air-quality-raw` → **M8 validation** → `air-quality-processed`
→ **M10 event-time windows** → configured alerts in `air-quality-alerts`

M8 remains the owner of validation and dead-letter routing. M10 does not
consume raw and does not write back into the processed topic, preventing a
self-feeding Kafka loop.

## Window aggregates

M10 groups by event-time window, city, pollutant, unit, provider, and data type.
It calculates average value, maximum value, and record count. Supported window
durations are 1, 5, and 15 minutes.

## Watermarks and late events

The event-time column is parsed from `observed_at_utc`. A watermark is attached
before grouping. Spark uses the watermark to bound state and determine when
window results can be emitted in append mode. Events arriving after the
watermark has passed their window may not contribute to an emitted result.

## Alerts

Only operator-configured pollutant thresholds produce alerts. Each threshold
must specify both numeric `value` and exact `unit`. The comparison is against
the window average and uses a strict greater-than comparison. No threshold is
embedded as an assumed Pakistan AQI or health standard.

## Delivery semantics and idempotency

The Kafka sink is at-least-once. Duplicate alert messages remain possible after
retries or recovery. A deterministic `alert_id` is included as the Kafka key
so downstream consumers can deduplicate. Exactly-once delivery is not claimed.

## Verification checklist

- [ ] Python compilation passes.
- [ ] M10 unit tests pass.
- [ ] 1-minute controlled demo runs against the existing Kafka broker.
- [ ] 5-minute aggregation runs.
- [ ] Late/out-of-order event behavior is observed and documented.
- [ ] Configured alert is consumed from `air-quality-alerts`.
- [ ] Checkpoint restart behavior is tested separately.
