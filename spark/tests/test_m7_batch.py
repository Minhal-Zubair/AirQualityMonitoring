"""Automated tests for AirPulse M7 Spark batch foundation."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, DoubleType
)

from spark.jobs.m7_batch import load_canonical_records


SCHEMA = StructType([
    StructField("schema_version", IntegerType(), False),
    StructField("record_id", StringType(), False),
    StructField("data_type", StringType(), False),
    StructField("provider", StringType(), False),
    StructField("city", StringType(), False),
    StructField("pollutant", StringType(), False),
    StructField("value", DoubleType(), True),
    StructField("unit", StringType(), True),
    StructField("observed_at_utc", StringType(), False),
    StructField("quality_status", StringType(), False),
])


class TestM7Batch(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.records = load_canonical_records()

        cls.spark = (
            SparkSession.builder
            .master("local[2]")
            .appName("AirPulse-M7-Tests")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )
        cls.spark.sparkContext.setLogLevel("ERROR")

        cls.df = cls.spark.createDataFrame(cls.records, schema=SCHEMA)

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_saved_samples_produce_canonical_records(self):
        self.assertGreater(len(self.records), 0)
        self.assertTrue(
            all(record["data_type"] == "MODELLED" for record in self.records)
        )
        self.assertTrue(
            all(record["country_code"] == "PK" for record in self.records)
        )

    def test_dataframe_has_expected_columns(self):
        expected = {
            "schema_version", "record_id", "data_type", "provider",
            "city", "pollutant", "value", "unit",
            "observed_at_utc", "quality_status"
        }
        self.assertEqual(set(self.df.columns), expected)

    def test_dataframe_count_matches_canonical_records(self):
        self.assertEqual(self.df.count(), len(self.records))

    def test_pm25_filter_returns_records(self):
        count = self.df.filter(
            self.df.pollutant == "pm25"
        ).count()
        self.assertGreater(count, 0)

    def test_sql_groups_records_by_city(self):
        self.df.createOrReplaceTempView("m7_test_air_quality")

        result = self.spark.sql("""
            SELECT city, COUNT(*) AS observations
            FROM m7_test_air_quality
            GROUP BY city
        """)

        self.assertEqual(result.count(), 6)
        self.assertTrue(
            all(row["observations"] > 0 for row in result.collect())
        )

    def test_rdd_reduce_by_key_counts_records(self):
        rdd = self.spark.sparkContext.parallelize(self.records, 2)

        result = (
            rdd.map(lambda record: (record["city"], 1))
            .reduceByKey(lambda a, b: a + b)
            .collect()
        )

        self.assertEqual(len(result), 6)
        self.assertEqual(sum(count for _, count in result), len(self.records))

    def test_rdd_uses_two_partitions(self):
        rdd = self.spark.sparkContext.parallelize(self.records, 2)
        self.assertEqual(rdd.getNumPartitions(), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
