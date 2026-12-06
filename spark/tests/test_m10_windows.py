"""Automated tests for M10 event-time windows and alert preparation."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    DoubleType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

from spark.jobs.m10_windows import (
    aggregate_windowed_records,
    build_alert_events,
    build_windowed_aggregates,
    parse_thresholds,
    prepare_events,
)


INPUT_SCHEMA = StructType(
    [
        StructField("record_id", StringType(), True),
        StructField("data_type", StringType(), True),
        StructField("provider", StringType(), True),
        StructField("city", StringType(), True),
        StructField("pollutant", StringType(), True),
        StructField("value", DoubleType(), True),
        StructField("unit", StringType(), True),
        StructField("observed_at_utc", StringType(), True),
    ]
)


class TestM10Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = (
            SparkSession.builder.master("local[1]")
            .appName("AirPulse-M10-Tests")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.memory", "512m")
            .config("spark.sql.shuffle.partitions", "1")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

        rows = [
            ("r1", "MODELLED", "open-meteo", "Lahore", "pm25", 10.0,
             "µg/m³", "2026-12-04T09:00:00Z"),
            ("r2", "MODELLED", "open-meteo", "Lahore", "pm25", 20.0,
             "µg/m³", "2026-12-04T09:02:00Z"),
            ("r3", "MODELLED", "open-meteo", "Lahore", "pm25", 30.0,
             "µg/m³", "2026-12-04T09:06:00Z"),
            ("r4", "MODELLED", "open-meteo", "Karachi", "pm25", -1.0,
             "µg/m³", "2026-12-04T09:01:00Z"),
            ("r5", "MODELLED", "open-meteo", "Lahore", "pm25", None,
             "µg/m³", "2026-12-04T09:03:00Z"),
        ]
        cls.df = cls.spark.createDataFrame(rows, schema=INPUT_SCHEMA)

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_prepare_events_filters_invalid_values(self):
        prepared = prepare_events(self.df)
        self.assertEqual(prepared.count(), 3)

    def test_five_minute_window_aggregation(self):
        prepared = prepare_events(self.df)
        result = aggregate_windowed_records(prepared, "5 minutes")
        rows = result.orderBy("window_start").collect()

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["record_count"], 2)
        self.assertEqual(rows[0]["average_value"], 15.0)
        self.assertEqual(rows[0]["maximum_value"], 20.0)
        self.assertEqual(rows[1]["record_count"], 1)
        self.assertEqual(rows[1]["average_value"], 30.0)

    def test_missing_required_columns_raise_error(self):
        from spark.jobs.m10_windows import validate_columns

        with self.assertRaisesRegex(ValueError, "Missing required columns"):
            validate_columns(self.df.select("city", "value"))

    def test_threshold_configuration_is_parsed(self):
        result = parse_thresholds(
            '{"pm25":{"value":35.0,"unit":"µg/m³"}}'
        )
        self.assertEqual(result["pm25"]["value"], 35.0)
        self.assertEqual(result["pm25"]["unit"], "µg/m³")

    def test_invalid_threshold_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_thresholds('{"pm25":{"value":10}}')

    def test_alert_created_only_when_average_exceeds_configured_threshold(self):
        prepared = prepare_events(self.df)
        aggregates = aggregate_windowed_records(prepared, "5 minutes")
        alerts = build_alert_events(
            aggregates,
            {"pm25": {"value": 14.0, "unit": "µg/m³"}},
        )
        rows = alerts.collect()

        self.assertEqual(len(rows), 2)

        averages = sorted(row["average_value"] for row in rows)
        self.assertEqual(averages, [15.0, 30.0])

        self.assertTrue(
            all(row["city"] == "Lahore" for row in rows)
        )
        self.assertTrue(
            all(
                row["alert_type"] == "WINDOW_AVERAGE_THRESHOLD_EXCEEDED"
                for row in rows
            )
        )

    def test_alerts_are_empty_without_configured_thresholds(self):
        prepared = prepare_events(self.df)
        aggregates = aggregate_windowed_records(prepared, "5 minutes")
        alerts = build_alert_events(aggregates, {})
        self.assertEqual(alerts.count(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
