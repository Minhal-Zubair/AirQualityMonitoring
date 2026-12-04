# AirPulse Pakistan — M10 module patch

This ZIP contains the M10 module additions only. It is designed to be extracted
into the root of the existing `AirQualityMonitoring` repository.

## Included files

- `spark/jobs/m10_windows.py` — Structured Streaming event-time windows,
  watermarking, Kafka input, and configurable alert publishing.
- `spark/tests/test_m10_windows.py` — deterministic Spark tests.
- `docs/m10-windows-watermarks.md` — design, commands, and limitations.

Existing M7, M8, and M9 files are not included and should not be replaced.

## Pipeline boundary

M8 continues to:
- consume `air-quality-raw`;
- validate canonical records;
- publish valid records to `air-quality-processed`;
- route invalid records to `air-quality-dead-letter`.

M10 consumes `air-quality-processed` and publishes only configured threshold
alerts to `air-quality-alerts`. It does not write back to
`air-quality-processed`, avoiding a Kafka feedback loop.

## Requirements

- Python 3.11
- PySpark 3.5.8
- Java 17
- Existing Kafka broker at `localhost:9092`
- Existing topics: `air-quality-processed` and `air-quality-alerts`

## Install

Extract the ZIP into the existing repository root, preserving folder structure.

From the repository root:

```bash
python -m py_compile spark/jobs/m10_windows.py
python -m unittest spark.tests.test_m10_windows -v
```

## Run a 1-minute demonstration

Start Kafka and run M8 first so validated records reach `air-quality-processed`.
Then run M10 in a second terminal:

```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m10_windows.py \
  --window-duration "1 minute" \
  --watermark-delay "10 minutes"
```

For five-minute or fifteen-minute windows, use `--window-duration "5 minutes"`
or `--window-duration "15 minutes"`.

## Configure alert thresholds

No health or regulatory threshold is hard-coded. Supply an operator-approved
threshold with its unit. Example below is only a configuration illustration,
not a recommendation or official standard:

```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m10_windows.py \
  --window-duration "5 minutes" \
  --watermark-delay "10 minutes" \
  --thresholds-json '{"pm25":{"value":35.0,"unit":"µg/m³"}}'
```

An alert is generated when the window average is strictly greater than the
configured threshold and the record unit matches exactly. If no thresholds
are supplied, M10 prints window aggregates and publishes no alert messages.

## Event-time and late-data behavior

- Event time is parsed from `observed_at_utc`.
- Windows are based on event time, not Kafka arrival time.
- The watermark delay controls how long Spark retains state for late events.
- Events arriving after the watermark has advanced beyond their window may
  be dropped from append-mode output.
- A watermark is not a promise that every event up to exactly N minutes late
  will always be accepted; it advances based on observed maximum event time.

## Delivery semantics

Spark's Kafka sink is at-least-once in this design. A retry can publish the
same logical alert more than once. `alert_id` is deterministic for a given
window/city/pollutant/provider/data-type/threshold combination, so downstream
consumers can deduplicate by Kafka key or `alert_id`. This is not an
exactly-once claim.

## Important limits

- M8 owns malformed/invalid input routing to the dead-letter topic.
- M10 reads the validated processed topic and filters rows with unusable
  event times or concentration values from aggregation.
- Alert thresholds must be supplied explicitly by the operator; no default
  Pakistan AQI or health threshold is assumed.
- Run-time Kafka and checkpoint recovery still need to be verified on the
  user's machine.
