"""M6: publish validated canonical records to Kafka's raw topic.

The Kafka client is imported lazily so schema/collector tests do not require
a running broker or the optional kafka-python dependency.
"""
from __future__ import annotations

import json
import os
from typing import Iterable, Optional

from app.schemas import CanonicalRecord


RAW_TOPIC = "air-quality-raw"


class KafkaPublishError(RuntimeError):
    """A canonical record could not be acknowledged by Kafka."""


class KafkaRecordProducer:
    def __init__(
        self,
        bootstrap_servers: Optional[str] = None,
        *,
        topic: str = RAW_TOPIC,
        producer_factory=None,
    ):
        self.bootstrap_servers = (
            bootstrap_servers
            or os.getenv("AIRPULSE_KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        )
        self.topic = topic
        if producer_factory is None:
            try:
                from kafka import KafkaProducer
            except ImportError as exc:
                raise RuntimeError(
                    "Kafka client missing. Install with: "
                    "python -m pip install -r requirements-m6.txt"
                ) from exc
            producer_factory = KafkaProducer

        try:
            self._producer = producer_factory(
                bootstrap_servers=self.bootstrap_servers,
                acks="all",
                retries=3,
                max_in_flight_requests_per_connection=1,
                linger_ms=10,
                key_serializer=lambda value: value.encode("utf-8"),
                value_serializer=lambda value: json.dumps(
                    value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8"),
            )
        except Exception as exc:
            raise KafkaPublishError(
                f"Could not initialize Kafka producer at {self.bootstrap_servers}: "
                f"{type(exc).__name__}"
            ) from exc

    def publish(self, record: CanonicalRecord, *, timeout: float = 15.0) -> None:
        if not isinstance(record, CanonicalRecord):
            raise TypeError("publish() requires a validated CanonicalRecord")
        try:
            future = self._producer.send(
                self.topic,
                key=record.record_id,
                value=record.to_dict(),
            )
            future.get(timeout=timeout)
        except Exception as exc:
            raise KafkaPublishError(
                f"Kafka did not acknowledge record {record.record_id}: {type(exc).__name__}"
            ) from exc

    def publish_many(self, records: Iterable[CanonicalRecord], *, timeout: float = 15.0) -> int:
        count = 0
        for record in records:
            self.publish(record, timeout=timeout)
            count += 1
        return count

    def close(self, *, timeout: float = 10.0) -> None:
        try:
            self._producer.flush(timeout=timeout)
        finally:
            self._producer.close(timeout=timeout)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False
