"""/ws/events: server-to-client events.

A browser cannot add headers to a WebSocket, and a token in the URL ends up in
history and logs. So the client connects, then sends
{"type": "auth", "token": "..."} as its first message. Nothing is sent before
that. Robot commands go through REST, never through this socket, so a stop does
not wait behind queued events.
"""

from __future__ import annotations

import asyncio
import json
import logging

import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import log
from app.core.security import token_matches
from app.dependencies import Services
from app.schemas.events import EventType
from app.services.system_service import system_status

router = APIRouter()
MAX_MESSAGE = 1024  # characters a client may send at once


def snapshot(services: Services) -> list[tuple[EventType, dict]]:
    """What a newly connected client needs, since no history is stored."""
    return [
        (EventType.SYSTEM_STATUS, system_status(services).model_dump(mode="json")),
        (EventType.MODEL_STATUS, services.model.info().model_dump(mode="json")),
        (EventType.ROBOT_STATE, services.robot.status().model_dump(mode="json")),
    ]


async def authenticate(websocket: WebSocket, services: Services) -> bool:
    try:
        text = await asyncio.wait_for(websocket.receive_text(),
                                      services.settings.ws_auth_timeout_s)
        message = json.loads(text) if len(text) <= MAX_MESSAGE else None
    except (TimeoutError, ValueError, KeyError):  # silent, not JSON, or binary
        return False
    return (isinstance(message, dict) and message.get("type") == "auth"
            and token_matches(services.settings, message.get("token")))


async def read_until_closed(websocket: WebSocket) -> None:
    """Client messages carry nothing yet; reading them is how a disconnect is seen."""
    while True:
        if len(await websocket.receive_text()) > MAX_MESSAGE:
            return


@router.websocket("/ws/events")
async def events_socket(websocket: WebSocket) -> None:
    services: Services = websocket.app.state.services
    manager = services.events
    await websocket.accept()  # Host and Origin were already checked by the middleware
    if services.pending_sockets >= manager.max_clients or manager.full:
        await websocket.close(code=1013)
        return
    services.pending_sockets += 1
    try:
        accepted = await authenticate(websocket, services)
    except WebSocketDisconnect:
        return
    finally:
        services.pending_sockets -= 1
    if not accepted:
        log("authentication_failed", logging.WARNING, channel="websocket")
        await websocket.close(code=1008)
        return
    if manager.full:
        await websocket.close(code=1013)
        return

    client = manager.add(websocket)
    log("websocket_connected", clients=len(manager.clients))
    for event_type, payload in snapshot(services):
        client.offer(manager.make(event_type, payload))
    try:
        # Whichever ends first (client gone, or we closed it) ends the other.
        async with anyio.create_task_group() as group:
            async def until_done(work, argument) -> None:
                try:
                    await work(argument)
                except Exception:  # usually WebSocketDisconnect
                    pass
                group.cancel_scope.cancel()

            group.start_soon(until_done, manager.send_pending, client)
            group.start_soon(until_done, read_until_closed, websocket)
    finally:
        # No await before this point: even a cancelled handler must halt the robot.
        manager.remove(client)
        log("websocket_disconnected", clients=len(manager.clients))
        if not manager.clients:
            services.robot.connection_lost()
    with anyio.move_on_after(1):
        try:
            await websocket.close(code=client.close_code or 1000)
        except Exception:  # already closed by the other side
            pass
