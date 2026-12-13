"""Safe facts about the loaded model."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import Services, get_services
from app.schemas.model import ModelInfo

router = APIRouter(prefix="/model", tags=["model"])


@router.get("/info", response_model=ModelInfo)
async def info(services: Services = Depends(get_services)) -> ModelInfo:
    return services.model.info()
