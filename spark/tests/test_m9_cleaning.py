"""Automated tests for AirPulse M9 cleaning preparation."""

import unittest
from unittest.mock import patch

from spark.jobs import m9_cleaning


def sample_record():
    return {
        "record_id": "test-record-001",
        "data_type": "MODELLED",
        "provider": "open-meteo",
        "city": "Lahore",
        "pollutant": "pm25",
        "value": 103,
        "unit": "µg/m³",
        "observed_at_utc": "2026-12-04T09:00:00Z",
        "quality_status": "OK",
        "quality_flags": ["TIMESTAMP_TZ_ASSUMED_UTC"],
        "provenance": {
            "provider_reported_us_aqi": 259
        },
    }


class TestM9Cleaning(unittest.TestCase):

    @patch("spark.jobs.m9_cleaning.load_canonical_records")
    def test_prepare_record_fields(self, mock_load):
        mock_load.return_value = [sample_record()]

        result = m9_cleaning.prepare_records()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["city"], "Lahore")
        self.assertEqual(result[0]["pollutant"], "pm25")
        self.assertEqual(result[0]["data_type"], "MODELLED")

    @patch("spark.jobs.m9_cleaning.load_canonical_records")
    def test_integer_values_are_converted_to_float(self, mock_load):
        mock_load.return_value = [sample_record()]

        result = m9_cleaning.prepare_records()

        self.assertEqual(result[0]["value"], 103.0)
        self.assertIsInstance(result[0]["value"], float)

    @patch("spark.jobs.m9_cleaning.load_canonical_records")
    def test_provider_aqi_is_kept_separate(self, mock_load):
        mock_load.return_value = [sample_record()]

        result = m9_cleaning.prepare_records()

        self.assertEqual(result[0]["provider_reported_us_aqi"], 259.0)
        self.assertIsInstance(
            result[0]["provider_reported_us_aqi"], float
        )

    @patch("spark.jobs.m9_cleaning.load_canonical_records")
    def test_missing_values_remain_none(self, mock_load):
        record = sample_record()
        record["value"] = None
        record["provenance"]["provider_reported_us_aqi"] = None
        mock_load.return_value = [record]

        result = m9_cleaning.prepare_records()

        self.assertIsNone(result[0]["value"])
        self.assertIsNone(result[0]["provider_reported_us_aqi"])

    @patch("spark.jobs.m9_cleaning.load_canonical_records")
    def test_missing_provenance_is_supported(self, mock_load):
        record = sample_record()
        record.pop("provenance")
        mock_load.return_value = [record]

        result = m9_cleaning.prepare_records()

        self.assertIsNone(result[0]["provider_reported_us_aqi"])

    @patch("spark.jobs.m9_cleaning.load_canonical_records")
    def test_empty_input_returns_empty_list(self, mock_load):
        mock_load.return_value = []

        result = m9_cleaning.prepare_records()

        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
