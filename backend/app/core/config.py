"""M12 application settings."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "AirPulse Pakistan API"
    api_prefix: str = "/api/v1"
    database_path: str = "data/airpulse.db"
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)

    @classmethod
    def from_env(cls) -> "Settings":
        raw_origins = os.getenv("AIRPULSE_CORS_ORIGINS", "http://localhost:5173")
        origins = tuple(x.strip() for x in raw_origins.split(",") if x.strip())
        return cls(
            database_path=os.getenv("AIRPULSE_DB_PATH", "data/airpulse.db"),
            cors_origins=origins,
        )

    def resolved_database_path(self) -> Path:
        path = Path(self.database_path).expanduser()
        return path if path.is_absolute() else Path.cwd() / path
