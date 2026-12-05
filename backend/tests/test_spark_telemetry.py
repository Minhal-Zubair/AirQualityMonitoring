from __future__ import annotations

import json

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
    progress = {
        "id": "query-id",
        "runId": "run-id",
        "batchId": 9,
        "numInputRows": 3,
        "inputRowsPerSecond": 1.5,
        "processedRowsPerSecond": 2.0,
        "durationMs": {"triggerExecution": 60, "latestOffset": 10},
    }
    result = telemetry._batch(progress)
    assert result["available"] is True
    assert result["batch_id"] == 9
    assert result["num_input_rows"] == 3
    assert result["trigger_execution_ms"] == 60
    assert result["latest_offset_ms"] == 10
