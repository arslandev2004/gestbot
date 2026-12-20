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
Command = Literal["start", "pause", "resume_pause", "forward", "backward", "rotate", "rotate_left", "rotate_180", "faster", "slower",
                  "mute", "happy", "disappointed", "celebrate", "dance", "confirm", "attention", "greet", "home", "pickup", "deliver",
                  "return_depot", "walk_up", "walk_down", "walk_left", "walk_right"]


class Position(BaseModel):
    x: int = 0
    y: int = 0


MissionState = Literal["ready", "navigate_to_pickup", "package_collected", "transporting", "delivery_completed"]


class House(BaseModel):
    number: int
    x: int
    y: int


class DestinationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    house: Literal[1, 2, 3, 4]


class MissionEvent(BaseModel):
    """What the last pickup / delivery / blocked move did; `seq` changes with every one so the UI can flash it."""
    kind: Literal["pickup", "deliver", "blocked", "stopped", "reset", "destination", "return"]
    ok: bool
    message: str
    seq: int


class MissionStatus(BaseModel):
    """The delivery mission. The backend owns it; the browser only draws it."""
    state: MissionState = "ready"
    package: Literal["at_pickup", "on_robot", "delivered"] = "at_pickup"
    objective: str = ""
    commands: int = 0  # accepted commands during the mission
    blocked: int = 0  # moves refused by an obstacle or the edge
    started_at: datetime | None = None
    finished_at: datetime | None = None
    elapsed_s: float | None = None  # set when the delivery completes
    can_pickup: bool = False
    can_deliver: bool = False
    can_return: bool = False  # not carrying the package, not at the depot already, and a clear route exists
    returning: bool = False  # driving back to the depot by itself
    depot: Position = Position()
    pickup: Position
    delivery: Position
    pickup_radius: int = 1
    grid: int = 2
    obstacles: list[Position] = []
    last_event: MissionEvent | None = None
    destination: int = 3  # house number; `delivery` is its doorstep cell
    houses: list[House] = []
    selecting: bool = False  # no house chosen yet: finger counts choose one
    preview: int | None = None  # the counted house, waiting for a thumbs up


class LastAction(BaseModel):
    command: str
    source: Literal["gesture", "button", "dynamic_gesture"]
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
    mission: MissionStatus | None = None


class RobotCommandResult(RobotStatus):
    changed: bool


class RobotCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: Command
