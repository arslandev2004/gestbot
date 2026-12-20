"""The envelope of every WebSocket message sent by the server."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.common import utcnow

SCHEMA_VERSION = 1


class EventType(StrEnum):
    SYSTEM_STATUS = "system.status"
    MODEL_STATUS = "model.status"
    PREDICTION = "recognition.prediction"
    DYNAMIC = "recognition.dynamic"
    ASL = "recognition.asl"
    ROBOT_STATE = "robot.state"
    ROBOT_COMMAND = "robot.command"
    METRICS = "performance.metrics"
    ERROR = "application.error"


# For these only the newest message matters, so a slow client skips old ones.
LATEST_ONLY = frozenset({EventType.PREDICTION, EventType.DYNAMIC, EventType.ASL, EventType.METRICS})


class Event(BaseModel):
    event_id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    type: EventType
    timestamp: datetime = Field(default_factory=utcnow)
    schema_version: int = SCHEMA_VERSION
    sequence: int = Field(0, description="Increases by one per event; gaps mean skipped events")
    payload: dict
