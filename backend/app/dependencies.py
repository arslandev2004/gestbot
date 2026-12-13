"""The application's services, built once per app and replaceable in tests."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.api.websocket.manager import EventManager
from app.core.config import Settings
from app.schemas.events import EventType
from app.services.camera_session import CameraSessionService
from app.services.command_service import CommandService
from app.services.dataset_service import DatasetService
from app.services.lab_service import LabService
from app.services.model_service import ModelService
from app.services.recognition_service import RecognitionService
from app.services.robot_state_service import RobotStateService


@dataclass
class Services:
    settings: Settings
    events: EventManager
    model: ModelService
    robot: RobotStateService
    commands: CommandService
    recognition: RecognitionService
    session: CameraSessionService
    lab: LabService
    dataset: DatasetService
    video_clients: int = 0
    pending_sockets: int = 0  # connected but not yet authenticated


def build_services(settings: Settings, model: ModelService | None = None) -> Services:
    events = EventManager(settings.ws_queue_size, settings.ws_max_clients,
                          settings.ws_send_timeout_s)
    model = model or ModelService()
    robot = RobotStateService()
    robot.subscribe(lambda status: events.publish(EventType.ROBOT_STATE,
                                                  status.model_dump(mode="json")))
    commands = CommandService(robot, events)
    lab = LabService(model)
    recognition = RecognitionService(model, commands, events, lab)
    session = CameraSessionService(model, recognition, robot, events)
    return Services(settings, events, model, robot, commands, recognition, session, lab,
                    DatasetService(model))


def get_services(request: Request) -> Services:
    return request.app.state.services
