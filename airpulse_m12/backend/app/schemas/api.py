"""Stable, versioned response contracts for M12."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class HealthResponse(APIModel):
    status: str
    database: str
    timestamp_utc: datetime


class PageMeta(APIModel):
    limit: int = Field(ge=1, le=500)
    offset: int = Field(ge=0)
    returned: int = Field(ge=0)


class RecordPage(APIModel):
    items: list[dict[str, Any]]
    pagination: PageMeta


class ErrorResponse(APIModel):
    error: dict[str, Any]
