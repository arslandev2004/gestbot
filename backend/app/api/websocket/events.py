"""/ws/events: server-to-client events.

The snapshot is sent as soon as a client connects. Robot commands go through
REST, never through this socket, so a stop does not wait behind queued events.
"""

from __future__ import annotations


import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import log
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
