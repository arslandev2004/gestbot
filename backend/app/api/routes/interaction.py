"""How recognised gestures drive the delivery mission: profile, sources, the dynamic opt-in and direction swap."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.dependencies import Services, get_services

router = APIRouter(prefix="/interaction", tags=["interaction"])


class InteractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["standard", "mission"] | None = None
    sources: Literal["hybrid", "static", "dynamic"] | None = None
    dynamic: bool | None = None
    swap_directions: bool | None = None


class CalibrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capture: Literal["up", "down", "left", "right"] | None = None
    cancel: bool = False
    reset: bool = False
    centres: dict[Literal["up", "down", "left", "right"], float] | None = None  # restore a saved calibration
    flip_x: bool = False


@router.get("/calibration")
async def get_calibration(services: Services = Depends(get_services)) -> dict:
    return services.recognition.directions.state()


@router.post("/calibration", summary="Learn the person's own pointing angles (needs the camera for capture)")
async def calibrate(body: CalibrationRequest, services: Services = Depends(get_services)) -> dict:
    reader = services.recognition.directions
    if body.reset:
        reader.reset()
    elif body.centres is not None:
        reader.restore(body.centres, body.flip_x)
    elif body.cancel:
        reader.cancel()
    elif body.capture:
        reader.capture(body.capture)
        services.commands.reset()
    return reader.state()


class ObserveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    on: bool


@router.post("/observe", summary="Show recognition without driving the robot; expires unless repeated")
async def observe(body: ObserveRequest, services: Services = Depends(get_services)) -> dict:
    services.recognition.observe(body.on)
    return {"observing": services.recognition.observing}


@router.get("")
async def get_interaction(services: Services = Depends(get_services)) -> dict:
    return services.hybrid.state()


@router.post("")
async def set_interaction(body: InteractionRequest, services: Services = Depends(get_services)) -> dict:
    state = services.hybrid.configure(body.mode, body.sources, body.dynamic, body.swap_directions)
    services.commands.reset()  # a half-held gesture must not carry into the new profile
    return state
