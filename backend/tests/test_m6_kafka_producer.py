import json
import unittest
from pathlib import Path
import sys

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
BACKEND = ROOT / "backend"
for item in (str(ROOT), str(BACKEND)):
    if item not in sys.path:
        sys.path.insert(0, item)

from app.schemas import MODELLED, make_record
from infrastructure.kafka.producer import KafkaRecordProducer, KafkaPublishError


def sample_record():
    return make_record(
        provider="open-meteo", data_type=MODELLED, city="Lahore", country_code="PK",
        latitude=31.55, longitude=74.34, pollutant="pm25", value=42.5, unit="µg/m³",
        observed_at="2026-12-04T10:00:00Z",
        source={"provider": "open-meteo", "attribution": "Test fixture attribution"},
        provenance={"classification": "MODELLED"},
    )


class FakeFuture:
    def __init__(self, fail=False):
        self.fail = fail

    def get(self, timeout=None):
        if self.fail:
            raise TimeoutError("simulated timeout")
        return {"topic": "air-quality-raw", "partition": 0, "offset": 1}


class FakeProducer:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.sent = []
        self.flushed = False
        self.closed = False

    def send(self, topic, key, value):
        self.sent.append((topic, key, value))
        return FakeFuture()

    def flush(self, timeout=None):
        self.flushed = True

    def close(self, timeout=None):
        self.closed = True


class ProducerFactory:
    def __init__(self):
        self.instance = None

    def __call__(self, **kwargs):
        self.instance = FakeProducer(**kwargs)
        return self.instance


class TestM6KafkaProducer(unittest.TestCase):
    def test_publishes_canonical_record_with_stable_key(self):
        factory = ProducerFactory()
        producer = KafkaRecordProducer(producer_factory=factory)
        record = sample_record()
        producer.publish(record)
        topic, key, value = factory.instance.sent[0]
        self.assertEqual(topic, "air-quality-raw")
        self.assertEqual(key, record.record_id)
        self.assertEqual(value["record_id"], record.record_id)
        self.assertEqual(value["data_type"], "MODELLED")
        self.assertEqual(factory.instance.kwargs["acks"], "all")
        producer.close()
        self.assertTrue(factory.instance.flushed)
        self.assertTrue(factory.instance.closed)

    def test_publish_many_counts_acknowledged_records(self):
        factory = ProducerFactory()
        producer = KafkaRecordProducer(producer_factory=factory)
        count = producer.publish_many([sample_record(), sample_record()])
        self.assertEqual(count, 2)
        self.assertEqual(len(factory.instance.sent), 2)
        producer.close()

    def test_rejects_noncanonical_input(self):
        producer = KafkaRecordProducer(producer_factory=ProducerFactory())
        with self.assertRaises(TypeError):
            producer.publish({"not": "canonical"})
        producer.close()

    def test_publish_failure_is_reported_without_payload_dump(self):
        class BrokenProducer(FakeProducer):
            def send(self, topic, key, value):
                return FakeFuture(fail=True)
        producer = KafkaRecordProducer(producer_factory=lambda **kwargs: BrokenProducer(**kwargs))
        with self.assertRaises(KafkaPublishError):
            producer.publish(sample_record())
        producer.close()


if __name__ == "__main__":
    unittest.main()
