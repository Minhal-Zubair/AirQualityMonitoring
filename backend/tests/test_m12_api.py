from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.repositories.sqlite import SQLiteRepository


def make_client(tmp_path):
    db = tmp_path / "test.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE records (topic TEXT, record_id TEXT, payload_json TEXT, city TEXT, pollutant TEXT, event_time TEXT, stored_at_utc TEXT, batch_id INTEGER, PRIMARY KEY(topic, record_id))")
        payload = {"record_id": "r-1", "city": "Lahore", "pollutant": "pm25", "value": 42.0, "unit": "ug/m3", "latitude": 31.52, "longitude": 74.35, "event_time": "2026-12-04T10:00:00+00:00", "data_type": "MODELLED"}
        conn.execute("INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ("air-quality-processed", "r-1", json.dumps(payload), "Lahore", "pm25", payload["event_time"], payload["event_time"], 1))
        conn.execute("INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ("air-quality-alerts", "a-1", json.dumps({"alert_id":"a-1", "city":"Lahore", "severity":"moderate"}), "Lahore", None, payload["event_time"], payload["event_time"], 1))
    return TestClient(create_app(repository=SQLiteRepository(db)))


def test_health_and_overview(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/api/v1/health").json()["database"] == "available"
    data = client.get("/api/v1/overview").json()
    assert data["record_count"] == 2
    assert data["cities"] == ["Lahore"]


def test_latest_pagination_and_city_filter(tmp_path):
    response = make_client(tmp_path).get("/api/v1/latest?city=Lahore&limit=1&offset=0")
    assert response.status_code == 200
    assert response.json()["pagination"]["returned"] == 1
    assert response.json()["pagination"]["total"] == 2


def test_history_rejects_reversed_dates(tmp_path):
    client = make_client(tmp_path)
    response = client.get("/api/v1/history?start=2026-12-05T00:00:00Z&end=2026-12-04T00:00:00Z")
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
