"""Startup and shutdown. The camera and sandbox start only on request, never here."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.logging import log


async def run_robot_clock(services) -> None:
    """Ends finished actions and applies the idle timeout, camera or not."""
    while True:
        services.robot.tick()
        await asyncio.sleep(0.1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    services = app.state.services
    services.events.bind(asyncio.get_running_loop())
    log("startup", host=services.settings.host, port=services.settings.port)
    await asyncio.to_thread(services.model.load)  # file work off the event loop
    ticker = asyncio.create_task(run_robot_clock(services))
    try:
        yield
    finally:
        ticker.cancel()
        await asyncio.to_thread(services.session.stop)  # releases camera and worker
        await asyncio.to_thread(services.dataset.stop)
        services.events.close_all()
        log("shutdown")
