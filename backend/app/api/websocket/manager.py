"""Fan events out to clients without ever waiting for them.

`publish` only puts a message into each client's small queue and returns. Each
client has its own sender task, so a slow one delays nobody. If a queue is full,
old droppable messages go first; if only important ones are left, that client is
disconnected and gets a fresh snapshot when it reconnects. No history is kept.
"""

from __future__ import annotations

import asyncio
import itertools
import logging
from collections import deque

from app.core.logging import log
from app.schemas.events import LATEST_ONLY, Event, EventType


class Client:
    def __init__(self, websocket, queue_size: int):
        self.websocket = websocket
        self.queue_size = queue_size
        self.pending: deque[Event] = deque()
        self.wake = asyncio.Event()
        self.close_code: int | None = None

    def offer(self, event: Event) -> None:
        if self.close_code is not None:
            return
        if event.type in LATEST_ONLY:
            for old in self.pending:
                if old.type == event.type:
                    self.pending.remove(old)
                    break
        if len(self.pending) >= self.queue_size:
            droppable = next((e for e in self.pending if e.type in LATEST_ONLY), None)
            if droppable is None:
                self.close(1013)  # "try again later": it cannot keep up
                return
            self.pending.remove(droppable)
        self.pending.append(event)
        self.wake.set()

    def close(self, code: int) -> None:
        self.close_code = code
        self.pending.clear()
        self.wake.set()


class EventManager:
    def __init__(self, queue_size: int = 32, max_clients: int = 8, send_timeout: float = 5.0):
        self.queue_size, self.max_clients, self.send_timeout = queue_size, max_clients, send_timeout
        self.clients: set[Client] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._sequence = itertools.count(1)

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    @property
    def full(self) -> bool:
        return len(self.clients) >= self.max_clients

    def make(self, event_type: EventType, payload: dict) -> Event:
        return Event(type=event_type, payload=payload, sequence=next(self._sequence))

    def publish(self, event_type: EventType, payload: dict) -> None:
        """Safe from any thread. Never blocks."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        event = self.make(event_type, payload)
        try:
            inside = asyncio.get_running_loop() is loop
        except RuntimeError:
            inside = False
        if inside:
            self._dispatch(event)
        else:
            loop.call_soon_threadsafe(self._dispatch, event)

    def _dispatch(self, event: Event) -> None:
        for client in self.clients:
            client.offer(event)

    def add(self, websocket) -> Client:
        client = Client(websocket, self.queue_size)
        self.clients.add(client)
        return client

    def remove(self, client: Client) -> None:
        self.clients.discard(client)

    async def send_pending(self, client: Client) -> None:
        """Runs until the client is closed or a send fails or stalls."""
        while True:
            await client.wake.wait()
            client.wake.clear()
            while client.pending:
                event = client.pending.popleft()
                try:
                    await asyncio.wait_for(
                        client.websocket.send_json(event.model_dump(mode="json")),
                        self.send_timeout)
                except Exception as error:  # gone or stuck: give up on this client only
                    log("websocket_send_failed", logging.WARNING, error=type(error).__name__)
                    client.close_code = client.close_code or 1011
                    return
            if client.close_code is not None:
                return

    def close_all(self, code: int = 1001) -> None:
        for client in list(self.clients):
            client.close(code)
