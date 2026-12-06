"""Versioned REST API routes."""
from __future__ import annotations
import logging
from datetime import datetime, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from backend.app.services.observability import pdc_snapshot, system_snapshot
from backend.app.services.spark_telemetry import spark_telemetry_snapshot
from backend.app.api.websocket import websocket_snapshot
from backend.app.services.dashboard import DashboardService

logger = logging.getLogger("airpulse.api")
router = APIRouter()


def service(request: Request) -> DashboardService:
    return request.app.state.dashboard_service


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _validate_dates(start: datetime | None, end: datetime | None) -> None:
    if start and end and start > end:
        raise HTTPException(status_code=422, detail={"code": "INVALID_DATE_RANGE", "message": "start must be earlier than or equal to end"})


@router.get("/health")
def health(request: Request):
    repo = request.app.state.repository
    db_ok = repo.database_available()
    return {"status": "ok" if db_ok else "degraded", "database": "available" if db_ok else "unavailable", "timestamp_utc": datetime.now(timezone.utc)}


@router.get("/overview")
def overview(svc: Annotated[DashboardService, Depends(service)]):
    return svc.overview()


@router.get("/cities")
def cities(svc: Annotated[DashboardService, Depends(service)]):
    names = svc.repository.distinct_values("city", topic="air-quality-processed")
    return {"items": [{"name": name} for name in names], "count": len(names)}


@router.get("/latest")
def latest(
    svc: Annotated[DashboardService, Depends(service)],
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    city: str | None = None,
    pollutant: str | None = None,
    topic: str | None = None,
):
    return svc.records(limit=limit, offset=offset, city=city, pollutant=pollutant, topic=topic)


@router.get("/history")
def history(svc: Annotated[DashboardService, Depends(service)], start: datetime | None = None, end: datetime | None = None,
            city: str | None = None, pollutant: str | None = None, topic: str | None = "air-quality-processed",
            limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    start = _as_utc(start)
    end = _as_utc(end)
    _validate_dates(start, end)
    return svc.records(start=start, end=end, city=city, pollutant=pollutant, topic=topic, limit=limit, offset=offset)


@router.get("/map")
def map_data(svc: Annotated[DashboardService, Depends(service)], limit: int = Query(500, ge=1, le=500)):
    points = svc.map_points(limit)
    return {"items": points, "count": len(points), "note": "Only records with stored coordinates are included."}


@router.get("/analytics")
def analytics(svc: Annotated[DashboardService, Depends(service)]):
    return svc.analytics()


@router.get("/alerts")
def alerts(svc: Annotated[DashboardService, Depends(service)], limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    return svc.records(topic="air-quality-alerts", limit=limit, offset=offset)


@router.get("/sources")
def sources(svc: Annotated[DashboardService, Depends(service)]):
    return svc.sources()


@router.get("/pdc")
def pdc(request: Request):
    """Return actual saved M19 benchmark summaries, newest first."""
    project_root = getattr(request.app.state, "project_root", None)
    return pdc_snapshot(project_root)


@router.get("/spark-telemetry")
def spark_telemetry():
    """Return live Spark UI counters and latest Structured Streaming progress."""
    return spark_telemetry_snapshot()


@router.get("/system")
def system(request: Request):
    """Return measured health for API, storage, streaming and live updates."""
    return system_snapshot(request.app.state.repository, websocket_probe=websocket_snapshot)
