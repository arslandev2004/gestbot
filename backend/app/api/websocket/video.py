"""/ws/video: the preview, one JPEG per request.

After the same first-message authentication as /ws/events, the client sends
{"type": "next"} and gets one binary frame, the newest there is, or
{"type": "idle"} when there is none. A slow browser therefore gets fewer frames;
nothing ever queues up.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.websocket.events import MAX_MESSAGE, authenticate
from app.core.logging import log
from app.dependencies import Services

router = APIRouter()
MIN_INTERVAL = 1 / 15  # preview frames per second, at most
IDLE_AFTER = 1.0


@router.websocket("/ws/video")
async def video_socket(websocket: WebSocket) -> None:
    services: Services = websocket.app.state.services
    await websocket.accept()
    if services.video_clients >= services.settings.ws_max_clients:
        await websocket.close(code=1013)
        return
    services.video_clients += 1
    try:
        if not await authenticate(websocket, services):
            log("authentication_failed", logging.WARNING, channel="video")
            await websocket.close(code=1008)
            return
        sent, last = 0, 0.0
        while True:
            text = await websocket.receive_text()
            if len(text) > MAX_MESSAGE:
                break
            try:
                message = json.loads(text)
            except ValueError:
                break
            if not isinstance(message, dict) or message.get("type") != "next":
                break
            if isinstance(message.get("skeleton"), bool):
                services.session.skeleton = message["skeleton"]
            await asyncio.sleep(max(0.0, last + MIN_INTERVAL - time.perf_counter()))
            waited = time.perf_counter()
            while True:
                frame = await asyncio.to_thread(services.session.preview, sent)
                if frame or time.perf_counter() - waited > IDLE_AFTER:
                    break
                await asyncio.sleep(0.01)
            last = time.perf_counter()
            if frame is None:
                sent = 0  # a new session starts counting again
                await asyncio.wait_for(websocket.send_json({"type": "idle"}),
                                       services.settings.ws_send_timeout_s)
            else:
                sent = frame[0]
                await asyncio.wait_for(websocket.send_bytes(frame[1]),
                                       services.settings.ws_send_timeout_s)
        await websocket.close(code=1000)
    except (WebSocketDisconnect, TimeoutError, RuntimeError, KeyError):
        pass  # the browser went away or sent something that is not text
    finally:
        services.video_clients -= 1
