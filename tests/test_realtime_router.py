import json
import re
from pathlib import Path

import numpy as np
import pytest

from gesturecontrol.movement.detector import MovementConfig, State, instant_stop_labels
from gesturecontrol.realtime import dynamic_classifier as dc
from gesturecontrol.realtime import router as rt
from gesturecontrol.realtime.dynamic_classifier import (DynamicPrediction, DynamicStatus,
                                                        ScoringClassifier, UnavailableClassifier)
from gesturecontrol.realtime.router import (Frame, RecognitionRouter, RouterConfig, Route,
                                            StaticObservation, mask_static)
from gesturecontrol.realtime.sequence import SequenceConfig
from gesturecontrol.vision.hand_landmarker import DetectedHand

ROOT = Path(__file__).resolve().parents[1]
W, H = 640, 360
STEP = 33.0
INSTANT = frozenset({"stop"})

THUMB = StaticObservation("recognized", "like", 0.95)
STOP = StaticObservation("recognized", "stop", 0.97)
UNSURE = StaticObservation("uncertain", "like", 0.5)
NOTHING = StaticObservation("no_gesture", "no_gesture", 0.9)


def hand(x):
    rng = np.random.default_rng(3)
    offsets = rng.uniform(-1, 1, (21, 3)).astype(np.float32) * 0.1
    offsets[0] = 0
    return DetectedHand("Right", 0.9, offsets + np.array([x, 0.5, 0], np.float32), None)


class Recorder:
    """A test double that records what it is asked and answers as told. Not a model."""

    name, classes = "recorder", (0, 1, 2)

    def __init__(self, answer=None, error=None):
        self.answer = answer or DynamicPrediction(DynamicStatus.ACCEPTED, 2, 0.93, None, "recorder")
        self.error, self.inputs = error, []

    def predict(self, item):
        self.inputs.append(item)
        if self.error:
            raise self.error
        return self.answer


def make(classifier=None, mapping=None, **config):
    return RecognitionRouter(classifier, MovementConfig(), SequenceConfig(),
                             RouterConfig(**config), mapping, INSTANT)


class Scene:
    """Drives a router with a hand that rests, moves, rests again."""

    def __init__(self, router, static=(THUMB,)):
        self.router, self.static, self.t, self.x, self.log = router, tuple(static), 0.0, 0.2, []

    def frame(self, hands="hand", static=None, t=None):
        if t is not None:
            self.t = t
        hands = {"hand": [hand(self.x)], "none": [], "failed": None}[hands] \
            if isinstance(hands, str) else hands
        out = self.router.process(Frame(self.t, hands, W, H, self.static if static is None else tuple(static)))
        self.log.append(out)
        self.t += STEP
        return out

    def rest(self, n, **kw):
        return [self.frame(**kw) for _ in range(n)]

    def move(self, n, dx=0.008, **kw):
        out = []
        for _ in range(n):
            self.x += dx
            out.append(self.frame(**kw))
        return out

    def away(self, n):
        return [self.frame(hands="none") for _ in range(n)]


# ---------------------------------------------------------------- static route

def test_a_still_hand_routes_to_the_static_recogniser():
    scene = Scene(make())
    results = scene.rest(20)
    assert {r.route for r in results} == {Route.STATIC}
    assert all(r.static_allowed and r.state is State.STATIONARY for r in results)
    assert all(r.dynamic is None and r.command is None for r in results)


def test_a_still_hand_without_a_confident_static_result_gives_no_command():
    low = Scene(make(), static=(UNSURE,)).rest(10)[-1]
    assert low.route is Route.NONE and low.reason == "low_confidence" and low.static_allowed
    empty = Scene(make(), static=()).rest(10)[-1]
    assert empty.route is Route.NONE and empty.reason == "no_static_result"


def test_no_hand_is_none_and_never_holds_static_results_back():
    out = Scene(make(), static=()).away(5)[-1]
    assert out.route is Route.NONE and out.reason == "no_hand" and out.static_allowed
    assert out.state is State.NO_GESTURE


