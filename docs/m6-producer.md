# M6 — Kafka producer

## Purpose
Bridge the existing M4 collector to the M5 Kafka broker. Each validated
`CanonicalRecord` is published to `air-quality-raw`; its `record_id` is the
Kafka key and the canonical record dictionary is the JSON value.

Open-Meteo is used for the first end-to-end path because its adapter is
implemented without an API key. Its records are always `MODELLED`, not
ground-sensor observations. OpenAQ is intentionally not enabled in this
first CLI path while M2 live request/coverage validation remains open.

## One-time dependency install (WSL, project root)
```bash
python -m pip install -r requirements-m6.txt
```

## Run (Kafka must already be healthy)
```bash
python scripts/produce_air_quality.py
```

Optional smaller test:
```bash
python scripts/produce_air_quality.py --cities Lahore
```

Host/WSL processes default to `localhost:9092`. Override with
`AIRPULSE_KAFKA_BOOTSTRAP_SERVERS` or `--bootstrap-servers`.

## Verify
```bash
docker exec airpulse-kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 --topic air-quality-raw \
  --from-beginning --max-messages 6 --timeout-ms 15000
```

Messages are JSON canonical records. Check `provider`, `data_type`,
`observed_at_utc`, `ingested_at_utc`, `pollutant`, `value`, and `unit`.
Do not interpret `MODELLED` as a sensor reading. Missing values remain null.

## Tests
```bash
python -m unittest backend.tests.test_m6_kafka_producer -v
python -m unittest discover -s backend/tests -v
```

The producer unit tests use a fake client; they do not require Kafka or
internet access. The CLI run is the live integration check.
