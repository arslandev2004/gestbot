"""Status built only from what is actually known."""

from __future__ import annotations

import sys
from importlib import metadata

from app.dependencies import Services
from app.schemas.system import Readiness, SandboxStatus, SystemStatus


def version() -> str:
    try:
        return metadata.version("gesturecontrol")
    except metadata.PackageNotFoundError:
        return "unknown"


def readiness(services: Services) -> Readiness:
    checks = {"model": services.model.ready}
    return Readiness(ready=all(checks.values()), checks=checks)


def system_status(services: Services) -> SystemStatus:
    return SystemStatus(
        backend_ready=readiness(services).ready,
        model=services.model.status,
        camera=services.session.camera,
        recognition=services.recognition.status,
        robot=services.robot.status().state,
        sandbox=services.session.sandbox or (
            SandboxStatus.NOT_CHECKED if sys.platform == "win32"
            else SandboxStatus.UNSUPPORTED_PLATFORM),
        version=version(),
        session=services.session.status(),
    )