# ---------------------------------------------------------------- dynamic route

def test_a_moving_hand_routes_to_the_dynamic_path_and_masks_static_results():
    scene = Scene(make())
    scene.rest(10)
    moving = scene.move(25)
    assert moving[-1].route is Route.DYNAMIC and moving[-1].reason == "collecting"
    assert moving[-1].state is State.CANDIDATE and not moving[-1].static_allowed
    seen = mask_static([THUMB, NOTHING], moving[-1], INSTANT)
    assert [o.status for o in seen] == ["uncertain", "uncertain"]  # cannot start or release anything


def test_masking_keeps_stop_and_frames_without_a_result():
    moving = Scene(make()).move(25)[-1]
    seen = mask_static([STOP, StaticObservation("no_hand"), StaticObservation("error")], moving, INSTANT)
    assert [o.status for o in seen] == ["recognized", "no_hand", "error"]
    still = Scene(make()).rest(10)[-1]
    assert mask_static([THUMB], still, INSTANT) == (THUMB,)


def test_the_segment_is_classified_once_when_the_hand_stops_and_then_everything_resets():
    recorder = Recorder()
    router = make(recorder, mapping={2: "dance"})
    scene = Scene(router)
    scene.rest(10)
    scene.move(45)
    after = scene.rest(20)
    done = [r for r in after if r.route is Route.DYNAMIC and r.reason != "collecting"]
    assert len(done) == 1 and done[0].reason == "completed"
    assert done[0].dynamic.label == 2 and done[0].command == "dance"
    assert len(recorder.inputs) == 1 and router.completed == 1
    item = recorder.inputs[0]
    item.validate()
    assert item.sequence.shape == (32, 104) and item.schema == "dyn-v1"
    assert item.detected_share == 1.0 and (np.diff(item.frame_timestamps_ms) > 0).all()
    assert item.start_ms < item.end_ms
    # reset: empty buffer, the static route is back, and the next gesture is a new sequence
    fresh = router.buffer.snapshot()  # the still hand has started a new sequence after the old one
    assert fresh.sequence_id != item.sequence_id and fresh.start_ms > item.end_ms
    assert after[-1].route is Route.STATIC and after[-1].static_allowed
    first_id = item.sequence_id
    scene.move(45)
    scene.rest(20)
    assert len(recorder.inputs) == 2 and recorder.inputs[1].sequence_id != first_id


def test_a_brief_twitch_is_not_classified():
    recorder = Recorder()
    scene = Scene(make(recorder))
    scene.rest(10)
    scene.move(2, dx=0.03)
    out = scene.rest(15)
    assert recorder.inputs == []
    assert any(r.reason == "movement_too_brief" for r in out)


def test_movement_that_never_ends_is_dropped_and_waits_for_stillness():
    recorder = Recorder()
    scene = Scene(make(recorder, max_gesture_ms=1000.0, min_gesture_ms=300.0))
    scene.rest(5)
    out = scene.move(60)
    reasons = [r.reason for r in out]
    assert "movement_too_long" in reasons and reasons[-1] == "waiting_for_stillness"
    assert not out[-1].static_allowed
    scene.rest(15)  # still again: the long movement is not classified afterwards
    assert recorder.inputs == []


# ---------------------------------------------------------------- missing hands

def test_a_hand_that_leaves_ends_the_gesture_after_the_gap_rule():
    recorder = Recorder()
    scene = Scene(make(recorder))
    scene.rest(5)
    scene.move(45)
    out = scene.away(8)  # 264 ms without a hand, longer than the 150 ms gap rule
    assert len(recorder.inputs) == 1
    assert [r.route for r in out if r.route is Route.DYNAMIC and r.reason != "collecting"]
    assert out[-1].state is State.NO_GESTURE and out[-1].route is Route.NONE
    assert len(scene.router.buffer) == 0


