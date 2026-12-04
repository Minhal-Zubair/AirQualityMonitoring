#!/usr/bin/env python3
"""M6: collect current Open-Meteo data and publish canonical records to Kafka."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
for entry in (str(ROOT), str(BACKEND)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from collectors.open_meteo import OpenMeteoCollector
from infrastructure.kafka.producer import KafkaRecordProducer

DEFAULT_CITIES = ("Lahore", "Karachi", "Islamabad", "Faisalabad", "Multan", "Peshawar")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Collect current modelled air-quality data and publish canonical records to Kafka."
    )
    parser.add_argument("--cities", nargs="+", default=list(DEFAULT_CITIES))
    parser.add_argument("--bootstrap-servers", default=None)
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    collector = OpenMeteoCollector()
    result = collector.collect_cities(args.cities)

    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for error in result.errors:
        print(f"ERROR: {error}")

    if not result.records:
        print("No valid records collected; nothing was published.")
        return 2

    try:
        with KafkaRecordProducer(args.bootstrap_servers) as producer:
            published = producer.publish_many(result.records)
    except Exception as exc:
        print(f"Kafka publish failed: {exc}")
        return 3

    print(f"Provider: {result.provider} (MODELLED; not ground-sensor data)")
    print(f"Cities requested: {len(args.cities)}")
    print(f"Canonical records collected: {len(result.records)}")
    print(f"Records acknowledged by Kafka: {published}")
    print("Destination topic: air-quality-raw")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
