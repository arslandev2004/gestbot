"""Gesture-driven delivery: static and dynamic gestures, arbitration, STOP, cancellation and a whole mission.
Recognition here is replayed from labelled predictions (no webcam): it proves the routing, not live accuracy."""

import itertools

import pytest

from app.api.websocket.manager import EventManager
from app.services.hybrid_control import HybridController
from backend.tests.test_commands import NO_HAND, Rig, seen
from backend.tests.test_delivery_mission import TO_DELIVERY, TO_PICKUP

THRESHOLD = 0.647685
# The Package Delivery gestures (configs/delivery_gestures.json): thumbs up/down move, one/two fingers turn.
LABEL = {"forward": "like", "backward": "dislike", "rotate": "two_up", "rotate_left": "one"}


class Hybrid(Rig):
    def __init__(self, mode="mission", dynamic=False, sources="hybrid", swap=False):
        super().__init__()
        self.hybrid = HybridController(self.robot, EventManager(), threshold=THRESHOLD, clock=lambda: self.now)
        self.engine.control = self.hybrid
        self.hybrid.on_cancel(self.engine.reset)
        self.hybrid.configure(mode, sources, dynamic, swap)
        self.seq = itertools.count(1)

    def dyn(self, class_id, confidence=0.9, epoch=None, seq=None):
        return self.hybrid.on_dynamic_result(class_id, confidence, seq or next(self.seq),
                                             self.hybrid.epoch if epoch is None else epoch)

    def pose(self, label, seconds=0.6):
        return self.executed(self.show(seen(label), seconds=seconds))

    def settle(self, seconds=2.2):
        self.wait(seconds)

    def pos(self):
        p = self.robot.status().position
        return (p.x, p.y)

    def mission(self):
        return self.robot.status().mission


def test_standard_profile_is_unchanged_fist_pauses_and_ok_continues():
    rig = Hybrid(mode="standard")
    assert rig.hybrid.static_overrides() == {}
    assert rig.engine._mapping()["fist"] == "pause" and rig.engine._mapping()["ok"] == "resume_pause"


def test_mission_profile_maps_fist_to_pickup_and_ok_to_deliver():
    rig = Hybrid()
    assert rig.engine._mapping()["fist"] == "pickup" and rig.engine._mapping()["ok"] == "deliver"
    assert rig.engine._mapping()["stop"] == "stop"


def test_static_gestures_pick_up_and_deliver():
    rig = Hybrid()
    for step in TO_PICKUP:
        assert rig.pose(LABEL[step]) == [step]
        rig.settle()
    assert rig.pos() == (-2, 2)
    assert rig.pose("fist") == ["pickup"]
    assert rig.mission().package == "on_robot"


def test_a_fist_far_from_the_package_is_refused_and_does_not_repeat():
    rig = Hybrid()
    decisions = rig.show(seen("fist"), seconds=3.0)
    assert [d.kind for d in decisions].count("refused") == 1  # once; holding the fist does not retry
    assert rig.mission().package == "at_pickup" and rig.mission().last_event.ok is False


def test_dynamic_gestures_execute_only_when_opted_in():
    off = Hybrid(dynamic=False)
    assert off.dyn(3)["accepted"] is False and off.pos() == (0, 0)
    on = Hybrid(dynamic=True)
    out = on.dyn(3)
    assert out["accepted"] and out["action"] == "forward" and on.pos() == (1, 0)
    assert on.robot.status().last_action.source == "dynamic_gesture"


def test_standard_profile_has_no_dynamic_commands_at_all():
    rig = Hybrid(mode="standard", dynamic=True)
    assert rig.dyn(3)["accepted"] is False and rig.pos() == (0, 0)


def test_low_confidence_and_unmapped_classes_are_rejected():
    rig = Hybrid(dynamic=True)
    assert "threshold" in rig.dyn(3, confidence=THRESHOLD - 0.01)["reason"]
    assert "no mission command" in rig.dyn(9)["reason"]
    assert rig.pos() == (0, 0) and rig.hybrid.executed == 0


def test_one_result_runs_once_and_nothing_is_queued_while_busy():
    rig = Hybrid(dynamic=True)
    assert rig.dyn(3, seq=7)["accepted"]
    assert "already used" in rig.dyn(3, seq=7)["reason"]
    assert "busy" in rig.dyn(3, seq=8)["reason"]  # still moving: the gesture is dropped, not queued
    rig.settle()
    assert rig.pos() == (1, 0)
    assert rig.dyn(3, seq=9)["accepted"]  # a new result after settling runs
    rig.settle()
    assert rig.pos() == (2, 0)  # exactly one step per accepted result


def test_mirrored_camera_directions_are_explicit():
    rig = Hybrid(dynamic=True)
    assert rig.hybrid.dynamic_map()[2] == "rotate" and rig.hybrid.dynamic_map()[1] == "rotate_left"  # raw image
    rig.dyn(2)
    assert rig.robot.status().heading == "down"  # turned right
    flipped = Hybrid(dynamic=True, swap=True)
    assert flipped.hybrid.dynamic_map()[2] == "rotate_left"
    flipped.dyn(2)
    assert flipped.robot.status().heading == "up"