def test_a_short_dropout_does_not_split_the_gesture():
    recorder = Recorder()
    scene = Scene(make(recorder))
    scene.rest(5)
    scene.move(20)
    scene.away(2)  # 66 ms
    scene.move(20)
    scene.rest(20)
    assert len(recorder.inputs) == 1
    assert recorder.inputs[0].hand_found.sum() < len(recorder.inputs[0].hand_found)


def test_a_gesture_seen_in_too_few_frames_is_not_classified():
    recorder = Recorder()
    router = make(recorder)
    scene = Scene(router)
    scene.rest(5)
    for i in range(50):  # the hand is found on every other frame only
        scene.x += 0.008
        scene.frame(hands="hand" if i % 2 == 0 else "none")
    out = scene.rest(20)
    verdicts = [r for r in out if r.route is Route.DYNAMIC and r.reason != "collecting"]
    assert recorder.inputs == []  # the classifier is never asked
    assert len(verdicts) == 1
    assert verdicts[0].dynamic.status is DynamicStatus.INSUFFICIENT_DATA and verdicts[0].command is None


def test_a_detector_failure_is_treated_like_a_missing_hand():
    scene = Scene(make())
    scene.rest(5)
    assert scene.frame(hands="failed").route is Route.STATIC  # a one-frame gap changes nothing
    scene.rest(2)
    scene.frame(hands="failed")
    assert scene.router.buffer.snapshot() is not None


# ---------------------------------------------------------------- stop priority

def test_stop_is_routed_at_once_while_the_hand_is_still_or_moving():
    for prepare in (lambda s: s.rest(8), lambda s: (s.rest(8), s.move(30))):
        scene = Scene(make(Recorder()))
        prepare(scene)
        out = scene.frame(static=(STOP,))
        assert out.route is Route.STOP and out.static_allowed and out.reason == "stop_gesture"
        assert mask_static([STOP], out, INSTANT) == (STOP,)


def test_stop_wins_over_a_dynamic_gesture_in_progress_and_cancels_it():
    recorder = Recorder()
    scene = Scene(make(recorder, mapping={2: "dance"}))
    scene.rest(5)
    scene.move(30)
    assert scene.frame(static=(STOP, THUMB)).route is Route.STOP
    stopped_at = scene.t - STEP
    out = scene.rest(15, static=())
    assert recorder.inputs == [] and all(r.command is None for r in out)
    assert scene.router.buffer.snapshot().start_ms > stopped_at  # nothing of the cancelled gesture is kept


def test_stop_is_not_held_back_by_an_out_of_order_timestamp_or_a_missing_hand():
    scene = Scene(make())
    scene.rest(5)
    assert scene.frame(t=10.0, static=(STOP,)).route is Route.STOP  # earlier than the last frame
    assert scene.frame(hands="none", static=(STOP,)).route is Route.STOP


def test_an_uncertain_stop_is_not_a_stop():
    out = Scene(make()).rest(5, static=(StaticObservation("uncertain", "stop", 0.6),))[-1]
    assert out.route is not Route.STOP


def test_the_instant_stop_labels_are_the_command_configuration_ones():
    assert "stop" in instant_stop_labels()
    assert "stop" in RecognitionRouter().instant


# ---------------------------------------------------------------- timestamps

def test_a_frame_with_a_bad_timestamp_is_ignored_and_allows_nothing():
    scene = Scene(make())
    scene.rest(5)
    out = scene.frame(t=0.0)
    assert out.route is Route.NONE and out.reason == "out_of_order" and not out.static_allowed
    assert scene.frame(t=scene.router.buffer.snapshot().end_ms + STEP).route is Route.STATIC


# ---------------------------------------------------------------- confidence and the interface

def finish(classifier, mapping=None):
    router = make(classifier, mapping)
    scene = Scene(router)
    scene.rest(5)
    scene.move(45)
    done = [r for r in scene.rest(20) if r.route is Route.DYNAMIC and r.reason != "collecting"]
    assert len(done) == 1
    return done[0]


