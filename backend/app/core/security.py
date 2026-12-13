"""Who may talk to the server.

Listening on 127.0.0.1 keeps other computers out, but any web page open in this
computer's browser can still send requests to it. So three more checks:

1. the Host header must name this server (stops DNS rebinding),
2. an Origin header, when present, must be ours (stops other web pages),
3. every protected request must carry the secret token.
"""

from __future__ import annotations

import ipaddress
import logging
import secrets
import time

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.exceptions import AuthenticationFailed, error_response
from app.core.logging import log

bearer = HTTPBearer(auto_error=False, description="The access token printed at startup")
SECURITY_HEADERS = ((b"x-content-type-options", b"nosniff"), (b"cache-control", b"no-store"),
                    (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer"))


def token_matches(settings: Settings, candidate: object) -> bool:
    if not isinstance(candidate, str):
        return False
    return secrets.compare_digest(candidate.encode(),
                                  settings.api_token.get_secret_value().encode())


def require_token(request: Request,
                  credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    settings: Settings = request.app.state.services.settings
    if credentials is None or not token_matches(settings, credentials.credentials):
        log("authentication_failed", logging.WARNING, channel="http", path=request.url.path)
        raise AuthenticationFailed()


def _is_loopback(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False


def rejection(scope, settings: Settings) -> tuple[str, str] | None:
    """(error code, message) for a request that must not reach the application."""
    client = scope.get("client")
    if not client or not _is_loopback(client[0]):
        return "NOT_LOCAL", "Only this computer may connect."
    headers = scope.get("headers", [])
    hosts = [v.decode("latin-1").lower() for k, v in headers if k == b"host"]
    if len(hosts) != 1 or hosts[0] not in settings.allowed_hosts:
        return "INVALID_HOST", "The Host header is not allowed."
    origins = [v.decode("latin-1") for k, v in headers if k == b"origin"]
    if any(origin not in settings.allowed_origins for origin in origins):
        return "FORBIDDEN_ORIGIN", "This origin is not allowed."
    if scope["type"] == "websocket" and not origins:  # browsers always send one
        return "FORBIDDEN_ORIGIN", "This origin is not allowed."
    return None


class LocalOnlyMiddleware:
    """Applies the checks above to HTTP and WebSocket alike, before any routing."""

    def __init__(self, app, settings: Settings):
        self.app, self.settings = app, settings

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        refused = rejection(scope, self.settings)
        if refused:
            log("request_refused", logging.WARNING, channel=scope["type"], reason=refused[0])
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            return await error_response(403, *refused)(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *SECURITY_HEADERS]
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestLogMiddleware:
    """Method, path, status and duration. Never the query string or headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        start, status = time.perf_counter(), 500

        async def record(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, record)
        finally:
            log("request", method=scope["method"], path=scope["path"][:200], status=status,
                ms=round((time.perf_counter() - start) * 1000, 1))