def test_a_moving_hand_holds_static_commands_and_a_steady_pose_releases_them():
    rig = Hybrid(dynamic=True)
    rig.hybrid.note_motion(True)
    held = rig.show(seen("like"), seconds=0.5)
    assert held[-1].kind == "held" and rig.executed(held) == []
    rig.wait(1.5)  # the hold expires
    assert rig.pose("like") == ["forward"]


def test_a_static_command_blocks_the_dynamic_one_for_a_moment():
    rig = Hybrid(dynamic=True)
    assert rig.pose("one") == ["rotate_left"]  # a turn is over after 650 ms
    rig.wait(0.8)  # the robot is free again, a static gesture acted a moment ago
    assert "static gesture just acted" in rig.dyn(3)["reason"]
    rig.settle(2.0)
    assert rig.dyn(3)["accepted"] is True
    rig2 = Hybrid(dynamic=True)
    assert rig2.pose("like") == ["forward"]
    assert "busy" in rig2.dyn(4)["reason"]  # still moving: dropped, not queued


def test_explicit_source_modes():
    dynamic_only = Hybrid(dynamic=True, sources="dynamic")
    assert dynamic_only.show(seen("like"), seconds=0.6)[-1].kind == "held" and dynamic_only.pos() == (0, 0)
    assert dynamic_only.dyn(3)["accepted"]
    static_only = Hybrid(dynamic=True, sources="static")
    assert static_only.dyn(3)["accepted"] is False
    assert static_only.pose("like") == ["forward"]


@pytest.mark.parametrize("sources", ["hybrid", "static", "dynamic"])
def test_stop_always_works_even_when_a_moving_hand_holds_static_commands(sources):
    rig = Hybrid(dynamic=True, sources=sources)
    rig.hybrid.note_motion(True)
    decisions = rig.show(seen("stop"), seconds=0.1)
    assert decisions[0].kind == "stop" and rig.state == "stopped"


def test_obstacles_still_block_recognised_commands():
    rig = Hybrid(dynamic=True)
    rig.robot._set(rig.robot.status().state, "t", position=type(rig.robot.status().position)(x=0, y=1))
    rig.robot._set(rig.robot.status().state, "t", position=type(rig.robot.status().position)(x=0, y=1), heading="right")
    out = rig.dyn(3)  # (1,1) is a crate
    assert out["accepted"] is False and "obstacle" in out["reason"]
    assert rig.mission().blocked == 1 and rig.pos() == (0, 1)


def test_stop_during_movement_cancels_it_and_a_stale_classification_is_discarded():
    rig = Hybrid(dynamic=True)
    started = rig.hybrid.epoch  # a live evaluation begins here
    assert rig.pose("like") == ["forward"]
    rig.show(seen("stop"), seconds=0.1)
    assert rig.pos() == (0, 0)  # the movement in progress was cancelled
    assert rig.hybrid.epoch > started
    assert "Cancelled" in rig.dyn(3, epoch=started)["reason"]  # the old evaluation finishes after the stop
    rig.robot.resume()
    assert rig.dyn(3, epoch=started)["accepted"] is False
    rig.settle()
    assert rig.pos() == (0, 0)  # nothing replayed after Resume


def test_disconnect_and_reset_cancel_unfinished_work():
    rig = Hybrid(dynamic=True)
    old = rig.hybrid.epoch
    rig.pose("like")
    rig.robot.connection_lost()
    assert rig.pos() == (0, 0) and rig.hybrid.epoch > old
    assert "Cancelled" in rig.dyn(3, epoch=old)["reason"]
    rig.robot.resume()
    mid = rig.hybrid.epoch
    rig.robot.reset()
    assert rig.hybrid.epoch > mid
    assert "Cancelled" in rig.dyn(3, epoch=mid)["reason"]


def test_ending_the_camera_session_turns_dynamic_commands_off():
    rig = Hybrid(dynamic=True)
    rig.hybrid.disable_dynamic()
    assert rig.hybrid.dynamic is False and rig.dyn(3)["accepted"] is False


def test_a_complete_hybrid_controlled_delivery():
    """Static poses for turns, pickup and delivery; dynamic swipes for forward steps. Every step goes through the
    same robot.perform the buttons use."""
    rig = Hybrid(dynamic=True)
    pose = LABEL

    def step(command, dynamic=False):
        if dynamic:  # forward by a palm lift (class 3)
            assert rig.dyn(3)["accepted"], rig.robot.status().last_action.message
        else:
            assert rig.pose(pose[command]) == [command], command
        rig.settle(3.0)

    for command in TO_PICKUP:
        step(command, dynamic=(command == "forward"))
    assert rig.pos() == (-2, 2)
    assert rig.pose("fist") == ["pickup"]
    rig.settle(3.0)
    for command in TO_DELIVERY:
        step(command, dynamic=(command == "forward"))
    assert rig.pos() == (2, -2)
    assert rig.pose("ok") == ["deliver"]
    m = rig.mission()
    assert (m.state, m.package, m.blocked) == ("delivery_completed", "delivered", 0)
    assert m.commands == len(TO_PICKUP) + len(TO_DELIVERY) + 2