def test_the_unavailable_placeholder_never_produces_a_prediction_or_a_command():
    out = finish(None, {1: "forward"})
    p = out.dynamic
    assert p.status is DynamicStatus.UNAVAILABLE and p.label is None and p.confidence is None
    assert out.command is None and not p.accepted


def test_low_confidence_gives_no_command_and_no_label():
    classifier = ScoringClassifier(lambda x: [0.1, 0.45, 0.45], (0, 1, 2), 0.8, "double")
    out = finish(classifier, {1: "forward", 2: "dance"})
    assert out.dynamic.status is DynamicStatus.LOW_CONFIDENCE
    assert out.dynamic.label is None and out.command is None
    assert out.dynamic.confidence == pytest.approx(0.45)


def test_a_confident_class_without_a_mapping_gives_no_command():
    classifier = ScoringClassifier(lambda x: [0.02, 0.03, 0.95], (0, 1, 2), 0.8, "double")
    out = finish(classifier, mapping={})
    assert out.dynamic.accepted and out.dynamic.label == 2
    assert out.command is None and out.reason == "no_mapping"


def test_a_confident_mapped_class_gives_its_command_and_a_confident_no_gesture_gives_none():
    yes = ScoringClassifier(lambda x: [0.02, 0.03, 0.95], (0, 1, 2), 0.8, "double")
    assert finish(yes, {2: "dance"}).command == "dance"
    nothing = ScoringClassifier(lambda x: [0.95, 0.03, 0.02], (0, 1, 2), 0.8, "double")
    out = finish(nothing, {2: "dance"})
    assert out.dynamic.status is DynamicStatus.NO_GESTURE and out.command is None


def test_a_failing_or_invalid_classifier_never_gives_a_command():
    assert finish(Recorder(error=RuntimeError("boom")), {2: "dance"}).dynamic.status is DynamicStatus.ERROR
    garbage = ScoringClassifier(lambda x: [0.9, 0.9, 0.9], (0, 1, 2), 0.8, "double")
    out = finish(garbage, {2: "dance"})
    assert out.dynamic.status is DynamicStatus.ERROR and out.command is None
    crash = ScoringClassifier(lambda x: 1 / 0, (0, 1, 2), 0.8, "double")
    assert finish(crash, {2: "dance"}).command is None


def test_decide_is_the_one_rejection_rule():
    for p, status in (([0.7, 0.3], DynamicStatus.LOW_CONFIDENCE), ([0.1, 0.9], DynamicStatus.ACCEPTED),
                      ([0.9, 0.1], DynamicStatus.NO_GESTURE), ([0.5, np.nan], DynamicStatus.ERROR),
                      ([0.5, 0.2], DynamicStatus.ERROR)):
        assert dc.decide(p, (0, 5), 0.8, "x").status is status
    assert dc.decide([0.8, 0.2], (0, 5), 0.8, "x").status is DynamicStatus.NO_GESTURE  # at the threshold
    with pytest.raises(ValueError):
        dc.decide([0.5, 0.5], (0, 5), 0.0, "x")
    with pytest.raises(ValueError):
        ScoringClassifier(lambda x: x, (), 0.8, "x")


def test_the_input_is_validated_before_a_model_sees_it():
    good = dict(sequence=np.zeros((32, 104), np.float32), schema="dyn-v1", detected_share=1.0,
                duration_s=1.0, start_ms=0.0, end_ms=1000.0, frame_timestamps_ms=np.array([0.0, 33.0]),
                hand_found=np.array([True, True]), sequence_id=1)
    dc.DynamicInput(**good).validate()
    for change in ({"schema": "dyn-v0"}, {"sequence": np.zeros((31, 104), np.float32)},
                   {"sequence": np.full((32, 104), np.nan, np.float32)},
                   {"frame_timestamps_ms": np.array([33.0, 0.0])}, {"hand_found": np.array([True])},
                   {"detected_share": 1.5}):
        with pytest.raises(dc.InvalidInput):
            dc.DynamicInput(**{**good, **change}).validate()
    seen = []
    model = ScoringClassifier(lambda x: seen.append(x) or [0.0, 1.0], (0, 1), 0.5, "x")
    bad = dc.DynamicInput(**{**good, "schema": "dyn-v0"})
    assert model.predict(bad).status is DynamicStatus.ERROR and seen == []


