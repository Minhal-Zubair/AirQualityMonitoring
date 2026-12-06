"""Application service layer; route handlers contain no SQL/business logic."""
from __future__ import annotations
from datetime import datetime
from typing import Any
from backend.app.repositories.sqlite import SQLiteRepository


class DashboardService:
    def __init__(self, repository: SQLiteRepository):
        self.repository = repository

    def records(self, **filters: Any) -> dict[str, Any]:
        items, total = self.repository.fetch_records(**filters)
        return {"items": items, "pagination": {"limit": filters.get("limit", 100), "offset": filters.get("offset", 0), "returned": len(items), "total": total}}

    def overview(self) -> dict[str, Any]:
        available = self.repository.database_available()
        topic = "air-quality-processed"
        latest_items, _ = self.repository.fetch_records(topic=topic, limit=1) if available else ([], 0)
        latest = latest_items[0] if latest_items else {}
        latest_stored = self.repository.latest_stored_record(topic=topic) if available else {}
        return {"database": "available" if available else "unavailable",
                "record_count": self.repository.record_count(topic=topic) if available else 0,
                "cities": self.repository.distinct_values("city", topic=topic) if available else [],
                "pollutants": self.repository.distinct_values("pollutant", topic=topic) if available else [],
                "latest_observation_at_utc": latest.get("observed_at_utc") or latest.get("event_time"),
                "latest_fetched_at_utc": latest_stored.get("ingested_at_utc"),
                "latest_persisted_at_utc": latest_stored.get("stored_at_utc"),
                "latest_provider": latest_stored.get("provider"),
                "latest_data_type": latest_stored.get("data_type"),
                "data_source": "M11 SQLite air-quality-processed observations",
                "note": None if available else "Database file is not available; no observations are inferred."}

    def map_points(self, limit: int = 500) -> list[dict[str, Any]]:
        items, _ = self.repository.fetch_records(topic="air-quality-processed", limit=limit)
        points = []
        for item in items:
            lat = item.get("latitude", item.get("lat"))
            lon = item.get("longitude", item.get("lon", item.get("lng")))
            if lat is not None and lon is not None:
                try:
                    points.append({"city": item.get("city"), "latitude": float(lat), "longitude": float(lon),
                                   "record_id": item.get("record_id"), "timestamp": item.get("event_time", item.get("timestamp"))})
                except (TypeError, ValueError):
                    continue
        return points

    def analytics(self) -> dict[str, Any]:
        items, _ = self.repository.fetch_records(topic="air-quality-processed", limit=500)
        grouped: dict[str, int] = {}
        for item in items:
            key = item.get("pollutant")
            if key:
                grouped[str(key)] = grouped.get(str(key), 0) + 1
        return {"records_sampled": len(items), "records_by_pollutant": grouped,
                "note": "Counts describe a bounded sample of persisted air-quality-processed observations only; alert events are excluded. No AQI or trend values are synthesized."}

    def sources(self) -> dict[str, Any]:
        items, summary = self.repository.source_logs(limit=50)
        available = bool(summary.get("table_available"))
        return {
            "available": available,
            "items": items,
            "summary": summary,
            "note": None if available else (
                "Source log table is not present yet. Start the collector or M11 persistence "
                "service to initialize source logging; no provider activity is inferred."
            ),
            "provider": "open-meteo",
            "provider_label": "Open-Meteo / CAMS (modelled estimates)",
            "configured_interval_seconds": 300,
        }
