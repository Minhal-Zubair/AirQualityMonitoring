"""M11: Persist processed canonical records and alert events to SQLite + Parquet."""
from __future__ import annotations

import argparse
import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession
import sys as _airpulse_sys
from pathlib import Path as _airpulse_Path
_airpulse_sys.path.insert(0, str(_airpulse_Path(__file__).resolve().parents[2]))
from spark.telemetry import start_telemetry_poller
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType, DoubleType
)

ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP_SERVERS = "localhost:9092"
INPUT_TOPICS = "air-quality-processed,air-quality-alerts"
QUERY_NAME = "airpulse_m11_persistence"
logger = logging.getLogger("airpulse.m11")

PERSIST_SCHEMA = StructType([
    StructField("topic", StringType(), False),
    StructField("record_id", StringType(), False),
    StructField("event_time", StringType(), True),
    StructField("city", StringType(), True),
    StructField("pollutant", StringType(), True),
    StructField("value", DoubleType(), True),
    StructField("unit", StringType(), True),
    StructField("kafka_key", StringType(), True),
    StructField("payload_json", StringType(), False),
    StructField("batch_id", LongType(), False),
])


def _first(payload: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = payload.get(key)
        if value is not None:
            return value
    return None


def normalize_payload(topic: str, kafka_key: str | None, raw_value: str,
                      batch_id: int) -> dict[str, Any] | None:
    """Normalize canonical and alert JSON without discarding the original payload."""
    try:
        payload = json.loads(raw_value)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None

    identifier = _first(payload, "record_id", "alert_id") or kafka_key
    if not identifier:
        return None
    raw_number = _first(payload, "value", "average_value", "avg_value")
    try:
        number = float(raw_number) if raw_number is not None else None
    except (TypeError, ValueError):
        number = None

    event_time = _first(payload, "observed_at_utc", "event_time", "timestamp")
    if event_time is None and isinstance(payload.get("window"), dict):
        event_time = payload["window"].get("end")

    return {
        "topic": topic,
        "record_id": str(identifier),
        "event_time": str(event_time) if event_time is not None else None,
        "city": str(payload["city"]) if payload.get("city") is not None else None,
        "pollutant": str(payload["pollutant"]) if payload.get("pollutant") is not None else None,
        "value": number,
        "unit": str(payload["unit"]) if payload.get("unit") is not None else None,
        "kafka_key": kafka_key,
        "payload_json": json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str),
        "batch_id": int(batch_id),
    }


