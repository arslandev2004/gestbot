"""All settings in one place, read from GESTRO_* environment variables."""

from __future__ import annotations

import os
import re
import secrets
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

MIN_TOKEN_LENGTH = 32
_LOCAL_ORIGIN = re.compile(r"^http://(127\.0\.0\.1|localhost):\d{1,5}$")


class Settings(BaseModel):
    # Errors must not echo values, because one of them is a secret.
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    host: str = "127.0.0.1"
    port: int = Field(8000, ge=1, le=65535)
    api_token: SecretStr
    token_generated: bool = False
    extra_origins: tuple[str, ...] = ()
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    ws_queue_size: int = Field(32, ge=4, le=1000)
    ws_max_clients: int = Field(8, ge=1, le=32)
    ws_auth_timeout_s: float = Field(5.0, gt=0, le=60)
    ws_send_timeout_s: float = Field(5.0, gt=0, le=60)

    @field_validator("host")
    @classmethod
    def only_loopback(cls, value: str) -> str:
        if value != "127.0.0.1":
            raise ValueError("Gestro only listens on 127.0.0.1")
        return value

    @field_validator("api_token")
    @classmethod
    def long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_TOKEN_LENGTH:
            raise ValueError(f"The API token needs at least {MIN_TOKEN_LENGTH} characters")
        return value

    @field_validator("extra_origins")
    @classmethod
    def local_origins_only(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not all(_LOCAL_ORIGIN.match(origin) for origin in value):
            raise ValueError("Origins must look like http://127.0.0.1:PORT or http://localhost:PORT")
        return value

    @property
    def allowed_hosts(self) -> frozenset[str]:
        return frozenset({f"127.0.0.1:{self.port}", f"localhost:{self.port}"})

    @property
    def allowed_origins(self) -> frozenset[str]:
        own = {f"http://{host}" for host in self.allowed_hosts}
        return frozenset(own | set(self.extra_origins))

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env
        values: dict = {}
        for field in ("host", "port", "log_level", "ws_queue_size", "ws_max_clients"):
            if f"GESTRO_{field.upper()}" in env:
                values[field] = env[f"GESTRO_{field.upper()}"]
        if env.get("GESTRO_ALLOWED_ORIGINS"):
            values["extra_origins"] = tuple(
                o.strip() for o in env["GESTRO_ALLOWED_ORIGINS"].split(",") if o.strip())
        token = env.get("GESTRO_API_TOKEN")
        values["token_generated"] = not token
        values["api_token"] = token or secrets.token_urlsafe(32)  # new on every run
        return cls(**values)