def test_the_mapping_is_empty_and_refuses_stop_and_unknown_classes(tmp_path):
    assert dc.load_mapping() == {}
    def write(mapping):
        path = tmp_path / "m.json"
        path.write_text(json.dumps({"mapping": mapping}), encoding="utf-8")
        return path
    assert dc.load_mapping(write({"3": "dance"}), ["dance"]) == {3: "dance"}
    for bad in ({"3": "stop"}, {"99": "dance"}, {"3": "fly"}):
        with pytest.raises(ValueError):
            dc.load_mapping(write(bad), ["dance"])


# ---------------------------------------------------------------- configuration and isolation

def test_the_config_files_load_and_agree_with_the_movement_detector():
    loaded = rt.load_config()
    movement = json.loads((ROOT / "configs" / "movement.json").read_text())["detector"]
    assert loaded["movement"].max_gap_ms == movement["max_gap_ms"] == loaded["sequence"].max_gap_ms
    assert loaded["router"].max_gesture_ms <= loaded["sequence"].max_span_ms
    assert "provisional" in json.loads((ROOT / "configs" / "realtime_dynamic.json").read_text())["status"]


def test_router_limits_are_validated():
    with pytest.raises(ValueError):
        RouterConfig(min_gesture_ms=5000.0, max_gesture_ms=1000.0)
    with pytest.raises(ValueError):
        RouterConfig(min_detected_share=2.0)


def test_the_realtime_package_does_not_touch_e8_the_backend_or_the_command_engine():
    forbidden = re.compile(r"^\s*(from|import)\s+(app\b|backend\b|gesturecontrol\.models\b|"
                           r"gesturecontrol\.vision\.(live_recognition|pipeline)\b)", re.M)
    for path in (ROOT / "src" / "gesturecontrol" / "realtime").glob("*.py"):
        assert not forbidden.search(path.read_text(encoding="utf-8")), path.name


# ---------------------------------------------------------------- STOP safety policy (final decision)
# 1. STOP executes immediately, also while the hand moves.  2. STOP overrides dynamic recognition.
# 3. STOP cancels the active temporal sequence.  4. Movement detection cannot suppress STOP.

@pytest.mark.parametrize("speed_on", [0.01, 1.0, 1000.0])
def test_no_movement_setting_can_suppress_stop(speed_on):
    """Always-moving, default and never-moving detectors: STOP is routed the same way."""
    router = RecognitionRouter(Recorder(), MovementConfig(speed_on=speed_on, speed_off=speed_on / 2),
                               SequenceConfig(), RouterConfig(), {2: "dance"}, INSTANT)
    scene = Scene(router)
    scene.rest(6)
    scene.move(25)
    out = scene.frame(static=(STOP,))
    assert out.route is Route.STOP and out.static_allowed
    assert mask_static([STOP], out, INSTANT) == (STOP,)


def test_stop_is_routed_in_every_movement_state():
    seen = set()
    scene = Scene(make(Recorder()))
    plan = [("rest", 6), ("move", 3), ("move", 20), ("rest", 3), ("away", 8), ("rest", 3)]
    for kind, n in plan:
        for _ in range(n):
            if kind == "rest":
                scene.frame(static=(THUMB,))
            elif kind == "move":
                scene.x += 0.008
                scene.frame(static=(THUMB,))
            else:
                scene.frame(hands="none", static=())
            out = scene.frame(hands="none" if kind == "away" else "hand", static=(STOP,))  # a stop at every point
            seen.add(out.state)
            assert out.route is Route.STOP and out.reason == "stop_gesture" and out.static_allowed
    assert seen >= {State.STATIONARY, State.MOVING, State.CANDIDATE, State.NO_GESTURE}


