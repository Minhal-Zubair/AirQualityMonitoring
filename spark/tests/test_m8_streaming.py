"""Unit tests for M8 Kafka streaming validation."""

import json
import unittest
from pathlib import Path

from pyspark.sql import Row

from spark.jobs.m8_streaming import (
    DLQ_TOPIC,
    PROCESSED_TOPIC,
    validate_partition,
)

ROOT = str(Path(__file__).resolve().parents[2])


class TestM8StreamingValidation(unittest.TestCase):

    def make_row(self, value, key="test-key"):
        return Row(
            key=key,
            value=value,
            topic="air-quality-raw",
            partition=0,
            offset=1,
        )

    def test_invalid_json_goes_to_dead_letter(self):
        row = self.make_row("{invalid-json")

        result = list(validate_partition(iter([row]), ROOT))

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][0], DLQ_TOPIC)

        payload = json.loads(result[0][2])
        self.assertIn("error", payload)
        self.assertEqual(payload["source_topic"], "air-quality-raw")

    def test_json_array_goes_to_dead_letter(self):
        row = self.make_row("[]")

        result = list(validate_partition(iter([row]), ROOT))

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][0], DLQ_TOPIC)

    def test_missing_fields_go_to_dead_letter(self):
        row = self.make_row(json.dumps({"record_id": "incomplete"}))

        result = list(validate_partition(iter([row]), ROOT))

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][0], DLQ_TOPIC)

    def test_empty_partition_returns_no_records(self):
        result = list(validate_partition(iter([]), ROOT))

        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
