"""The gesture mapping and timings, read from configs/gesture_commands.json."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

CONFIG = Path(__file__).resolve().parents[3] / "configs" / "gesture_commands.json"


class Speed(BaseModel):
    min: int = Field(ge=1, le=3)
    max: int = Field(ge=1, le=3)
    default: int = Field(ge=1, le=3)


class Behaviour(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mapping: dict[str, str | None]
    instant_stop: frozenset[str]
    stable_frames: int = Field(ge=1)
    stable_ms: int = Field(ge=0)
    release_frames: int = Field(ge=1)
    release_ms: int = Field(ge=0)
    cooldown_ms: int = Field(ge=0)
    hold_to_repeat: frozenset[str] = frozenset()  # these run again and again while the gesture stays in view
    turn_gap_ms: int = Field(default=0, ge=0)  # pause between repeated turns, so one turn is easy to do
    destination_gestures: dict[str, int] = {}  # finger counts that choose a house; empty = no choosing stage
    flicker_ms: int = Field(default=0, ge=0)  # a shorter dropout does not restart the hold
    idle_after_s: float = Field(gt=0)
    speed: Speed
    grid: int = Field(ge=1, le=2)  # positions run from -grid to +grid
    move_ms: tuple[int, int, int]  # at speed 1, 2 and 3
    rotate_ms: tuple[int, int, int]
    emotion_ms: int
    confirm_ms: int
    attention_ms: int


@lru_cache
def load_behaviour(path: Path = CONFIG) -> Behaviour:
    behaviour = Behaviour(**json.loads(Path(path).read_text(encoding="utf-8")))
    # Whatever the file says, the Stop gesture always stops at once.
    if "stop" not in behaviour.instant_stop or \
            any(behaviour.mapping.get(label) != "stop" for label in behaviour.instant_stop):
        raise ValueError("stop must stop at once, and instant_stop may only stop")
    return behaviour
