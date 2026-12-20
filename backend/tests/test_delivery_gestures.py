"""Package Delivery gestures: every mapping, pickup, delivery, rotation, return to depot, collisions and STOP.

Recognition is replayed from labelled predictions (no webcam): this proves the routing and the mission rules with the
real configuration (configs/delivery_gestures.json and gesture_commands.json), not live accuracy."""

import json

import numpy as np
import pytest

from app.api.websocket.manager import EventManager
from app.core.config import Settings
from app.dependencies import build_services
from app.schemas.robot import Position
from app.services import delivery_world as world
from app.services.command_service import CommandService
from app.services.hybrid_control import DELIVERY_CONFIG, HybridController, load_delivery
from app.services.model_service import ModelService
from app.services.robot_state_service import RobotStateService
from backend.tests.conftest import FakeRecognizer, FakeResult, make_client
from backend.tests.test_commands import FRAME, NO_HAND, seen
from backend.tests.test_delivery_mission import TO_DELIVERY, TO_PICKUP
from gesturecontrol.vision.hand_landmarker import DetectedHand

MODEL_LABELS = ["call", "dislike", "fist", "four", "like", "mute", "no_gesture", "ok", "one", "palm", "peace",
                "peace_inverted", "rock", "stop", "stop_inverted", "three", "three2", "two_up", "two_up_inverted"]
AGREED = {"like": "forward", "dislike": "backward", "one": "rotate_left", "peace": "rotate", "two_up": "rotate",
          "three": "rotate_180", "three2": "rotate_180", "fist": "pickup", "ok": "deliver", "call": "return_depot",
          "palm": "stop", "stop": "stop"}


class Rig:
    """The real engine, real timings and the real delivery profile, driven by a hand-held clock."""

    def __init__(self):
        self.now = 100.0
        clock = lambda: self.now  # noqa: E731
        self.robot = RobotStateService(clock=clock)
        self.engine = CommandService(self.robot, EventManager(), clock=clock)
        self.hybrid = HybridController(self.robot, EventManager(), clock=clock)
        self.engine.control = self.hybrid
        self.hybrid.on_cancel(self.engine.reset)

    def show(self, *predictions, seconds=1.0):
        out = []
        for _ in range(max(1, round(seconds / FRAME))):
            self.now += FRAME
            out.append(self.engine.process(list(predictions)))
            self.robot.tick()
        return out

    def free(self, seconds=1.2):
        """Hand away: the robot finishes what it is doing and the last gesture is released."""
        return self.show(NO_HAND, seconds=seconds)

    def do(self, label, seconds=1.0):
        """Show a gesture, then take the hand away. The commands that ran, in order."""
        decisions = self.show(seen(label), seconds=seconds)
        ran = [d.command for d in decisions if d.kind == "executed"]
        self.free()
        return ran

    def finish(self, limit=400):
        for _ in range(limit):
            if self.robot.status().action is None and not self.mission.returning:
                return
            self.free(0.1)
        raise AssertionError("the robot never finished")

    def place(self, x, y, heading="right", package=None):
        self.robot._set(self.robot.status().state, "test", position=Position(x=x, y=y), heading=heading)
        if package:
            self.robot._pkg = package
            self.robot._set(self.robot.status().state, "test")

    @property
    def pos(self):
        p = self.robot.status().position
        return (p.x, p.y)

    @property
    def heading(self):
        return self.robot.status().heading

    @property
    def mission(self):
        return self.robot.status().mission

    @property
    def message(self):
        return self.robot.status().last_action.message


# ---------------------------------------------------------------------------------------------- the configuration
def test_the_delivery_configuration_is_the_agreed_mapping():
    config = json.loads(DELIVERY_CONFIG.read_text(encoding="utf-8"))
    assert config["mapping"] == AGREED and config["default_mode"] == "mission"
    assert set(config["mapping"]) <= set(MODEL_LABELS)  # only real model labels; nothing renamed
    assert not any(label.startswith("point_") for label in config["mapping"])  # no geometric pointing
    assert set(config["repeat_while_held"]) == {"forward", "backward"}  # turns and actions never repeat while held
    load_delivery()  # the safety checks pass


