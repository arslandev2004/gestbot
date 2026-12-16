"""Gesture -> command engine and the robot's states, with a hand-driven clock."""

import json

import pytest

from app.api.websocket.manager import EventManager
from app.core.behaviour import CONFIG, load_behaviour
from app.schemas.prediction import Prediction
from app.services.command_service import CommandService
from app.services.robot_state_service import RobotStateService

FRAME = 1 / 30
MAPPING = {
    "stop": "stop",
    "one": "forward",
    "peace_inverted": "backward",
    "two_up": "rotate",
    "two_up_inverted": "rotate_left",
    "stop_inverted": "home",
    "fist": "pause",
    "ok": "resume_pause",
    "four": "faster",
    "three": "slower",
    "call": "attention",
    "mute": "mute",
    "three2": "confirm",
    "palm": "greet",
    "like": "happy",
    "dislike": "disappointed",
    "peace": "celebrate",
    "rock": "dance",
}
UNMAPPED = ("no_gesture",)


def seen(label: str, score: float = 0.95) -> Prediction:
    if score < 0.8:
        return Prediction(status="uncertain", label=label, score=score,
                          rejection_reason="below_threshold")
    status = "no_gesture" if label == "no_gesture" else "recognized"
    return Prediction(status=status, label=label, score=score, accepted=True)


NO_HAND = Prediction(status="no_hand", rejection_reason="no_hand")


class Rig:
    def __init__(self):
        self.now = 100.0
        self.robot = RobotStateService(clock=lambda: self.now)
        self.engine = CommandService(self.robot, EventManager(), clock=lambda: self.now)

    def show(self, *predictions, seconds: float = 0.5):
        """The same frame for a while. Returns the decisions."""
        decisions = []
        for _ in range(max(1, round(seconds / FRAME))):
            self.now += FRAME
            decisions.append(self.engine.process(list(predictions)))
            self.robot.tick()
        return decisions

    def wait(self, seconds: float):
        self.show(NO_HAND, seconds=seconds)

    @property
    def state(self):
        return str(self.robot.status().state)

    def executed(self, decisions):
        return [d.command for d in decisions if d.kind == "executed"]


def test_every_gesture_has_the_requested_mapping():
    mapping = load_behaviour().mapping
    assert {k: v for k, v in mapping.items() if v} == MAPPING
    assert {k for k, v in mapping.items() if v is None} == set(UNMAPPED)
    assert len(mapping) == 19


@pytest.mark.parametrize("label, state", [
    ("one", "moving"), ("peace_inverted", "moving"), ("two_up", "rotating"),
    ("two_up_inverted", "rotating"), ("palm", "greeting"), ("like", "happy"),
    ("dislike", "disappointed"), ("peace", "celebrating"), ("rock", "dancing"),
    ("call", "attention"), ("three2", "active"),
])
def test_actions_run_once_and_end_by_themselves(label, state):
    rig = Rig()
    assert rig.executed(rig.show(seen(label), seconds=1.0)) == [MAPPING[label]]
    assert rig.state == state and rig.robot.status().action == MAPPING[label]
    rig.wait(3.0)
    assert rig.state == "active" and rig.robot.status().action is None


def test_eighteen_gestures_do_eighteen_different_things():
    actions = [v for v in load_behaviour().mapping.values() if v]
    assert len(actions) == len(set(actions)) == 18


def test_return_to_the_centre():
    rig = Rig()
    rig.show(seen("one"))
    rig.wait(2)
    rig.show(seen("stop_inverted"))
    assert rig.state == "moving" and rig.robot.status().position.x == 0
    rig.wait(3)
    decisions = rig.show(seen("stop_inverted"))
    assert "refused" in [d.kind for d in decisions]


def test_speed_mute_and_their_limits():
    rig = Rig()
    for expected in (3, 3):
        rig.show(seen("four"))
        assert rig.robot.status().speed == expected
        rig.wait(2)
    assert not rig.robot.status().last_action.accepted
    for expected in (2, 1, 1):
        rig.show(seen("three"))
        assert rig.robot.status().speed == expected
        rig.wait(2)
    for muted in (True, False):
        rig.show(seen("mute"))
        assert rig.robot.status().muted is muted
        rig.wait(2)


def test_movement_is_one_bounded_step():
    rig = Rig()
    for _ in range(2):
        rig.show(seen("one"), seconds=4)  # held a long time: still one step
        rig.wait(2)
    assert rig.robot.status().position.x == 2
    decisions = rig.show(seen("one"))
    assert [d.kind for d in decisions if d.kind == "refused"] == ["refused"]
    assert rig.robot.status().position.x == 2
    rig.wait(2)
    rig.show(seen("two_up"))
    rig.wait(2)
    rig.show(seen("one"))
    status = rig.robot.status()
    assert (status.heading, status.position.x, status.position.y) == ("down", 2, 1)


