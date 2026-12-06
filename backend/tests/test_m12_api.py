from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.repositories.sqlite import SQLiteRepository


def make_client(tmp_path):
    db = tmp_path / "test.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE records (topic TEXT, record_id TEXT, payload_json TEXT, city TEXT, pollutant TEXT, event_time TEXT, stored_at_utc TEXT, batch_id INTEGER, PRIMARY KEY(topic, record_id))")
        payload = {"record_id": "r-1", "city": "Lahore", "pollutant": "pm25", "value": 42.0, "unit": "ug/m3", "latitude": 31.52, "longitude": 74.35, "event_time": "2026-12-04T10:00:00+00:00", "observed_at_utc": "2026-12-04T10:00:00+00:00", "ingested_at_utc": "2026-12-04T10:20:00+00:00", "provider": "open-meteo", "data_type": "MODELLED"}
        conn.execute("INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ("air-quality-processed", "r-1", json.dumps(payload), "Lahore", "pm25", payload["event_time"], "2026-12-04T10:22:00+00:00", 1))
        conn.execute("INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ("air-quality-alerts", "a-1", json.dumps({"alert_id":"a-1", "city":"Karachi", "severity":"moderate", "latitude":33.69, "longitude":73.05}), "Karachi", "o3", payload["event_time"], payload["event_time"], 1))
    return TestClient(create_app(repository=SQLiteRepository(db)))


def test_health_and_overview(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/v1/health").json()["database"] == "available"
    data = client.get("/api/v1/overview").json()
    assert data["record_count"] == 1
    assert data["cities"] == ["Lahore"]
    assert data["pollutants"] == ["pm25"]
    assert data["latest_observation_at_utc"] == "2026-12-04T10:00:00+00:00"
    assert data["latest_fetched_at_utc"] == "2026-12-04T10:20:00+00:00"
    assert data["latest_persisted_at_utc"] == "2026-12-04T10:22:00+00:00"
    assert data["latest_provider"] == "open-meteo"
    assert data["latest_data_type"] == "MODELLED"


def test_city_and_history_endpoints_exclude_alert_events_by_default(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/v1/cities").json()["items"] == [{"name": "Lahore"}]
    history = client.get("/api/v1/history").json()
    assert history["pagination"]["total"] == 1
    assert history["items"][0]["topic"] == "air-quality-processed"


def test_latest_pagination_and_city_filter(tmp_path):
    response = make_client(tmp_path).get("/api/v1/latest?city=Lahore&limit=1&offset=0")
    assert response.status_code == 200
    assert response.json()["pagination"]["returned"] == 1
    assert response.json()["pagination"]["total"] == 1


def test_latest_can_filter_to_processed_observations(tmp_path):
    response = make_client(tmp_path).get("/api/v1/latest?topic=air-quality-processed&limit=500")
    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 1
    assert response.json()["items"][0]["topic"] == "air-quality-processed"


def test_analytics_counts_only_processed_observations(tmp_path):
    data = make_client(tmp_path).get("/api/v1/analytics").json()
    assert data["records_sampled"] == 1
    assert data["records_by_pollutant"] == {"pm25": 1}


def test_topic_filter_is_not_silently_ignored_for_legacy_schema(tmp_path):
    db = tmp_path / "legacy.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE records (record_id TEXT, payload_json TEXT)")

    repository = SQLiteRepository(db)
    with pytest.raises(sqlite3.OperationalError, match="topic-filtered"):
        repository.fetch_records(topic="air-quality-processed", limit=1)


def test_history_rejects_reversed_dates(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/api/v1/history?start=2026-12-05T00:00:00Z&end=2026-12-04T00:00:00Z")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_DATE_RANGE"


def test_history_normalizes_mixed_timezone_boundaries(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/api/v1/history", params={
        "start": "2026-12-04T15:00:00+05:00",
        "end": "2026-12-04T10:00:00",
    })
    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 1


def test_history_rejects_reversed_mixed_timezone_boundaries(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/api/v1/history", params={
        "start": "2026-12-04T10:00:00Z",
        "end": "2026-12-04T09:00:00",
    })
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_DATE_RANGE"


def test_map_only_returns_rows_with_coordinates(tmp_path):
    data = make_client(tmp_path).get("/api/v1/map").json()
    assert data["count"] == 1
    assert data["items"][0]["latitude"] == 31.52


def test_alerts_filter_topic(tmp_path):
    data = make_client(tmp_path).get("/api/v1/alerts").json()
    assert data["pagination"]["total"] == 1
    assert data["items"][0]["record_id"] == "a-1"


def test_pdc_does_not_invent_benchmarks(tmp_path, monkeypatch):
    from backend.app.services import observability
    monkeypatch.setattr(observability, "PROJECT_ROOT", tmp_path)
    data = make_client(tmp_path).get("/api/v1/pdc").json()
    assert data["benchmark_artifacts_available"] is False
    assert data["items"] == []


def test_sources_and_system_are_explicit_about_unknowns(tmp_path, monkeypatch):
    from backend.app.services import observability
    monkeypatch.setattr(observability, '_probe_kafka', lambda: {'status': 'unknown', 'basis': 'test probe'})
    monkeypatch.setattr(observability, '_probe_spark', lambda: {'status': 'unknown', 'basis': 'test probe'})
    client = make_client(tmp_path)
    assert client.get("/api/v1/sources").json()["available"] is False
    system = client.get("/api/v1/system").json()["components"]
    assert system["kafka"] == "unknown"
    assert system["spark"] == "unknown"
    assert system["websocket"] == "available"


def test_openapi_is_available(tmp_path):
    response = make_client(tmp_path).get("/openapi.json")
    assert response.status_code == 200
    assert "/api/v1/history" in response.json()["paths"]
