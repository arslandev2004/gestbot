"""Shapes shared by several endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ErrorBody(BaseModel):
    code: str = Field(description="Stable identifier, safe to switch on")
    message: str
    timestamp: datetime = Field(default_factory=utcnow)
    details: dict | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
