"""State of the virtual robot."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict


class RobotState(StrEnum):
    IDLE = "idle"
    ACTIVE = "active"  # started and ready
    MOVING = "moving"
    ROTATING = "rotating"
    HAPPY = "happy"
    DISAPPOINTED = "disappointed"
    CELEBRATING = "celebrating"
    DANCING = "dancing"
    ATTENTION = "attention"
    GREETING = "greeting"
    PAUSED = "paused"
    STOPPED = "stopped"
    DISCONNECTED = "disconnected"  # halted because the last client went away


HALTED = (RobotState.STOPPED, RobotState.DISCONNECTED)  # only Resume releases these
# Doing something: a lost connection or the end of a session must halt these.
ENGAGED = tuple(s for s in RobotState if s not in (*HALTED, RobotState.IDLE))

Heading = Literal["up", "right", "down", "left"]
Command = Literal["start", "pause", "resume_pause", "forward", "backward", "rotate", "rotate_left", "faster", "slower", "mute",
                  "happy", "disappointed", "celebrate", "dance", "confirm", "attention", "greet", "home"]


class Position(BaseModel):
    x: int = 0
    y: int = 0


class LastAction(BaseModel):
    command: str
    source: Literal["gesture", "button"]
    gesture: str | None = None
    accepted: bool
    message: str  # why the robot did, or did not do, something
    at: datetime


class RobotStatus(BaseModel):
    state: RobotState
    latched: bool
    reason: str
    revision: int
    updated_at: datetime
    action: str | None = None  # the command being animated
    speed: int = 2
    muted: bool = False
    position: Position = Position()
    heading: Heading = "right"
    last_action: LastAction | None = None


class RobotCommandResult(RobotStatus):
    changed: bool


class RobotCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: Command
