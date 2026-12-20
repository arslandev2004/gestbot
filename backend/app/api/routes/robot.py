"""Robot state, the emergency stop and its release."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.dependencies import Services, get_services
from app.schemas.common import ErrorResponse
from app.schemas.events import EventType
from app.schemas.robot import DestinationRequest, RobotCommandRequest, RobotCommandResult, RobotStatus

router = APIRouter(prefix="/robot", tags=["robot"])


def result(services: Services, command: str, changed: bool) -> RobotCommandResult:
    if changed:
        services.events.publish(EventType.ROBOT_COMMAND, {"command": command, "source": "user"})
    return RobotCommandResult(**services.robot.status().model_dump(), changed=changed)


@router.get("/state", response_model=RobotStatus)
async def state(services: Services = Depends(get_services)) -> RobotStatus:
    return services.robot.status()


@router.post("/stop", response_model=RobotCommandResult, summary="Emergency stop (repeatable)")
async def stop(services: Services = Depends(get_services)) -> RobotCommandResult:
    return result(services, "stop", services.robot.stop("stop_button"))


@router.post("/resume", response_model=RobotCommandResult, summary="Release the stop",
             responses={409: {"model": ErrorResponse}})
async def resume(services: Services = Depends(get_services)) -> RobotCommandResult:
    return result(services, "resume", services.robot.resume())


@router.post("/reset", response_model=RobotCommandResult, summary="Back to the start position (refused while stopped)",
             responses={409: {"model": ErrorResponse}})
async def reset(services: Services = Depends(get_services)) -> RobotCommandResult:
    changed = services.robot.reset()
    return RobotCommandResult(**services.robot.status().model_dump(), changed=changed)


@router.post("/command", response_model=RobotCommandResult,
             summary="A button on screen. Refused while stopped (see last_action)")
async def command(request: RobotCommandRequest,
                  services: Services = Depends(get_services)) -> RobotCommandResult:
    done = services.robot.perform(request.command, "button")
    if done:
        services.events.publish(EventType.ROBOT_COMMAND,
                                {"command": request.command, "source": "user"})
    return RobotCommandResult(**services.robot.status().model_dump(), changed=done)


@router.post("/destination", response_model=RobotCommandResult, summary="Choose the delivery house (does not move the robot)",
             responses={409: {"model": ErrorResponse}})
async def destination(request: DestinationRequest,
                      services: Services = Depends(get_services)) -> RobotCommandResult:
    changed = services.robot.set_destination(request.house)
    return RobotCommandResult(**services.robot.status().model_dump(), changed=changed)