def test_stop_survives_bad_input_of_every_kind():
    scene = Scene(make())
    scene.rest(5)
    for kwargs in ({"t": float("nan")}, {"t": float("inf")}, {"t": -5.0}, {"hands": "failed"}, {"hands": "none"}):
        assert scene.frame(static=(STOP,), **kwargs).route is Route.STOP, kwargs


def test_stop_in_a_frame_with_two_hands_wins_over_the_other_hands_command():
    scene = Scene(make(Recorder(), {2: "dance"}))
    scene.rest(5)
    out = scene.frame(static=(THUMB, STOP, NOTHING))
    assert out.route is Route.STOP
    assert [o.label for o in mask_static([THUMB, STOP], scene.log[-1], INSTANT)] == ["like", "stop"]


def test_stop_cancels_the_temporal_sequence_and_what_it_collected():
    recorder = Recorder()
    router = make(recorder, {2: "dance"})
    scene = Scene(router)
    scene.rest(5)
    scene.move(30)
    collecting = router.buffer.sequence_id
    assert collecting is not None and len(router.buffer) > 20
    out = scene.frame(static=(STOP,))
    stopped_at = scene.t - STEP
    assert out.route is Route.STOP and router.completed == 0 and recorder.inputs == []
    assert router.buffer.snapshot() is None  # the collected frames are gone
    # the hand keeps moving after the stop: that movement is not turned into a gesture
    later = scene.move(30)
    assert {r.reason for r in later} <= {"waiting_for_stillness"}
    assert recorder.inputs == [] and all(r.command is None for r in later)
    scene.rest(20)
    assert recorder.inputs == []  # nothing from before the stop is classified afterwards
    fresh = router.buffer.snapshot()
    assert fresh.sequence_id != collecting and fresh.start_ms > stopped_at


def test_a_stop_during_classification_time_never_reaches_the_classifier():
    """The classifier is asked only when no stop is in the frame that ends the movement."""
    recorder = Recorder()
    router = make(recorder, {2: "dance"})
    scene = Scene(router)
    scene.rest(5)
    scene.move(40)
    for _ in range(20):
        out = scene.frame(static=(STOP,))  # stop shown while the hand comes to rest
        assert out.route is Route.STOP
    assert recorder.inputs == []


def test_the_dynamic_path_has_no_way_to_produce_a_stop_command():
    for command in ("stop",):
        with pytest.raises(ValueError):
            dc.load_mapping(path=_write_mapping({"3": command}))
    # even a classifier that answers with the best possible confidence and a mapped class
    # produces only the mapped command, never a stop and never a reset of a stop latch
    classifier = ScoringClassifier(lambda x: [0.0, 0.0, 1.0], (0, 1, 2), 0.8, "double")
    assert finish(classifier, {2: "dance"}).command == "dance"


def _write_mapping(mapping):
    import tempfile
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump({"mapping": mapping}, handle)
    handle.close()
    return Path(handle.name)


def test_masking_is_a_pure_function_that_never_alters_a_stop():
    rng = np.random.default_rng(0)
    statuses = ["recognized", "no_gesture", "uncertain", "no_hand", "not_detected", "error"]
    labels = ["like", "stop", "fist", None]
    for _ in range(300):
        observations = [StaticObservation(statuses[rng.integers(6)], labels[rng.integers(4)], 0.9)
                        for _ in range(rng.integers(0, 4))]
        routing = rt.Routing(Route.DYNAMIC, "collecting", State.CANDIDATE, bool(rng.integers(2)))
        seen = mask_static(observations, routing, INSTANT)
        assert len(seen) == len(observations)
        for before, after in zip(observations, seen):
            if before.status == "recognized" and before.label == "stop":
                assert after == before
            if routing.static_allowed:
                assert after == before
            elif after != before:
                assert after.status == "uncertain" and before.status in ("recognized", "no_gesture")
