"""M11 persistence contract tests."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from spark.jobs.m11_persistence import (
    normalize_payload, initialize_sqlite, persist_sqlite_batch,
    batch_already_processed, persist_batch, write_parquet_batch,
)
from pyspark.sql import SparkSession


class TestM11Persistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = (SparkSession.builder.master("local[1]")
                     .appName("AirPulse-M11-Tests")
                     .config("spark.ui.enabled", "false")
                     .config("spark.driver.memory", "512m")
                     .config("spark.sql.shuffle.partitions", "1")
                     .getOrCreate())
        cls.spark.sparkContext.setLogLevel("ERROR")

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def sample(self, record_id="rec-001", value=12.5):
        payload = {"record_id": record_id, "city": "Lahore",
                   "pollutant": "pm25", "value": value, "unit": "µg/m³",
                   "observed_at_utc": "2026-12-04T10:00:00Z"}
        return normalize_payload("air-quality-processed", record_id,
                                 json.dumps(payload), 1)

    def test_normalize_canonical_record(self):
        row = self.sample()
        self.assertEqual(row["record_id"], "rec-001")
        self.assertEqual(row["city"], "Lahore")
        self.assertEqual(row["value"], 12.5)

    def test_normalize_alert_id_and_window_end(self):
        payload = {"alert_id": "alert-1", "city": "Karachi",
                   "pollutant": "pm25", "average_value": 42,
                   "unit": "µg/m³", "window": {"end": "2026-12-04T10:05:00Z"}}
        row = normalize_payload("air-quality-alerts", "alert-1",
                                json.dumps(payload), 2)
        self.assertEqual(row["record_id"], "alert-1")
        self.assertEqual(row["event_time"], "2026-12-04T10:05:00Z")

    def test_invalid_json_and_missing_id_are_skipped(self):
        self.assertIsNone(normalize_payload("topic", None, "{bad", 1))
        self.assertIsNone(normalize_payload("topic", None, '{"city":"Lahore"}', 1))

    def test_sqlite_upsert_and_batch_idempotency(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "airpulse.db"
            first = self.sample()
            self.assertTrue(persist_sqlite_batch(db, "test", 1, [first]))
            self.assertFalse(persist_sqlite_batch(db, "test", 1, [first]))
            changed = self.sample(value=20.0)
            self.assertTrue(persist_sqlite_batch(db, "test", 2, [changed]))
            with sqlite3.connect(db) as conn:
                rows = conn.execute("SELECT COUNT(*), value FROM records").fetchone()
                self.assertEqual(rows, (1, 20.0))
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM processed_batches").fetchone()[0], 2)

    def test_sqlite_indexes_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "airpulse.db"
            initialize_sqlite(db)
            with sqlite3.connect(db) as conn:
                indexes = {r[1] for r in conn.execute("PRAGMA index_list(records)")}
            self.assertTrue({"idx_records_event_time", "idx_records_city",
                             "idx_records_pollutant", "idx_records_topic",
                             "idx_records_batch_id"}.issubset(indexes))

    def test_parquet_batch_layout_and_readback(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = [{"topic": "air-quality-processed", "record_id": "r1",
                     "event_time": "2026-12-04T10:00:00Z", "city": "Lahore",
                     "pollutant": "pm25", "value": 12.5, "unit": "µg/m³",
                     "kafka_key": "r1", "payload_json": '{"record_id":"r1"}',
                     "batch_id": 7}]
            from spark.jobs.m11_persistence import PERSIST_SCHEMA
            df = self.spark.createDataFrame(data, schema=PERSIST_SCHEMA)
            target = Path(write_parquet_batch(df, Path(tmp) / "parquet", 7))
            self.assertTrue(target.exists())
            self.assertTrue((target / "topic=air-quality-processed").exists())
            readback = self.spark.read.parquet(str(target))
            self.assertEqual(readback.count(), 1)
            self.assertEqual(readback.first()["record_id"], "r1")

    def test_persist_batch_writes_rows_once_to_sqlite_and_parquet(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "airpulse.db"
            parquet = Path(tmp) / "parquet"
            rows = [self.sample()]

            persist_batch(self.spark, rows, 9, str(db), str(parquet))
            persist_batch(self.spark, rows, 9, str(db), str(parquet))

            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)
                self.assertEqual(
                    conn.execute("SELECT row_count FROM processed_batches WHERE batch_id=9").fetchone()[0],
                    1,
                )
            target = parquet / "batch_id=9"
            self.assertTrue((target / "_SUCCESS").exists())


if __name__ == "__main__":
    unittest.main()
