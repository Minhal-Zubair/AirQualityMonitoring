"""Read-only SQLite polling helpers for the AirPulse WebSocket stream."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_BATCH_SIZE = 200


def _readonly_connection(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"AirPulse database does not exist: {path}")
    uri = f"file:{path.as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=2.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def latest_rowid(db_path: str | Path) -> int:
    """Return the current records high-water mark; never creates or writes a DB."""
    with _readonly_connection(db_path) as connection:
        row = connection.execute("SELECT COALESCE(MAX(rowid), 0) AS high_water FROM records").fetchone()
        return int(row["high_water"])


def fetch_new_records(
    db_path: str | Path,
    after_rowid: int,
    *,
    limit: int = DEFAULT_BATCH_SIZE,
) -> list[dict[str, Any]]:
    """Fetch persisted records newer than after_rowid in insertion order."""
    safe_limit = max(1, min(int(limit), 1000))
    with _readonly_connection(db_path) as connection:
        rows = connection.execute(
            """SELECT rowid AS stream_rowid, topic, record_id, payload_json,
                      city, pollutant, batch_id, stored_at_utc
               FROM records
               WHERE rowid > ?
               ORDER BY rowid ASC
               LIMIT ?""",
            (int(after_rowid), safe_limit),
        ).fetchall()

    events: list[dict[str, Any]] = []
    for row in rows:
        payload: Any = row["payload_json"]
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except (json.JSONDecodeError, TypeError):
                # Preserve the stored value rather than silently dropping it.
                pass
        events.append(
            {
                "rowid": int(row["stream_rowid"]),
                "topic": row["topic"],
                "record_id": row["record_id"],
                "payload": payload,
                "city": row["city"],
                "pollutant": row["pollutant"],
                "batch_id": row["batch_id"],
                "stored_at_utc": row["stored_at_utc"],
            }
        )
    return events