def initialize_sqlite(db_path: str | Path) -> None:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                topic TEXT NOT NULL,
                record_id TEXT NOT NULL,
                event_time TEXT,
                city TEXT,
                pollutant TEXT,
                value REAL,
                unit TEXT,
                kafka_key TEXT,
                payload_json TEXT NOT NULL,
                batch_id INTEGER NOT NULL,
                stored_at_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                PRIMARY KEY (topic, record_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processed_batches (
                query_name TEXT NOT NULL,
                batch_id INTEGER NOT NULL,
                row_count INTEGER NOT NULL,
                completed_at_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                PRIMARY KEY (query_name, batch_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS source_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT NOT NULL,
                started_at_utc TEXT NOT NULL,
                completed_at_utc TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('success','partial','failed')),
                requests_made INTEGER NOT NULL DEFAULT 0,
                records_collected INTEGER NOT NULL DEFAULT 0,
                kafka_acknowledged INTEGER NOT NULL DEFAULT 0,
                warnings_count INTEGER NOT NULL DEFAULT 0,
                errors_count INTEGER NOT NULL DEFAULT 0,
                interval_seconds INTEGER NOT NULL DEFAULT 300,
                cities_json TEXT NOT NULL DEFAULT '[]',
                message TEXT,
                details_json TEXT NOT NULL DEFAULT '{}'
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_source_logs_completed ON source_logs(completed_at_utc)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_source_logs_status ON source_logs(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_records_event_time ON records(event_time)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_records_city ON records(city)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_records_pollutant ON records(pollutant)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_records_topic ON records(topic)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_records_batch_id ON records(batch_id)")


def batch_already_processed(db_path: str | Path, query_name: str, batch_id: int) -> bool:
    initialize_sqlite(db_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM processed_batches WHERE query_name=? AND batch_id=?",
            (query_name, int(batch_id)),
        ).fetchone()
    return row is not None


def persist_sqlite_batch(db_path: str | Path, query_name: str,
                         batch_id: int, rows: list[dict[str, Any]]) -> bool:
    """Atomically upsert records and mark a batch complete; False means already done."""
    initialize_sqlite(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        exists = conn.execute(
            "SELECT 1 FROM processed_batches WHERE query_name=? AND batch_id=?",
            (query_name, int(batch_id)),
        ).fetchone()
        if exists:
            return False
        conn.executemany("""
            INSERT INTO records
            (topic, record_id, event_time, city, pollutant, value, unit,
             kafka_key, payload_json, batch_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(topic, record_id) DO UPDATE SET
              event_time=excluded.event_time, city=excluded.city,
              pollutant=excluded.pollutant, value=excluded.value,
              unit=excluded.unit, kafka_key=excluded.kafka_key,
              payload_json=excluded.payload_json, batch_id=excluded.batch_id,
              stored_at_utc=strftime('%Y-%m-%dT%H:%M:%fZ','now')
        """, [
            (r["topic"], r["record_id"], r.get("event_time"), r.get("city"),
             r.get("pollutant"), r.get("value"), r.get("unit"),
             r.get("kafka_key"), r["payload_json"], int(batch_id))
            for r in rows
        ])
        conn.execute(
            "INSERT INTO processed_batches(query_name,batch_id,row_count) VALUES(?,?,?)",
            (query_name, int(batch_id), len(rows)),
        )
        conn.commit()
    return True


def write_parquet_batch(df: DataFrame, parquet_root: str | Path,
                        batch_id: int) -> str:
    """Write one deterministic batch directory; retries overwrite the same path."""
    target = Path(parquet_root) / f"batch_id={int(batch_id)}"
    (df.write.mode("overwrite").partitionBy("topic").parquet(str(target)))
    return str(target)


def persist_batch(batch_df: DataFrame, batch_id: int, sqlite_path: str,
                  parquet_path: str, query_name: str = QUERY_NAME) -> None:
    """foreachBatch sink: deterministic Parquet output followed by SQLite commit."""
    if batch_df.rdd.isEmpty():
        logger.info("M11 batch %s is empty", batch_id)
        return
    if batch_already_processed(sqlite_path, query_name, batch_id):
        logger.info("M11 batch %s already persisted; skipping retry", batch_id)
        return

    rows = [row.asDict(recursive=True) for row in batch_df.collect()]
    spark = batch_df.sparkSession
    parquet_df = spark.createDataFrame(rows, schema=PERSIST_SCHEMA)
    write_parquet_batch(parquet_df, parquet_path, batch_id)
    inserted = persist_sqlite_batch(sqlite_path, query_name, batch_id, rows)
    logger.info("M11 batch %s persisted (%s rows; sqlite_new=%s)",
                batch_id, len(rows), inserted)


def main() -> None:
    parser = argparse.ArgumentParser(description="AirPulse M11 SQLite + Parquet persistence")
    parser.add_argument("--sqlite-path", default=str(ROOT / "data" / "airpulse.db"))
    parser.add_argument("--parquet-path", default=str(ROOT / "data" / "parquet"))
    parser.add_argument("--checkpoint-path", default=str(ROOT / "data" / "checkpoints" / "m11_persistence"))
    parser.add_argument("--starting-offsets", choices=["earliest", "latest"], default="latest")
    args = parser.parse_args()

    initialize_sqlite(args.sqlite_path)
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("AirPulse-M11-Persistence")
        .config("spark.ui.enabled", "true")
        .config("spark.ui.port", "4042")
        .config("spark.port.maxRetries", "0")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.jars.packages", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    kafka = (spark.readStream.format("kafka")
             .option("kafka.bootstrap.servers", BOOTSTRAP_SERVERS)
             .option("subscribe", INPUT_TOPICS)
             .option("startingOffsets", args.starting_offsets)
             .option("failOnDataLoss", "false").load())

    normalized = kafka.select(
        F.col("topic"),
        F.col("key").cast("string").alias("kafka_key"),
        F.col("value").cast("string").alias("raw_value"),
    )

    # Normalize JSON in foreachBatch so both canonical and alert payloads are supported.
    def handle_batch(batch_df: DataFrame, batch_id: int) -> None:
        records = []
        for row in batch_df.toLocalIterator():
            item = normalize_payload(row.topic, row.kafka_key, row.raw_value, batch_id)
            if item is not None:
                records.append(item)
        if not records:
            logger.info("M11 batch %s had no persistable JSON messages", batch_id)
            return
        prepared = spark.createDataFrame(records, schema=PERSIST_SCHEMA)
        persist_batch(prepared, batch_id, args.sqlite_path, args.parquet_path)

    query = (normalized.writeStream.foreachBatch(handle_batch)
             .option("checkpointLocation", args.checkpoint_path)
             .trigger(processingTime="10 seconds").start())
    logger.info("M11 consuming topics: %s", INPUT_TOPICS)
    start_telemetry_poller(query, "m11")
    try:
        query.awaitTermination()
    except KeyboardInterrupt:
        logger.info("Stopping M11")
        query.stop()
    finally:
        spark.stop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