def test_backward_and_rotate_left():
    rig = Rig()
    assert rig.executed(rig.show(seen("peace_inverted"))) == ["backward"]
    status = rig.robot.status()
    assert (status.state, status.heading, status.position.x) == ("moving", "right", -1)
    rig.wait(3)
    assert rig.executed(rig.show(seen("two_up_inverted"))) == ["rotate_left"]
    assert (rig.robot.status().state, rig.robot.status().heading) == ("rotating", "up")


def test_stability_flicker_cooldown_and_release():
    rig = Rig()
    assert not rig.executed(rig.show(seen("like"), seconds=0.2))  # too short
    labels = ["one", "peace", "like"] * 10  # changing every frame
    assert not any(rig.executed(rig.show(seen(label), seconds=FRAME)) for label in labels)
    assert rig.executed(rig.show(seen("like"))) == ["happy"]
    rig.show(NO_HAND, seconds=FRAME)  # one lost frame does not allow a repeat
    assert not rig.executed(rig.show(seen("like")))
    rig.wait(2)  # taken away properly, then shown again
    assert rig.executed(rig.show(seen("like"))) == ["happy"]
    rig.wait(0.2)
    assert not rig.executed(rig.show(seen("like"), seconds=0.45))  # still cooling down
    assert rig.executed(rig.show(seen("like"), seconds=1.0)) == ["happy"]


@pytest.mark.parametrize("prediction, kind", [
    (seen("like", 0.79), "uncertain"), (seen("no_gesture"), "neutral"), (NO_HAND, "neutral"),
])
def test_nothing_happens_without_a_mapped_accepted_gesture(prediction, kind):
    rig = Rig()
    decisions = rig.show(prediction, seconds=2)
    assert {d.kind for d in decisions} == {kind}
    assert rig.state == "idle" and rig.robot.status().revision == 0


def test_two_hands():
    rig = Rig()
    assert {d.kind for d in rig.show(seen("like"), seen("peace"))} == {"conflict"}
    assert rig.state == "idle"
    assert rig.executed(rig.show(seen("like"), seen("like"))) == ["happy"]
    assert rig.executed(rig.show(seen("rock"), seen("no_gesture"))) == ["dance"]
    rig.show(seen("one"), seen("stop"), seconds=FRAME)  # either hand stops
    assert rig.state == "stopped"


@pytest.mark.parametrize("label", ["stop"])
def test_instant_stops_take_one_frame_and_the_next_gesture_releases(label):
    rig = Rig()
    rig.show(seen("one"))
    assert rig.show(seen(label), seconds=FRAME)[0].kind == "stop"
    assert rig.state == "stopped"
    rig.wait(30)  # the idle timeout never releases a stop
    assert rig.state == "stopped"
    rig.show(seen("rock"), seconds=2)
    assert rig.state == "dancing"


def test_a_stop_button_is_not_released_by_a_gesture():
    rig = Rig()
    rig.show(seen("stop"), seconds=FRAME)
    rig.robot.stop("stop_button")  # pressed after the gesture stop
    rig.show(seen("rock"), seconds=2)
    assert rig.state == "stopped"
    rig.robot.resume()
    assert rig.state == "idle"


@pytest.mark.parametrize("label", ["fist", "palm", "stop_inverted"])
def test_only_the_stop_gesture_stops(label):
    rig = Rig()
    rig.show(seen(label), seconds=2)
    assert rig.state != "stopped"


def test_fist_pauses_and_ok_continues():
    rig = Rig()
    rig.show(seen("rock"))
    assert rig.executed(rig.show(seen("fist"))) == ["pause"]
    rig.wait(30)
    assert rig.state == "paused"
    assert not rig.executed(rig.show(seen("like")))
    rig.wait(2)
    assert rig.executed(rig.show(seen("ok"))) == ["resume_pause"]
    assert rig.state == "dancing"
    rig.wait(3)
    assert rig.state == "active"


def test_goes_idle_without_a_valid_gesture():
    rig = Rig()
    rig.robot.perform("start")
    rig.wait(4.5)
    assert rig.state == "active"
    rig.wait(1)
    assert rig.state == "idle"
    assert rig.robot.status().reason == "no_gesture_timeout"


@pytest.mark.parametrize("label", ["one", "rock"])
def test_a_lost_connection_halts_any_action(label):
    rig = Rig()
    rig.show(seen(label))
    assert rig.robot.connection_lost() and rig.state == "disconnected"


def test_a_config_cannot_weaken_the_stop(tmp_path):
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    data["instant_stop"] = []
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_behaviour(path)


def test_command_endpoint(client):
    url = "/api/v1/robot/command"
    assert client.post(url, json={"command": "fly"}).status_code == 422
    body = client.post(url, json={"command": "forward"}).json()
    assert body["changed"] and body["state"] == "moving" and body["position"] == {"x": 1, "y": 0}
    client.post("/api/v1/robot/stop")
    body = client.post(url, json={"command": "dance"}).json()
    assert not body["changed"] and body["state"] == "stopped"
    assert "Resume" in body["last_action"]["message"]
