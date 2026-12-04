"""Environment-based collector configuration (M4). Keys are never logged or repr'd."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping, Optional

from .errors import MissingApiKeyError


def _float_env(env, name, default):
    try:
        return float(env.get(name, default))
    except (TypeError, ValueError):
        return default


def _int_env(env, name, default):
    try:
        return int(env.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class CollectorSettings:
    timeout_seconds: float = 20.0
    max_retries: int = 2
    openaq_api_key: Optional[str] = field(default=None, repr=False)

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "CollectorSettings":
        env = os.environ if env is None else env
        key = (env.get("OPENAQ_API_KEY") or "").strip() or None
        return cls(timeout_seconds=max(1.0, _float_env(env, "AIRPULSE_HTTP_TIMEOUT_SECONDS", 20.0)),
                   max_retries=min(5, max(0, _int_env(env, "AIRPULSE_HTTP_MAX_RETRIES", 2))),
                   openaq_api_key=key)

    def require_openaq_key(self) -> str:
        if not self.openaq_api_key:
            raise MissingApiKeyError("OPENAQ_API_KEY is not set; export it in your shell (never commit it)")
        return self.openaq_api_key
