"""Read-only repository for the M11 SQLite persistence contract.

M11 stores normalized rows in `records` with payload_json. This repository
introspects optional columns so the API fails safely against older DB files.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class SQLiteRepository:
    def __init__(self, database_path: Path | str):
        self.database_path = Path(database_path)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(f"file:{self.database_path}?mode=ro", uri=True, timeout=3)
        conn.row_factory = sqlite3.Row
        return conn

    def database_available(self) -> bool:
        if not self.database_path.is_file():
            return False
        try:
            with self.connect() as conn:
                conn.execute("SELECT 1")
            return True
        except sqlite3.Error:
            return False

    def _records_columns(self, conn: sqlite3.Connection) -> set[str]:
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='records'").fetchone()
        if not exists:
            return set()
        return {row["name"] for row in conn.execute("PRAGMA table_info(records)")}

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict[str, Any]:
        raw = dict(row)
        payload: dict[str, Any] = {}
        payload_json = raw.get("payload_json")
        if payload_json:
            try:
                parsed = json.loads(payload_json)
                if isinstance(parsed, dict):
                    payload = parsed
            except (TypeError, json.JSONDecodeError):
                payload = {}
        result = {**payload}
        for key, value in raw.items():
            if key != "payload_json" and (key not in result or result[key] is None):
                result[key] = value
        return result

    def fetch_records(self, *, topic: str | None = None, city: str | None = None,
                      pollutant: str | None = None, start: datetime | None = None,
                      end: datetime | None = None, limit: int = 100, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        if not self.database_available():
            return [], 0
        with self.connect() as conn:
            columns = self._records_columns(conn)
            if not columns:
                return [], 0
            if topic and "topic" not in columns:
                raise sqlite3.OperationalError(
                    "Records table does not support topic-filtered queries"
                )
            clauses: list[str] = []
            params: list[Any] = []
            for field, value in (("topic", topic), ("city", city), ("pollutant", pollutant)):
                if value and field in columns:
                    clauses.append(f"{field} = ?")
                    params.append(value)
            time_column = "event_time" if "event_time" in columns else ("timestamp" if "timestamp" in columns else None)
            if time_column and start:
                clauses.append(f"julianday({time_column}) >= julianday(?)")
                params.append(start.isoformat())
            if time_column and end:
                clauses.append(f"julianday({time_column}) <= julianday(?)")
                params.append(end.isoformat())
            where = " WHERE " + " AND ".join(clauses) if clauses else ""
            total = conn.execute(f"SELECT COUNT(*) FROM records{where}", params).fetchone()[0]
            order = time_column or ("stored_at_utc" if "stored_at_utc" in columns else None)
            order_sql = f" ORDER BY {order} DESC" if order else ""
            rows = conn.execute(f"SELECT * FROM records{where}{order_sql} LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
            return [self._decode(row) for row in rows], int(total)

    def table_exists(self, table: str) -> bool:
        if not self.database_available():
            return False
        with self.connect() as conn:
            return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None

    def record_count(self, *, topic: str | None = None) -> int:
        _, count = self.fetch_records(topic=topic, limit=1)
        return count

    def latest_stored_record(self, *, topic: str) -> dict[str, Any]:
        """Return the most recently persisted record when storage timestamps exist."""
        if not self.database_available():
            return {}
        with self.connect() as conn:
            columns = self._records_columns(conn)
            if not {"topic", "stored_at_utc"}.issubset(columns):
                return {}
            row = conn.execute(
                "SELECT * FROM records WHERE topic=? ORDER BY stored_at_utc DESC LIMIT 1",
                (topic,),
            ).fetchone()
            return self._decode(row) if row is not None else {}

    def distinct_values(self, field: str, *, topic: str | None = None) -> list[str]:
        if not self.database_available():
            return []
        with self.connect() as conn:
            columns = self._records_columns(conn)
            if field not in columns:
                return []
            if topic and "topic" not in columns:
                raise sqlite3.OperationalError(
                    "Records table does not support topic-filtered queries"
                )
            where = f" WHERE {field} IS NOT NULL"
            params: tuple[str, ...] = ()
            if topic:
                where += " AND topic = ?"
                params = (topic,)
            rows = conn.execute(
                f"SELECT DISTINCT {field} FROM records{where} ORDER BY {field}",
                params,
            ).fetchall()
            return [str(row[0]) for row in rows]

    @staticmethod
    def now_utc() -> datetime:
        return datetime.now(timezone.utc)


    def source_logs(self, *, limit: int = 50) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Return persisted collector-cycle telemetry and aggregate counts."""
        if not self.database_available():
            return [], {"table_available": False, "total_cycles": 0, "successful_cycles": 0,
                        "partial_cycles": 0, "failed_cycles": 0, "records_collected": 0,
                        "kafka_acknowledged": 0, "last_success_at_utc": None}
        with self.connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='source_logs'"
            ).fetchone()
            if not exists:
                return [], {"table_available": False, "total_cycles": 0, "successful_cycles": 0,
                            "partial_cycles": 0, "failed_cycles": 0, "records_collected": 0,
                            "kafka_acknowledged": 0, "last_success_at_utc": None}
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(source_logs)")}
            required = {"id", "provider", "started_at_utc", "completed_at_utc", "status"}
            if not required.issubset(columns):
                return [], {"table_available": False, "total_cycles": 0, "successful_cycles": 0,
                            "partial_cycles": 0, "failed_cycles": 0, "records_collected": 0,
                            "kafka_acknowledged": 0, "last_success_at_utc": None}
            rows = conn.execute(
                "SELECT * FROM source_logs ORDER BY id DESC LIMIT ?", (max(1, min(limit, 200)),)
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM source_logs").fetchone()[0]
            def sum_column(name: str) -> int:
                return int(conn.execute(f"SELECT COALESCE(SUM({name}),0) FROM source_logs").fetchone()[0]) if name in columns else 0
            def count_status(status: str) -> int:
                return int(conn.execute("SELECT COUNT(*) FROM source_logs WHERE status=?", (status,)).fetchone()[0])
            last_success = conn.execute(
                "SELECT MAX(completed_at_utc) FROM source_logs WHERE status='success'"
            ).fetchone()[0]
            items: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                for field in ("cities_json", "details_json"):
                    raw = item.pop(field, None)
                    try:
                        item["cities" if field == "cities_json" else "details"] = json.loads(raw) if raw else ([] if field == "cities_json" else {})
                    except (TypeError, json.JSONDecodeError):
                        item["cities" if field == "cities_json" else "details"] = [] if field == "cities_json" else {}
                items.append(item)
            summary = {
                "table_available": True, "total_cycles": int(total),
                "successful_cycles": count_status("success"),
                "partial_cycles": count_status("partial"),
                "failed_cycles": count_status("failed"),
                "records_collected": sum_column("records_collected"),
                "kafka_acknowledged": sum_column("kafka_acknowledged"),
                "last_success_at_utc": last_success,
            }
            return items, summary
