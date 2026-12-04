# Kafka local infrastructure (M5)

## Design
- Single `apache/kafka:3.9.2` broker in KRaft combined broker/controller mode; no ZooKeeper or Kafka UI.
- Container memory limit: 1 GiB; JVM heap: 256–512 MiB; one persistent named volume `kafka_data`.
- Host/WSL applications connect to `localhost:9092`.
- Other containers on the same Compose network connect to `kafka:29092`.
- Controller listener is internal only (`kafka:9093`).
- Four project topics use 2 partitions and replication factor 1. This is a local development topology, not production high availability.

## Commands (run from repository root in WSL)
```bash
./infrastructure/scripts/start_kafka.sh
./infrastructure/scripts/create_topics.sh
./infrastructure/scripts/verify_topics.sh
./infrastructure/scripts/smoke_test_kafka.sh
./infrastructure/scripts/stop_kafka.sh
./infrastructure/scripts/start_kafka.sh
```

Compose validation:
```bash
docker compose -f infrastructure/kafka/docker-compose.yml config -q
```

Persistence check:
1. Create the four topics and send a uniquely identifiable message to `air-quality-raw`.
2. Run `./infrastructure/scripts/stop_kafka.sh`.
3. Run `./infrastructure/scripts/start_kafka.sh` and wait for `healthy` in `docker compose -f infrastructure/kafka/docker-compose.yml ps`.
4. Consume from `air-quality-raw --from-beginning`; verify the exact message remains.
5. The named `kafka_data` volume must remain present. `down -v` deletes it.

Lifecycle:
- Start: `./infrastructure/scripts/start_kafka.sh`
- Stop (preserves data): `./infrastructure/scripts/stop_kafka.sh`
- Restart: `./infrastructure/scripts/restart_kafka.sh`
- Destructive cleanup: `./infrastructure/scripts/cleanup_kafka.sh` (requires typing `DELETE-KAFKA-DATA`).

## Client settings
- WSL host process: `bootstrap.servers=localhost:9092`
- Compose-network container: `bootstrap.servers=kafka:29092`
- Spark running directly in WSL should use `localhost:9092`; a Spark container on the Compose network should use `kafka:29092`.

The broker is intentionally unauthenticated and plaintext for local development only. Do not expose it to an untrusted network.
