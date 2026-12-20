"""The application's services, built once per app and replaceable in tests."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.api.websocket.manager import EventManager
from app.core.config import Settings
from app.schemas.events import EventType
from app.services.asl_service import AslService
from app.services.camera_session import CameraSessionService
from app.services.command_service import CommandService
from app.services.dataset_service import DatasetService
from app.services.dynamic_commands import DynamicCommandGate
from app.services.dynamic_shadow import DynamicShadowService
from app.services.hybrid_control import HybridController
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
    shadow: DynamicShadowService | None = None
    hybrid: HybridController | None = None
    asl: AslService | None = None


def build_services(settings: Settings, model: ModelService | None = None) -> Services:
    events = EventManager(settings.ws_queue_size, settings.ws_max_clients,
                          settings.ws_send_timeout_s)
    model = model or ModelService()
    robot = RobotStateService()
    robot.subscribe(lambda status: events.publish(EventType.ROBOT_STATE,
                                                  status.model_dump(mode="json")))
    commands = CommandService(robot, events)
    lab = LabService(model)
    shadow = DynamicShadowService(events)
    shadow.gate = DynamicCommandGate(robot, events)  # off until a person enables it for testing
    hybrid = HybridController(robot, events)  # delivery-mission gesture profile; off by default
    commands.control, shadow.hybrid = hybrid, hybrid
    hybrid.on_cancel(commands.reset)
    recognition = RecognitionService(model, commands, events, lab, shadow)
    hybrid.observing = lambda: recognition.observing
    session = CameraSessionService(model, recognition, robot, events)
    asl = session.asl
    return Services(settings, events, model, robot, commands, recognition, session, lab,
                    DatasetService(model), shadow=shadow, hybrid=hybrid, asl=asl)


def get_services(request: Request) -> Services:
    return request.app.state.services
