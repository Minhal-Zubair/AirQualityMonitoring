from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from backend.app.services.observability import load_benchmark_summaries, pdc_snapshot, system_snapshot
from backend.app.services import observability


def test_loads_only_valid_m19_summary_artifacts(tmp_path: Path):
    run_dir = tmp_path / "data" / "benchmarks" / "m19-run-a"
    run_dir.mkdir(parents=True)
    (run_dir / "summary.json").write_text(
        json.dumps({"run_id": "run-a", "created_at_utc": "2026-12-05T09:00:00Z", "sequential": {"average_seconds": 1.2}}),
        encoding="utf-8",
    )
    invalid_dir = tmp_path / "data" / "benchmarks" / "m19-bad"
    invalid_dir.mkdir(parents=True)
    (invalid_dir / "summary.json").write_text("{broken", encoding="utf-8")
    (tmp_path / "data" / "benchmarks" / "m19-no-summary").mkdir()

    results = load_benchmark_summaries(tmp_path)
    assert len(results) == 1
    assert results[0]["run_id"] == "run-a"
    assert results[0]["artifact_file"].endswith("m19-run-a/summary.json")


def test_pdc_snapshot_reports_empty_without_fabricating_values(tmp_path: Path):
    result = pdc_snapshot(tmp_path)
    assert result["benchmark_artifacts_available"] is False
    assert result["items"] == []
    assert result["latest_run_id"] is None


class HealthyRepository:
    def database_available(self) -> bool:
        return True


class UnhealthyRepository:
    def database_available(self) -> bool:
        return False


def test_system_snapshot_uses_injected_live_probe_evidence():
    result = system_snapshot(
        HealthyRepository(),
        kafka_probe=lambda: {"status": "available", "basis": "mock broker probe"},
        spark_probe=lambda: {"status": "degraded", "basis": "mock Spark probe"},
        websocket_probe=lambda: {"status": "available", "basis": "mock WebSocket tracker", "metrics": {"active_connections": 0}},
    )
    assert result["components"]["api"] == "available"
    assert result["components"]["database"] == "available"
    assert result["components"]["kafka"] == "available"
    assert result["components"]["spark"] == "degraded"
    assert result["components"]["websocket"] == "available"


def test_system_snapshot_reports_database_failure():
    result = system_snapshot(UnhealthyRepository())
    assert result["components"]["database"] == "unavailable"


class CollectorRepository(HealthyRepository):
    def __init__(self, latest_status: str, completed_at: str):
        self.latest_status = latest_status
        self.completed_at = completed_at

    def source_logs(self, *, limit: int):
        return ([{"status": self.latest_status, "completed_at_utc": self.completed_at}], {
            "table_available": True,
            "total_cycles": 4,
            "successful_cycles": 3,
            "partial_cycles": 0,
            "failed_cycles": 1,
            "records_collected": 10,
            "kafka_acknowledged": 10,
            "last_success_at_utc": self.completed_at if self.latest_status == "success" else None,
        })


def test_collector_status_uses_latest_cycle_not_lifetime_failures():
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    repository = CollectorRepository("success", "2026-12-06T09:59:00Z")
    result = observability._probe_collector(repository, now)
    assert result["status"] == "available"
    assert result["metrics"]["failed_cycles"] == 1
    assert result["metrics"]["latest_cycle_status"] == "success"


def test_collector_status_is_degraded_when_latest_cycle_is_stale():
    now = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    repository = CollectorRepository("success", "2026-12-06T09:44:00Z")
    result = observability._probe_collector(repository, now)
    assert result["status"] == "degraded"
    assert result["metrics"]["latest_cycle_age_seconds"] == 960
