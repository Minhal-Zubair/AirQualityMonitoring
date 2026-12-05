from __future__ import annotations
import json
import sqlite3
from backend.app.main import create_app
from backend.app.repositories.sqlite import SQLiteRepository
from fastapi.testclient import TestClient


def make_client(tmp_path):
    db = tmp_path / "airpulse.db"
    with sqlite3.connect(db) as conn:
        conn.execute("""CREATE TABLE records (
            topic TEXT, record_id TEXT, payload_json TEXT, city TEXT,
            pollutant TEXT, event_time TEXT, stored_at_utc TEXT, batch_id INTEGER,
            PRIMARY KEY(topic, record_id))""")
        conn.execute("""CREATE TABLE source_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL,
            started_at_utc TEXT NOT NULL, completed_at_utc TEXT NOT NULL,
            status TEXT NOT NULL, requests_made INTEGER NOT NULL,
            records_collected INTEGER NOT NULL, kafka_acknowledged INTEGER NOT NULL,
            warnings_count INTEGER NOT NULL, errors_count INTEGER NOT NULL,
            interval_seconds INTEGER NOT NULL, cities_json TEXT NOT NULL,
            message TEXT, details_json TEXT NOT NULL)""")
        conn.execute("""INSERT INTO source_logs (
            provider,started_at_utc,completed_at_utc,status,requests_made,
            records_collected,kafka_acknowledged,warnings_count,errors_count,
            interval_seconds,cities_json,message,details_json
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            "open-meteo", "2026-12-05T10:00:00Z", "2026-12-05T10:00:05Z",
            "success", 6, 36, 36, 0, 0, 300,
            json.dumps(["Lahore","Karachi"]), "36 Kafka acknowledgements",
            json.dumps({"warnings":[],"errors":[]}),
        ))
    return TestClient(create_app(repository=SQLiteRepository(db)))


def test_sources_returns_persisted_collector_metrics(tmp_path):
    response = make_client(tmp_path).get("/api/v1/sources")
    assert response.status_code == 200
    data = response.json()
    assert data["available"] is True
    assert data["summary"]["total_cycles"] == 1
    assert data["summary"]["successful_cycles"] == 1
    assert data["summary"]["records_collected"] == 36
    assert data["summary"]["kafka_acknowledged"] == 36
    assert data["items"][0]["cities"] == ["Lahore", "Karachi"]
    assert data["items"][0]["details"]["errors"] == []


def test_sources_reports_missing_table_without_inventing_rows(tmp_path):
    db = tmp_path / "no-source-logs.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE records (topic TEXT, record_id TEXT, payload_json TEXT)")
    client = TestClient(create_app(repository=SQLiteRepository(db)))
    data = client.get("/api/v1/sources").json()
    assert data["available"] is False
    assert data["items"] == []
    assert data["summary"]["total_cycles"] == 0
