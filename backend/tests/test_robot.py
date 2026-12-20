"""Robot state, the safety stop and prediction handling."""

import pytest
from pydantic import ValidationError

from app.core.exceptions import InvalidStateTransition
from app.schemas.prediction import Prediction
from app.schemas.robot import RobotState
from app.services.robot_state_service import RobotStateService
from backend.tests.conftest import FakeRecognizer, FakeResult, make_client
from app.services.model_service import ModelService

HANDS = [object()]  # the stand-in recognizer ignores what a hand contains


def robot_in(state: str) -> RobotStateService:
    robot = RobotStateService()
    if state in ("active", "paused", "disconnected"):
        robot.activate("test")
    if state == "paused":
        robot.pause("test")
    if state == "disconnected":
        robot.connection_lost()
    if state == "stopped":
        robot.stop("test")
    actions = {"moving": "forward", "rotating": "rotate", "happy": "happy",
               "disappointed": "disappointed", "celebrating": "celebrate", "dancing": "dance",
               "attention": "attention", "greeting": "greet"}
    if state in actions:
        robot.perform(actions[state])
    assert robot.status().state == state
    return robot


def test_starts_idle_and_unlatched():
    status = RobotStateService().status()
    assert (status.state, status.latched, status.reason) == (RobotState.IDLE, False, "startup")


@pytest.mark.parametrize("state", list(RobotState))
def test_stop_works_from_every_state_and_repeats_harmlessly(state):
    robot = robot_in(state)
    robot.stop("button")
    revision = robot.status().revision
    assert robot.stop("again") is False
    assert (robot.status().state, robot.status().latched, robot.status().revision) == \
        ("stopped", True, revision)


@pytest.mark.parametrize("state", ["stopped", "disconnected"])
def test_halted_states_are_released_by_resume_only(state):
    robot = robot_in(state)
    for attempt in (lambda: robot.activate("gesture"), lambda: robot.pause("gesture")):
        with pytest.raises(InvalidStateTransition):
            attempt()
    assert robot.connection_lost() is False and robot.status().state == state
    robot.resume()
    assert robot.status().state == "idle"  # released, but not moving


def test_resume_from_pause_and_refused_when_there_is_nothing_to_resume():
    paused = robot_in("paused")
    paused.resume()
    assert paused.status().state == "active"
    for state in ("idle", "active"):
        with pytest.raises(InvalidStateTransition):
            robot_in(state).resume()
    with pytest.raises(InvalidStateTransition):
        robot_in("idle").pause("x")


def test_a_failing_listener_cannot_block_a_stop():
    robot = RobotStateService()

    def broken(_):
        raise RuntimeError("listener")

    robot.subscribe(broken)
    assert robot.stop("button") and robot.status().state == "stopped"


def test_stop_and_resume_endpoints(client):
    first = client.post("/api/v1/robot/stop").json()
    second = client.post("/api/v1/robot/stop").json()
    assert (first["state"], first["changed"], first["latched"]) == ("stopped", True, True)
    assert (second["state"], second["changed"]) == ("stopped", False)
    assert client.get("/api/v1/robot/state").json()["state"] == "stopped"
    assert client.post("/api/v1/robot/resume").json()["state"] == "idle"
    refused = client.post("/api/v1/robot/resume")
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


@pytest.mark.parametrize("label, stops", [("stop", True), ("palm", True),
                                          ("stop_inverted", False), ("like", False)])
def test_one_accepted_frame_of_stop_or_palm_stops(client, services, label, stops):
    services.model._adapter = FakeRecognizer([FakeResult(label=label)])
    (prediction,) = services.recognition.process_hands(HANDS, 640, 480)
    assert prediction.accepted and prediction.label == label
    assert (services.robot.status().state == "stopped") is stops


def test_a_rejected_stop_does_not_stop(client, services):
    services.model._adapter = FakeRecognizer([FakeResult(status="uncertain", score=0.79)])
    (prediction,) = services.recognition.process_hands(HANDS, 640, 480)
    assert (prediction.status, prediction.accepted, prediction.rejection_reason) == \
        ("uncertain", False, "below_threshold")
    assert services.robot.status().state == "idle"


def test_stop_wins_with_two_hands(client, services):
    services.model._adapter = FakeRecognizer(
        [FakeResult(label="like"), FakeResult(label="stop", handedness="Left")])
    results = services.recognition.process_hands(HANDS * 2, 640, 480)
    assert [p.hand_id for p in results] == [0, 1]
    assert services.robot.status().state == "stopped"


def test_empty_failed_and_invalid_frames(client, services):
    process = services.recognition.process_hands
    assert [p.status for p in process([], 640, 480)] == ["no_hand"]
    assert [p.status for p in process(None, 640, 480)] == ["not_detected"]
    services.model._adapter = FakeRecognizer([FakeResult(status="invalid", label=None)])
    (invalid,) = process(HANDS, 640, 480)
    assert (invalid.status, invalid.label, invalid.score) == ("error", None, None)


@pytest.mark.parametrize("before, after", [("active", "stopped"), ("stopped", "stopped"),
                                           ("idle", "idle")])
def test_a_recognition_failure_never_resumes(before, after):
    broken = ModelService(lambda: FakeRecognizer(error=RuntimeError("model broke")))
    with make_client(broken) as client:
        services = client.app.state.services
        if before == "active":
            services.robot.activate("test")
        if before == "stopped":
            services.robot.stop("test")
        (prediction,) = services.recognition.process_hands(HANDS, 640, 480)
        assert prediction.rejection_reason == "recognition_failed"
        assert services.robot.status().state == after


@pytest.mark.parametrize("fields", [
    {"status": "recognized", "label": "like", "score": 0.9},                  # not accepted
    {"status": "uncertain", "label": "like", "score": 0.5},                   # no reason
    {"status": "no_hand", "label": "like", "score": 0.9, "rejection_reason": "no_hand"},
    {"status": "recognized", "label": "like", "score": 1.5, "accepted": True}])
def test_contradictory_predictions_are_impossible(fields):
    with pytest.raises(ValidationError):
        Prediction(**fields)


def test_reset_returns_to_the_start_but_never_releases_a_stop(client):
    client.post("/api/v1/robot/command", json={"command": "start"})
    client.post("/api/v1/robot/command", json={"command": "rotate"})
    moved = client.get("/api/v1/robot/state").json()
    assert moved["heading"] == "down"
    done = client.post("/api/v1/robot/reset")
    assert done.status_code == 200 and done.json()["state"] == "idle"
    after = client.get("/api/v1/robot/state").json()
    assert after["heading"] == "right" and after["position"] == {"x": 0, "y": 0} and after["action"] is None
    client.post("/api/v1/robot/stop")
    refused = client.post("/api/v1/robot/reset")
    assert refused.status_code == 409
    assert client.get("/api/v1/robot/state").json()["state"] == "stopped"  # still stopped