def test_a_configuration_that_could_weaken_stop_is_refused(tmp_path):
    bad = json.loads(DELIVERY_CONFIG.read_text(encoding="utf-8"))
    bad["mapping"]["palm"] = "forward"
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError, match="stop"):
        load_delivery(tmp_path / "bad.json")
    bad = json.loads(DELIVERY_CONFIG.read_text(encoding="utf-8"))
    bad["mapping"]["point_left"] = "rotate_left"
    (tmp_path / "bad2.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError, match="pointing"):
        load_delivery(tmp_path / "bad2.json")


def test_delivery_gestures_are_on_by_default_and_only_delivery_uses_them():
    rig = Rig()
    assert rig.hybrid.mode == "mission"
    assert {k: v for k, v in rig.engine.active_mapping().items() if v} == AGREED
    rig.hybrid.configure(mode="standard")  # leaving Package Delivery: the standard gestures are back, untouched
    standard = rig.engine.active_mapping()
    assert standard["point_left"] == "rotate_left" and standard["like"] == "forward" and standard["one"] is None
    assert standard["fist"] is None and standard["ok"] is None and standard["call"] is None
    rig.hybrid.configure(mode="mission")
    assert rig.engine.active_mapping()["one"] == "rotate_left"


# ---------------------------------------------------------------------------------------------- every mapping
@pytest.mark.parametrize("label, command, check", [
    ("like", "forward", lambda r: r.pos == (1, 0)),
    ("dislike", "backward", lambda r: r.pos == (-1, 0) and r.heading == "right"),
    ("one", "rotate_left", lambda r: r.heading == "up"),
    ("peace", "rotate", lambda r: r.heading == "down"),
    ("two_up", "rotate", lambda r: r.heading == "down"),
    ("three", "rotate_180", lambda r: r.heading == "left"),
    ("three2", "rotate_180", lambda r: r.heading == "left"),
])
def test_each_movement_gesture_does_its_one_action(label, command, check):
    rig = Rig()
    assert rig.do(label, seconds=0.9) == [command]
    assert check(rig)


@pytest.mark.parametrize("label", ["palm", "stop"])
def test_open_hand_is_an_emergency_stop_on_the_first_frame(label):
    rig = Rig()
    first = rig.show(seen(label), seconds=FRAME)[0]
    assert first.kind == "stop" and str(rig.robot.status().state) == "stopped"


@pytest.mark.parametrize("label", ["four", "rock", "mute", "peace_inverted", "two_up_inverted", "stop_inverted", "no_gesture"])
def test_unused_gestures_do_nothing_in_delivery(label):
    rig = Rig()
    assert rig.show(seen(label), seconds=1.5) and rig.robot.status().last_action is None
    assert rig.pos == (0, 0) and rig.heading == "right"


def test_rotating_180_twice_returns_to_the_start_and_always_takes_the_same_time():
    rig = Rig()
    assert rig.do("three") == ["rotate_180"]
    rig.finish()
    assert rig.do("three2") == ["rotate_180"]
    assert rig.heading == "right"
    assert rig.robot.behaviour.rotate_ms[1] * 2 == 1300  # a half turn takes twice a quarter turn


# ---------------------------------------------------------------------------------------------- stabilisation
def test_holding_a_turn_gesture_turns_once_and_a_new_gesture_is_needed_for_the_next():
    rig = Rig()
    ran = [d.command for d in rig.show(seen("one"), seconds=4.0) if d.kind == "executed"]
    assert ran == ["rotate_left"] and rig.heading == "up"  # four seconds of holding: still one quarter turn
    rig.free(0.8)
    assert rig.do("one") == ["rotate_left"] and rig.heading == "left"  # released, then shown again


def test_a_brief_or_flickering_gesture_is_not_acted_on():
    rig = Rig()
    assert [d.kind for d in rig.show(seen("one"), seconds=0.2)][-1] == "holding"
    rig.free(0.1)
    assert rig.robot.status().last_action is None and rig.heading == "right"


def test_thumbs_up_still_repeats_while_held_as_before():
    rig = Rig()
    ran = [d.command for d in rig.show(seen("like"), seconds=3.2) if d.kind == "executed"]
    assert len(ran) >= 2 and set(ran) == {"forward"}


def test_a_gesture_waits_for_the_robot_instead_of_cutting_its_move_short():
    rig = Rig()
    assert [d.command for d in rig.show(seen("like"), seconds=0.5) if d.kind == "executed"] == ["forward"]
    cut = rig.show(seen("two_up"), seconds=0.35)  # the step is still under way
    assert [d.kind for d in cut][-1] == "holding" and "waiting for the robot" in cut[-1].message
    assert rig.heading == "right"
    later = rig.show(seen("two_up"), seconds=1.0)
    assert [d.command for d in later if d.kind == "executed"] == ["rotate"] and rig.heading == "down"


def test_return_to_depot_needs_a_longer_steady_hold_than_a_turn():
    rig = Rig()
    rig.place(2, -2, "left")
    assert rig.show(seen("call"), seconds=0.6)[-1].kind == "holding"  # a turn would already have run
    assert rig.mission.returning is False
    assert [d.command for d in rig.show(seen("call"), seconds=0.6) if d.kind == "executed"] == ["return_depot"]


# ---------------------------------------------------------------------------------------------- collisions
def test_an_obstacle_stops_a_forward_step_and_explains_why():
    rig = Rig()
    rig.place(0, 1, "right")  # (1, 1) is a crate
    decisions = rig.show(seen("like"), seconds=0.9)
    assert [d.kind for d in decisions].count("refused") == 1  # holding the gesture does not retry
    assert rig.pos == (0, 1) and "obstacle" in rig.message and rig.mission.blocked == 1


def test_the_edge_of_the_area_blocks_a_step():
    rig = Rig()
    rig.place(2, 0, "right")
    rig.show(seen("like"), seconds=0.9)
    assert rig.pos == (2, 0) and "edge" in rig.message


# ---------------------------------------------------------------------------------------------- pickup and delivery
def test_pickup_works_only_at_the_pickup_location():
    rig = Rig()
    assert rig.do("fist") == [] and rig.mission.package == "at_pickup"
    assert "Too far" in rig.message and rig.mission.last_event.ok is False
    rig.place(-2, 2, "left")
    assert rig.do("fist") == ["pickup"] and rig.mission.package == "on_robot"


def test_a_fist_does_not_pick_up_twice_or_retry_while_held():
    rig = Rig()
    rig.place(-2, 2, "left")
    ran = [d.command for d in rig.show(seen("fist"), seconds=3.0) if d.kind == "executed"]
    assert ran == ["pickup"]
    rig.free(1.5)
    rig.show(seen("fist"), seconds=1.0)
    assert "already on the tray" in rig.message


def test_delivery_works_only_at_the_selected_destination_while_carrying():
    rig = Rig()
    rig.place(2, -2, "right")  # house 3 is the default destination, but nothing is on the tray
    assert rig.do("ok") == [] and "no package" in rig.message
    rig.place(2, -2, "right", package="on_robot")
    rig.robot.set_destination(1)  # the person chose house 1: house 3's doorstep is the wrong place
    assert rig.do("ok") == [] and "Not at the delivery spot" in rig.message and rig.mission.package == "on_robot"
    rig.robot.set_destination(3)
    assert rig.do("ok") == ["deliver"]
    assert (rig.mission.state, rig.mission.package) == ("delivery_completed", "delivered")


def test_stop_during_the_pickup_animation_wins_and_nothing_replays_after_resume():
    rig = Rig()
    rig.place(-2, 2, "left")
    rig.show(seen("fist"), seconds=0.6)
    assert rig.mission.package == "on_robot"
    first = rig.show(seen("palm"), seconds=FRAME)[0]
    assert first.kind == "stop" and str(rig.robot.status().state) == "stopped"
    rig.robot.resume()
    rig.free(2.0)
    assert rig.pos == (-2, 2) and rig.mission.package == "on_robot"


# ---------------------------------------------------------------------------------------------- return to depot
def test_return_to_depot_is_refused_while_carrying_the_package():
    rig = Rig()
    rig.place(2, -2, "left", package="on_robot")
    assert rig.do("call", seconds=1.4) == [] and rig.pos == (2, -2)
    assert "package is on the tray" in rig.message and rig.mission.can_return is False


def test_return_to_depot_is_refused_when_already_there():
    rig = Rig()
    rig.place(-2, 2, "left")
    assert rig.do("call", seconds=1.4) == [] and "Already at the depot" in rig.message


def test_return_to_depot_drives_around_the_obstacles_after_a_delivery():
    rig = Rig()
    rig.place(2, -2, "right", package="on_robot")
    assert rig.do("ok") == ["deliver"]
    rig.finish()
    assert rig.mission.can_return is True
    assert [d.command for d in rig.show(seen("call"), seconds=1.2) if d.kind == "executed"] == ["return_depot"]
    assert rig.mission.returning is True
    visited = []
    for _ in range(600):
        rig.free(0.1)
        visited.append(rig.pos)
        if not rig.mission.returning:
            break
    assert rig.pos == world.DEPOT and rig.mission.returning is False
    assert not set(visited) & world.OBSTACLES and all(world.inside(*cell) for cell in visited)
    assert rig.mission.last_event.message == "Back at the depot." and rig.mission.package == "delivered"


def test_return_to_depot_before_pickup_goes_to_the_package():
    rig = Rig()
    assert rig.do("call", seconds=1.4) == ["return_depot"]
    rig.finish()
    assert rig.pos == world.DEPOT and rig.mission.package == "at_pickup" and rig.mission.can_pickup


def test_stop_ends_the_drive_back_at_once_and_it_does_not_resume_by_itself():
    rig = Rig()
    rig.place(2, -2, "right")
    rig.show(seen("call"), seconds=1.2)
    assert rig.mission.returning
    rig.free(0.8)
    first = rig.show(seen("stop"), seconds=FRAME)[0]
    assert first.kind == "stop" and rig.mission.returning is False
    here = rig.pos
    rig.robot.resume()
    rig.free(4.0)
    assert rig.pos == here and rig.pos != world.DEPOT  # no step is queued behind a stop


def test_other_gestures_do_not_interrupt_the_drive_back_but_stop_does():
    rig = Rig()
    rig.place(2, -2, "right")
    rig.show(seen("call"), seconds=1.2)
    rig.free(0.8)
    out = rig.show(seen("like"), seconds=1.0)
    assert not [d for d in out if d.kind == "executed"]
    assert rig.mission.returning


def test_a_blocked_route_is_refused_with_a_reason(monkeypatch):
    rig = Rig()
    rig.place(2, -2, "right")
    monkeypatch.setattr(world, "plan_route", lambda *a, **k: None)
    assert rig.do("call", seconds=1.4) == [] and "no clear route" in rig.message and rig.mission.blocked == 1


def test_the_route_planner_uses_only_free_cells_from_anywhere_and_any_heading():
    for x in range(-2, 3):
        for y in range(-2, 3):
            if (x, y) in world.OBSTACLES:
                continue
            for heading in ("up", "right", "down", "left"):
                plan = world.plan_route((x, y), heading, world.DEPOT)
                assert plan is not None
                robot = RobotStateService(clock=lambda: 0.0)
                robot._set(robot.status().state, "t", position=Position(x=x, y=y), heading=heading)
                cells = []
                for action in plan:
                    assert robot._apply(action, "test")[0], (x, y, heading, plan)
                    robot._ends_at = None
                    p = robot.status().position
                    cells.append((p.x, p.y))
                assert (cells[-1] if cells else (x, y)) == world.DEPOT and not set(cells) & world.OBSTACLES


# ---------------------------------------------------------------------------------------------- a whole mission
def test_a_complete_mission_by_gestures_only():
    rig = Rig()
    gesture = {"rotate": "peace", "rotate_left": "one", "forward": "like"}
    for command in TO_PICKUP:
        assert rig.do(gesture[command], seconds=0.8) == [command]
        rig.finish()
    assert rig.pos == (-2, 2) and rig.mission.can_pickup
    assert rig.do("fist") == ["pickup"]
    rig.finish()
    for command in TO_DELIVERY:
        assert rig.do(gesture[command], seconds=0.8) == [command]
        rig.finish()
    assert rig.pos == (2, -2) and rig.mission.can_deliver
    assert rig.do("ok") == ["deliver"]
    rig.finish()
    assert (rig.mission.state, rig.mission.blocked) == ("delivery_completed", 0)
    assert rig.do("call", seconds=1.4) == ["return_depot"]
    rig.finish()
    assert rig.pos == world.DEPOT and rig.mission.package == "delivered"


# ---------------------------------------------------------------------------------------------- pointing and the API
def _hand():
    pts = np.random.default_rng(3).uniform(-0.1, 0.1, (21, 3)).astype(np.float32) + np.array([0.5, 0.5, 0], np.float32)
    return DetectedHand("Right", 0.9, pts, None)


def test_geometric_pointing_is_not_read_in_delivery_but_still_is_elsewhere():
    rec = FakeRecognizer([FakeResult("gesture", "one")])
    services = build_services(Settings(), ModelService(lambda: rec))
    services.model.load()
    calls = []
    real = services.recognition.directions.read
    services.recognition.directions.read = lambda *a, **k: calls.append(1) or real(*a, **k)
    services.recognition.process_hands([_hand()], 640, 480, publish=False)
    assert calls == [] and services.recognition.decision is not None  # Package Delivery: recognised gestures only
    services.hybrid.configure(mode="standard")  # any other page keeps the pointing reader
    services.recognition.process_hands([_hand()], 640, 480, publish=False)
    assert calls


def test_the_interaction_endpoint_reports_the_delivery_profile_and_the_robot_accepts_the_new_commands():
    with make_client() as client:
        state = client.get("/api/v1/interaction").json()
        assert state["mode"] == "mission" and state["static_overrides"]["call"] == "return_depot"
        assert client.post("/api/v1/robot/command", json={"command": "start"}).status_code == 200
        turned = client.post("/api/v1/robot/command", json={"command": "rotate_180"}).json()
        assert turned["heading"] == "left"
        mission = client.get("/api/v1/robot/state").json()["mission"]
        assert mission["depot"] == {"x": -2, "y": 2} and "can_return" in mission and mission["returning"] is False
