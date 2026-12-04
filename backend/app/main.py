"""FastAPI application factory for AirPulse Pakistan M12."""
from __future__ import annotations
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.app.api.routes import router
from backend.app.api.websocket import router as websocket_router
from backend.app.core.config import Settings
from backend.app.repositories.sqlite import SQLiteRepository
from backend.app.services.dashboard import DashboardService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("airpulse.api")


def create_app(settings: Settings | None = None, repository: SQLiteRepository | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    repository = repository or SQLiteRepository(settings.resolved_database_path())
    app = FastAPI(title=settings.app_name, version="1.0.0", description="Read-only REST API for AirPulse M11 persisted observations.", docs_url="/docs", redoc_url="/redoc")
    app.state.repository = repository
    app.state.dashboard_service = DashboardService(repository)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False, allow_methods=["GET"], allow_headers=["*"])

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        logger.exception("Unhandled API error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"error": {"code": "INTERNAL_SERVER_ERROR", "message": "An unexpected server error occurred."}})

    app.include_router(router, prefix=settings.api_prefix)
    app.include_router(websocket_router)
    return app


app = create_app()
