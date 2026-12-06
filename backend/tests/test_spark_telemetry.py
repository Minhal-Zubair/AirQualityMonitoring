from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from backend.app.services import spark_telemetry as telemetry
from spark import telemetry as spark_telemetry


def test_progress_dict_is_kept_as_structured_data():
    sample = {"batchId": 31, "numInputRows": 12, "durationMs": {"triggerExecution": 40}}
    assert spark_telemetry._progress_dict(sample) == sample


def test_progress_json_string_is_parsed():
    sample = {"batchId": 32, "numInputRows": 5}
    class Progress:
        json = json.dumps(sample)
    assert spark_telemetry._progress_dict(Progress()) == sample


def test_read_progress_parses_legacy_python_dict_repr(tmp_path, monkeypatch):
    monkeypatch.setattr(telemetry, "TELEMETRY_DIR", tmp_path)
    payload = {
        "job": "m8",
        "query_status": "active",
        "progress_raw": "{'batchId': 31, 'numInputRows': 7, 'durationMs': {'triggerExecution': 55}}",
    }
    (tmp_path / "m8.json").write_text(json.dumps(payload), encoding="utf-8")

    result = telemetry._read_progress("m8")
    assert result is not None
    assert result["batchId"] == 31
    assert result["numInputRows"] == 7
    assert result["durationMs"]["triggerExecution"] == 55
    assert "progress_raw" not in result


def test_batch_exposes_structured_streaming_metrics():
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    progress = {
        "id": "query-id",
        "runId": "run-id",
        "batchId": 9,
        "observed_at_utc": now.isoformat(),
        "timestamp": now.isoformat(),
        "numInputRows": 3,
        "inputRowsPerSecond": 1.5,
        "processedRowsPerSecond": 2.0,
        "durationMs": {"triggerExecution": 60, "latestOffset": 10},
    }
    result = telemetry._batch(progress, now)
    assert result["available"] is True
    assert result["batch_fresh"] is True
    assert result["batch_id"] == 9
    assert result["num_input_rows"] == 3
    assert result["trigger_execution_ms"] == 60
    assert result["latest_offset_ms"] == 10


def test_batch_marks_old_query_snapshot_stale():
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    progress = {
        "observed_at_utc": (now - timedelta(seconds=60)).isoformat(),
        "batchId": 79,
        "timestamp": (now - timedelta(seconds=60)).isoformat(),
    }

    result = telemetry._batch(progress, now)
    assert result["available"] is False
    assert result["stale"] is True
    assert result["last_batch_id"] == 79
    assert "stale" in result["note"]


def test_batch_hides_rates_when_query_heartbeat_is_live_but_batch_is_old():
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    progress = {
        "observed_at_utc": now.isoformat(),
        "batchId": 78,
        "timestamp": (now - timedelta(minutes=2)).isoformat(),
        "inputRowsPerSecond": 12.0,
    }

    result = telemetry._batch(progress, now)
    assert result["available"] is True
    assert result["batch_fresh"] is False
    assert "input_rows_per_second" not in result


def test_snapshot_does_not_report_stale_progress_as_active(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(telemetry, "TELEMETRY_DIR", tmp_path)
    monkeypatch.setattr(telemetry, "APPS", ({"key": "m8", "name": "M8", "port": 4040},))
    monkeypatch.setattr(telemetry, "_spark_app", lambda _port: {"available": False, "active": False})
    (tmp_path / "m8.json").write_text(json.dumps({
        "query_status": "active",
        "observed_at_utc": (now - timedelta(minutes=10)).isoformat(),
        "batchId": 79,
        "timestamp": (now - timedelta(minutes=10)).isoformat(),
    }), encoding="utf-8")

    snapshot = telemetry.spark_telemetry_snapshot()
    assert snapshot["items"][0]["query_status"] == "stale"
    assert snapshot["items"][0]["streaming"]["available"] is False


def test_spark_ui_probe_uses_configured_host(monkeypatch):
    requested_urls = []

    def fake_get_json(url, timeout=2.8):
        requested_urls.append(url)
        if url.endswith("/applications?status=running"):
            return [{"id": "app-1", "name": "AirPulse test"}]
        if url.endswith("/jobs") or url.endswith("/stages") or url.endswith("/executors"):
            return []
        raise AssertionError(f"Unexpected Spark UI request: {url}")

    monkeypatch.setattr(telemetry, "_get_json", fake_get_json)
    monkeypatch.setenv("AIRPULSE_SPARK_UI_HOST", "172.25.119.45")
    result = telemetry._spark_app(4040)

    assert result["available"] is True
    assert requested_urls[0] == (
        "http://172.25.119.45:4040/api/v1/applications?status=running"
    )
