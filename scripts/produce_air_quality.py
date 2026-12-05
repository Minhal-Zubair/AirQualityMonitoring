#!/usr/bin/env python3
"""Continuously collect modelled Open-Meteo air quality and publish to Kafka."""
from __future__ import annotations

import argparse
import logging
import sys
import time
import json
import sqlite3
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
for entry in (str(ROOT), str(BACKEND)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from collectors.open_meteo import OpenMeteoCollector
from infrastructure.kafka.producer import KafkaRecordProducer

DEFAULT_CITIES = ("Lahore", "Karachi", "Islamabad", "Faisalabad", "Multan", "Peshawar")



def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def initialize_source_logs(db_path: Path) -> None:
    """Create source telemetry table without altering existing observation data."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path, timeout=10) as conn:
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


def save_source_cycle(db_path: Path, *, started_at: str, completed_at: str,
                      status: str, requests_made: int, records_collected: int,
                      kafka_acknowledged: int, warnings: list[str], errors: list[str],
                      interval_seconds: int, cities: list[str], message: str | None = None) -> None:
    with sqlite3.connect(db_path, timeout=10) as conn:
        conn.execute("""
            INSERT INTO source_logs (
                provider, started_at_utc, completed_at_utc, status, requests_made,
                records_collected, kafka_acknowledged, warnings_count, errors_count,
                interval_seconds, cities_json, message, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "open-meteo", started_at, completed_at, status, requests_made,
            records_collected, kafka_acknowledged, len(warnings), len(errors),
            interval_seconds, json.dumps(cities), message,
            json.dumps({"warnings": warnings, "errors": errors}, ensure_ascii=False),
        ))



def main() -> int:
    parser = argparse.ArgumentParser(
        description="Poll Open-Meteo and publish modelled air-quality records to Kafka."
    )
    parser.add_argument("--cities", nargs="+", default=list(DEFAULT_CITIES))
    parser.add_argument("--bootstrap-servers", default=None)
    parser.add_argument("--interval-seconds", type=int, default=300)
    parser.add_argument("--once", action="store_true", help="Collect only once and exit.")
    args = parser.parse_args()

    if args.interval_seconds < 60:
        parser.error("--interval-seconds must be at least 60.")

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    collector = OpenMeteoCollector()
    db_path = Path(os.getenv("AIRPULSE_DB_PATH", str(ROOT / "data" / "airpulse.db"))).expanduser()
    if not db_path.is_absolute():
        db_path = ROOT / db_path
    initialize_source_logs(db_path)
    cycle = 0

    print("AirPulse collector started.")
    print("Provider: Open-Meteo / CAMS (MODELLED, not ground-sensor data)")
    print(f"Cities: {', '.join(args.cities)}")
    print(f"Polling interval: {'once' if args.once else str(args.interval_seconds) + ' seconds'}")

    try:
        with KafkaRecordProducer(args.bootstrap_servers) as producer:
            while True:
                cycle += 1
                print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Collection cycle {cycle}")

                started_at = _utc_now()
                requests_made = records_collected = published = 0
                warnings: list[str] = []
                errors: list[str] = []
                message = None
                try:
                    result = collector.collect_cities(args.cities)
                    warnings = list(result.warnings)
                    errors = list(result.errors)
                    records_collected = len(result.records)
                    requests_made = int(result.requests_made)

                    for warning in warnings:
                        print(f"WARNING: {warning}")
                    for error in errors:
                        print(f"ERROR: {error}")

                    for record in result.records:
                        producer.publish(record)
                        published += 1
                    if (errors or warnings) and records_collected:
                        status = "partial"
                    elif errors or records_collected == 0 or published != records_collected:
                        status = "failed"
                    else:
                        status = "success"
                    message = f"{published} Kafka acknowledgements for {records_collected} collected records"
                    print(f"Requests: {requests_made}")
                    print(f"Records collected: {records_collected}")
                    print(f"Records acknowledged by Kafka: {published}")
                    print("Topic: air-quality-raw")
                except Exception as exc:
                    status = "failed"
                    message = f"{type(exc).__name__}: {exc}"
                    errors.append(message)
                    print(f"Collection/publish cycle failed: {message}")
                finally:
                    try:
                        save_source_cycle(
                            db_path, started_at=started_at, completed_at=_utc_now(),
                            status=status, requests_made=requests_made,
                            records_collected=records_collected, kafka_acknowledged=published,
                            warnings=warnings, errors=errors, interval_seconds=args.interval_seconds,
                            cities=list(args.cities), message=message,
                        )
                    except Exception as log_exc:
                        print(f"WARNING: could not persist source log: {type(log_exc).__name__}: {log_exc}")

                if args.once:
                    return 0

                print(f"Next collection in {args.interval_seconds} seconds. Press Ctrl+C to stop.")
                time.sleep(args.interval_seconds)

    except KeyboardInterrupt:
        print("\nCollector stopped by user.")
        return 0
    except Exception as exc:
        failure = f"{type(exc).__name__}: {exc}"
        print(f"Kafka producer could not start: {failure}")
        try:
            now = _utc_now()
            save_source_cycle(
                db_path, started_at=now, completed_at=now, status="failed",
                requests_made=0, records_collected=0, kafka_acknowledged=0,
                warnings=[], errors=[failure], interval_seconds=args.interval_seconds,
                cities=list(args.cities), message="Kafka producer initialization failed",
            )
        except Exception as log_exc:
            print(f"WARNING: could not persist startup failure: {type(log_exc).__name__}: {log_exc}")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
