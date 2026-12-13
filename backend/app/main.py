"""Application factory. Importing this module starts nothing and loads no model."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import frontend, health, lab, model, robot, session, system
from app.api.websocket import events, video
from app.core.config import Settings
from app.core.exceptions import register_error_handlers
from app.core.lifecycle import lifespan
from app.core.logging import configure_logging
from app.core.security import LocalOnlyMiddleware, RequestLogMiddleware, require_token
from app.dependencies import build_services
from app.schemas.common import ErrorResponse
from app.schemas.events import EventType
from app.schemas.session import SessionState
from app.services.model_service import ModelService
from app.services.system_service import system_status, version

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None,
               model_service: ModelService | None = None,
               frontend_dist: Path | None = frontend.DIST) -> FastAPI:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)
    # The built-in documentation pages load scripts from the internet, so they are off.
    app = FastAPI(title="Gestro API", version=version(), lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.services = build_services(settings, model_service)
    register_error_handlers(app)

    protected = APIRouter(dependencies=[Depends(require_token)],
                          responses={401: {"model": ErrorResponse}})
    for module in (system, model, robot, session, lab):
        protected.include_router(module.router)

    @protected.get("/openapi.json", include_in_schema=False)
    async def openapi(request: Request) -> dict:
        return request.app.openapi()

    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(protected, prefix=API_PREFIX)
    app.include_router(events.router)
    app.include_router(video.router)
    services = app.state.services

    def announce_status() -> None:
        if services.session.status().state != SessionState.RUNNING:
            services.lab.interrupted("the camera stopped")
        services.events.publish(EventType.SYSTEM_STATUS,
                                system_status(services).model_dump(mode="json"))

    services.session.on_change = announce_status
    if frontend_dist:
        frontend.mount_frontend(app, frontend_dist, settings.port)

    # The last one added runs first: log, then refuse outsiders, then CORS.
    app.add_middleware(CORSMiddleware, allow_origins=sorted(settings.allowed_origins),
                       allow_methods=["GET", "POST"],
                       allow_headers=["Authorization", "Content-Type"])
    app.add_middleware(LocalOnlyMiddleware, settings=settings)
    app.add_middleware(RequestLogMiddleware)
    return app
