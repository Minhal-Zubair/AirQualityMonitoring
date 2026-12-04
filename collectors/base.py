"""Shared result container for collectors (M4)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from app.schemas import CanonicalRecord


@dataclass
class CollectionResult:
    provider: str
    records: List[CanonicalRecord] = field(default_factory=list)
    rejected: List[Dict[str, Any]] = field(default_factory=list)   # {"reason": [...codes], "context": {...}}
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)      # per-city/location failures, safe text
    requests_made: int = 0

    def reject(self, codes, **context) -> None:
        self.rejected.append({"reason": list(codes), "context": context})

    @property
    def empty(self) -> bool:
        return not self.records
