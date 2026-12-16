"""The camera session: off, starting, running, stopping or error."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class SessionState(StrEnum):
    OFF = "off"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"  # it failed; nothing is left running


class SessionError(BaseModel):
    code: str
    message: str


class SessionStatus(BaseModel):
    state: SessionState = SessionState.OFF
    stage: str | None = None  # while starting: "sandbox" then "camera"
    error: SessionError | None = None
    width: int | None = None
    height: int | None = None
