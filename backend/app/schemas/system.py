"""Health, readiness and status. "Not checked" is a real answer; guesses are not."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from app.schemas.session import SessionStatus


class ModelStatus(StrEnum):
    NOT_LOADED = "not_loaded"
    LOADED = "loaded"
    UNAVAILABLE = "unavailable"
    VERIFICATION_FAILED = "verification_failed"


class CameraStatus(StrEnum):
    NOT_INITIALIZED = "not_initialized"
    INITIALIZED = "initialized"
    UNAVAILABLE = "unavailable"


class RecognitionStatus(StrEnum):
    INACTIVE = "inactive"
    ACTIVE = "active"


class SandboxStatus(StrEnum):
    NOT_CHECKED = "not_checked"
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNSUPPORTED_PLATFORM = "unsupported_platform"


class Health(BaseModel):
    status: str = "alive"


class Readiness(BaseModel):
    ready: bool
    checks: dict[str, bool]


class SystemStatus(BaseModel):
    application: str = "running"
    backend_ready: bool
    model: ModelStatus
    camera: CameraStatus
    recognition: RecognitionStatus
    robot: str
    sandbox: SandboxStatus
    version: str
    session: SessionStatus
