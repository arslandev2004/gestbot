"""Start and stop the camera session."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.core.exceptions import SessionActive
from app.dependencies import Services, get_services
from app.schemas.common import ErrorResponse
from app.schemas.session import SessionStatus

router = APIRouter(prefix="/session", tags=["session"])


class StartOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skeleton: bool = True


@router.get("", response_model=SessionStatus)
async def current(services: Services = Depends(get_services)) -> SessionStatus:
    return services.session.status()


@router.post("/start", response_model=SessionStatus, status_code=202,
             responses={409: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
async def start(options: StartOptions | None = None,
                services: Services = Depends(get_services)) -> SessionStatus:
    if services.dataset.running:
        raise SessionActive("Wait for the dataset test to finish, or stop it.")
    services.session.skeleton = options.skeleton if options else True
    return services.session.start()


@router.post("/stop", response_model=SessionStatus, summary="Release the camera (repeatable)")
async def stop(services: Services = Depends(get_services)) -> SessionStatus:
    return await asyncio.to_thread(services.session.stop)
