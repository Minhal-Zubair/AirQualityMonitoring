from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.websocket import router
from backend.app.services.websocket_stream import fetch_new_records, latest_rowid


@pytest.fixture
def database(tmp_path: Path) -> Path:
    path = tmp_path / "airpulse.db"
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TABLE records (
                topic TEXT NOT NULL,
                record_id TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                city TEXT,
                pollutant TEXT,
                batch_id TEXT,
                stored_at_utc TEXT,
                PRIMARY KEY (topic, record_id)
            )"""
        )
        connection.execute(
            "INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("air-quality-processed", "r-001", json.dumps({"aqi": 42}), "Lahore", "pm2_5", "b-1", "2026-12-04T10:00:00Z"),
        )
    return path


def test_latest_rowid_and_new_records_are_read_only(database: Path) -> None:
    assert latest_rowid(database) == 1
    rows = fetch_new_records(database, 0)
    assert len(rows) == 1
    assert rows[0]["record_id"] == "r-001"
    assert rows[0]["payload"] == {"aqi": 42}
    assert fetch_new_records(database, 1) == []
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 1


def test_fetch_limit_is_bounded(database: Path) -> None:
    rows = fetch_new_records(database, 0, limit=0)
    assert len(rows) == 1


def test_missing_database_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        latest_rowid(tmp_path / "missing.db")


def test_websocket_connects_and_reports_database_state(database: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AIRPULSE_DB_PATH", str(database))
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/v1/stream?city=Lahore") as websocket:
            message = websocket.receive_json()
            assert message["type"] == "connected"
            assert message["database"] == "available"
            assert message["filters"]["city"] == "Lahore"


def test_websocket_reports_missing_database(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("AIRPULSE_DB_PATH", str(tmp_path / "missing.db"))
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/v1/stream") as websocket:
            message = websocket.receive_json()
            assert message["type"] == "connected"
            assert message["database"] == "unavailable"


def test_websocket_streams_newly_persisted_record(database: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AIRPULSE_DB_PATH", str(database))
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/v1/stream") as websocket:
            connected = websocket.receive_json()
            assert connected["type"] == "connected"

            with sqlite3.connect(database) as connection:
                connection.execute(
                    "INSERT INTO records VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ("air-quality-processed", "r-002", json.dumps({"value": 12}), "Karachi", "pm10", "b-2", "2026-12-06T09:00:00Z"),
                )

            message = websocket.receive_json()
            assert message["type"] == "record"
            assert message["record"]["record_id"] == "r-002"
            assert message["record"]["payload"] == {"value": 12}
