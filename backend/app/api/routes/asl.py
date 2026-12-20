"""Pretrained ASL model: catalogue and provenance only. Live ASL recognition is NOT wired to the camera."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.dependencies import Services, get_services

router = APIRouter(prefix="/asl", tags=["asl"])

_MODEL_DIR = Path(__file__).resolve().parents[4] / "experiments" / "asl_pretrained" / "model"
CANDIDATES = ["hello", "bye", "thankyou", "please", "yes", "no", "wait", "go", "water", "food", "happy", "sad",
              "sleep", "open", "close"]


class AslStatus(BaseModel):
    enabled: bool
    reason: str
    runtime: dict
    model: str
    licence: str
    training_data: str
    is_ieee_dataset: bool
    vocabulary_size: int
    candidates: list[str]
    live_accuracy_measured: bool


def _vocabulary() -> list[str]:
    try:
        return sorted(json.loads((_MODEL_DIR / "sign_to_prediction_index_map.json").read_text("utf-8")))
    except (OSError, ValueError):
        return []


@router.get("/status", response_model=AslStatus, summary="What the pretrained ASL model is, and why it is off")
async def status(services: Services = Depends(get_services)) -> AslStatus:
    vocabulary = _vocabulary()
    return AslStatus(
        enabled=services.asl.wanted,
        reason="Runs in its own sandboxed Holistic worker (no network) only while the ASL context is switched on. "
               "Live accuracy has not been measured by a person yet.",
        runtime=services.asl.status(),
        model="sign/kaggle-asl-signs-1st-place (TFLite, 250 signs, inference only, not retrained)",
        licence="MIT", training_data="Google Isolated Sign Language Recognition (Kaggle, PopSign)",
        is_ieee_dataset=False, vocabulary_size=len(vocabulary),
        candidates=[w for w in CANDIDATES if w in vocabulary], live_accuracy_measured=False)


@router.post("/activate", summary="Switch the ASL context on (pauses the hand-gesture detector)")
async def activate(services: Services = Depends(get_services)) -> dict:
    return services.asl.activate()


@router.post("/deactivate", summary="Switch the ASL context off and end the Holistic worker")
async def deactivate(services: Services = Depends(get_services)) -> dict:
    return services.asl.deactivate()


class Target(BaseModel):
    word: str | None = None
    record: bool = False


@router.post("/target", summary="Tell the engine which word is being signed; optionally save landmark numbers for diagnosis")
async def target(body: Target, services: Services = Depends(get_services)) -> dict:
    return services.asl.set_target(body.word, body.record)
