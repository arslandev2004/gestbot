"""PARKED profile (configs/gesture_commands.finger_control.json; not the live one). Finger control: pointing walks, fingers choose a house, thumbs up confirms, picks up and delivers.
Predictions are replayed (no webcam), so this proves the routing and geometry, not live recognition."""

import pytest

from app.core.behaviour import CONFIG, load_behaviour
from app.schemas.prediction import RecognitionState
from app.services.pointing import DirectionReader, SAMPLES
from backend.tests.test_commands import FRAME, NO_HAND, Rig, seen
from backend.tests.test_pointing import Hand


def rig() -> Rig:
    made = Rig()
    made.engine.behaviour = load_behaviour(CONFIG.with_name("gesture_commands.finger_control.json"))
    return made


def act(made, label, seconds=0.6):
    """Show a gesture, then take the hand away."""
    done = made.executed(made.show(seen(label), seconds=seconds))
    made.show(NO_HAND, seconds=2.0)
    return done


def mission(made):
    return made.robot.status().mission


def cell(made):
    p = made.robot.status().position
    return (p.x, p.y)


@pytest.mark.parametrize("label, at, heading", [("point_up", (0, -1), "up"), ("point_down", (0, 1), "down"),
                                                ("point_left", (-1, 0), "left"), ("point_right", (1, 0), "right")])
def test_each_direction_faces_and_steps_that_way(label, at, heading):
    made = rig()
    made.robot.set_destination(3)
    act(made, label)
    assert cell(made) == at and made.robot.status().heading == heading


def test_nothing_walks_until_a_house_is_chosen():
    made = rig()
    for label in ("point_down", "point_left", "point_right"):
        assert not act(made, label)
    assert cell(made) == (0, 0) and mission(made).selecting


@pytest.mark.parametrize("label, house", [("one", 1), ("point_up", 1), ("peace", 2), ("two_up", 2), ("three", 3),
                                          ("three2", 3), ("four", 4)])
def test_fingers_preview_and_thumbs_up_confirms(label, house):
    made = rig()
    act(made, label)
    assert mission(made).preview == house and mission(made).selecting and cell(made) == (0, 0)
    act(made, "like")
    assert not mission(made).selecting and mission(made).destination == house
    assert mission(made).commands == 0 and mission(made).started_at is None


def test_thumbs_up_without_a_number_confirms_nothing():
    made = rig()
    assert not act(made, "like") and mission(made).selecting


def test_a_thumb_still_up_after_confirming_does_not_pick_up():
    made = rig()
    act(made, "peace")
    made.show(seen("like"), seconds=3)
    assert mission(made).package == "at_pickup" and not mission(made).selecting
    assert made.show(seen("like"), seconds=FRAME)[0].kind == "held"


def test_a_finger_still_up_after_a_button_choice_does_not_walk():
    made = rig()
    made.show(seen("point_up"))
    made.robot.set_destination(2)
    assert not made.executed(made.show(seen("point_up"), seconds=2))
    made.show(NO_HAND)
    assert made.executed(made.show(seen("point_up"))) == ["walk_up"]


def test_thumbs_down_chooses_again_and_numbers_mean_nothing_while_walking():
    made = rig()
    act(made, "one"), act(made, "like")
    assert not act(made, "four") and mission(made).destination == 1
    act(made, "dislike")
    assert mission(made).selecting


def test_different_commands_on_two_hands_do_nothing():
    made = rig()
    made.robot.set_destination(3)
    kinds = {d.kind for d in made.show(seen("point_up"), seen("point_left"), seconds=2)}
    assert kinds == {"conflict"} and cell(made) == (0, 0)


def test_losing_the_hand_ends_the_walk_after_the_step_in_progress():
    made = rig()
    made.robot.set_destination(3)
    made.show(seen("point_right"), seconds=0.6)
    assert not made.executed(made.show(NO_HAND, seconds=3))
    assert cell(made) == (1, 0) and made.robot.status().action is None


def test_a_new_direction_waits_for_the_step_in_progress():
    made = rig()
    made.robot.set_destination(3)
    made.show(seen("point_right"), seconds=0.5)
    assert made.robot.status().action == "walk_right"
    made.show(seen("point_up"), seconds=0.4)
    assert cell(made) == (1, 0)


def test_stop_clears_a_preview_and_blocks_every_gesture():
    made = rig()
    act(made, "three")
    made.show(seen("stop"), seconds=FRAME)
    for label in ("one", "like", "point_up", "dislike"):
        assert not act(made, label)
    assert made.state == "stopped" and mission(made).preview is None


def test_a_whole_delivery_by_hand():
    made = rig()
    act(made, "three"), act(made, "like")
    for label in ["point_left"] * 2 + ["point_down"] * 2:  # to the pickup corner
        act(made, label)
    assert cell(made) == (-2, 2)
    assert act(made, "like") == ["confirm_action"] and mission(made).package == "on_robot"
    for label in ["point_right"] * 2 + ["point_up"] * 4 + ["point_right"] * 2:
        act(made, label)
    assert cell(made) == (2, -2), made.robot.status().last_action
    act(made, "like")
    assert mission(made).package == "delivered"


def test_pointing_gets_a_dead_zone_hysteresis_and_smoothing():
    reader = DirectionReader()
    assert reader.read(0, Hand(-90), 640, 640)[1] == "up"
    assert reader.read(0, Hand(-90 + 38), 640, 640)[1] == "up"  # stays past the entry angle
    reader.forget()
    assert reader.read(0, Hand(-90 + 38), 640, 640)[1] is None  # but would not enter there
    assert reader.read(0, object(), 640, 640) is None


def test_calibration_learns_a_mirrored_camera_and_the_persons_angle():
    reader = DirectionReader()
    reader.capture("right")
    for _ in range(SAMPLES):  # image right: only a mirroring camera shows the person's right there
        reader.read(0, Hand(0), 640, 640)
    assert reader.flip_x and not reader.capturing
    reader.capture("up")
    for _ in range(SAMPLES):
        reader.read(0, Hand(-75), 640, 640)
    assert reader.centres["up"] != 90 and reader.read(0, Hand(180), 640, 640)[1] == "left"
    reader.capture("down")
    for _ in range(SAMPLES):
        reader.read(0, Hand(-90), 640, 640)
    assert "did not look like" in reader.message and reader.centres["down"] == -90


def test_an_abandoned_calibration_expires():
    now = [0.0]
    reader = DirectionReader(clock=lambda: now[0])
    reader.capture("left")
    now[0] = 11.0
    assert not reader.capturing


def test_calibration_api(client):
    assert client.get("/api/v1/interaction/calibration").json()["calibrated"] is False
    body = client.post("/api/v1/interaction/calibration", json={"capture": "up"}).json()
    assert body["capturing"] == "up"
    body = client.post("/api/v1/interaction/calibration", json={"centres": {"up": 80}, "flip_x": True}).json()
    assert body["calibrated"] and body["flip_x"] and body["capturing"] is None
