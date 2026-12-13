"""Overall status."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import Services, get_services
from app.schemas.system import SystemStatus
from app.services.system_service import system_status

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=SystemStatus)
async def status(services: Services = Depends(get_services)) -> SystemStatus:
    return system_status(services)
