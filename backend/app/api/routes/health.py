"""Open endpoints: they say only whether the server is up and ready."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.dependencies import Services, get_services
from app.schemas.system import Health, Readiness
from app.services.system_service import readiness

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, summary="Is the process alive?")
async def health() -> Health:
    return Health()


@router.get("/ready", response_model=Readiness, summary="Are the required services ready?",
            responses={503: {"model": Readiness, "description": "Not ready"}})
async def ready(response: Response, services: Services = Depends(get_services)) -> Readiness:
    result = readiness(services)
    if not result.ready:
        response.status_code = 503
    return result
