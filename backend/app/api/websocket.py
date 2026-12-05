"""WebSocket endpoint for live updates from records persisted by M11."""
from __future__ import annotations

import asyncio
import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.app.services.websocket_stream import fetch_new_records, latest_rowid

router = APIRouter(tags=["live-stream"])
DEFAULT_DB_PATH = "data/airpulse.db"
POLL_SECONDS = 2.0
_tracker_lock = threading.Lock()
_active_connections = 0
_last_connected_at_utc: str | None = None
_last_disconnected_at_utc: str | None = None


def websocket_snapshot() -> dict[str, Any]:
    with _tracker_lock:
        count = _active_connections
        connected = _last_connected_at_utc
        disconnected = _last_disconnected_at_utc
    return {
        "status": "available",
        "basis": "The FastAPI WebSocket endpoint is registered and active sessions are counted in-process.",
        "metrics": {
            "active_connections": count,
            "last_connected_at_utc": connected,
            "last_disconnected_at_utc": disconnected,
        },
    }


def _connection_opened() -> None:
    global _active_connections, _last_connected_at_utc
    with _tracker_lock:
        _active_connections += 1
        _last_connected_at_utc = datetime.now(timezone.utc).isoformat()


def _connection_closed() -> None:
    global _active_connections, _last_disconnected_at_utc
    with _tracker_lock:
        _active_connections = max(0, _active_connections - 1)
        _last_disconnected_at_utc = datetime.now(timezone.utc).isoformat()


def _database_path() -> str:
    return os.getenv("AIRPULSE_DB_PATH", DEFAULT_DB_PATH)


def _matches_filters(record: dict[str, Any], city: str | None, topic: str | None) -> bool:
    if city and str(record.get("city") or "").casefold() != city.casefold():
        return False
    if topic and str(record.get("topic") or "").casefold() != topic.casefold():
        return False
    return True


@router.websocket("/ws/v1/stream")
async def live_stream(websocket: WebSocket) -> None:
    """Stream newly persisted records and track currently connected clients."""
    await websocket.accept()
    _connection_opened()
    try:
        city = websocket.query_params.get("city")
        topic = websocket.query_params.get("topic")
        db_path = _database_path()
        database_state = "unknown"
        try:
            try:
                cursor = latest_rowid(db_path)
                database_state = "available"
            except (FileNotFoundError, sqlite3.Error):
                cursor = 0
                database_state = "unavailable"
            await websocket.send_json({
                "type": "connected",
                "message": "Live stream connected; waiting for newly persisted records.",
                "database": database_state,
                "filters": {"city": city, "topic": topic},
                "poll_interval_seconds": POLL_SECONDS,
            })
            while True:
                try:
                    message = await asyncio.wait_for(websocket.receive_text(), timeout=POLL_SECONDS)
                    if message.strip().casefold() in {"ping", '{"type":"ping"}'}:
                        await websocket.send_json({"type": "pong"})
                except asyncio.TimeoutError:
                    pass
                try:
                    records = fetch_new_records(db_path, cursor)
                    if database_state != "available":
                        database_state = "available"
                        await websocket.send_json({"type": "status", "database": "available"})
                    if records:
                        cursor = max(cursor, max(int(item["rowid"]) for item in records))
                        for record in records:
                            if _matches_filters(record, city, topic):
                                await websocket.send_json({"type": "record", "record": record})
                except (FileNotFoundError, sqlite3.Error) as exc:
                    if database_state != "unavailable":
                        database_state = "unavailable"
                        await websocket.send_json({"type": "status", "database": "unavailable", "detail": str(exc)})
                except (RuntimeError, OSError):
                    break
        except WebSocketDisconnect:
            pass
        except (RuntimeError, OSError):
            pass
    finally:
        _connection_closed()
