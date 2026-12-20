"""The Testing Lab: all 18 mappings, guided trials, safety and export.

Scripted frames and a hand-driven clock; no camera, MediaPipe, model or dataset.
"""

from __future__ import annotations

import csv
import io
import json
import time
from contextlib import nullcontext

import numpy as np
import pytest

from app.core.behaviour import load_behaviour
from app.schemas import lab as lab_schema
from app.schemas.lab import GuidedSetup
from app.services import command_service, dataset_service, lab_metrics, lab_service, robot_state_service
from app.services.lab_service import LabService, build_trials
from app.services.model_service import ModelService
from backend.tests.conftest import FakeRecognizer, FakeResult, make_client

BASE = "/api/v1/lab"
FRAME = 1 / 30

# Written out here, not read from the configuration: gesture, command, what must change.
EXPECTED = {
    "stop": ("stop", {"state": "stopped"}),
    "one": ("forward", {"state": "moving", "position": (1, 0)}),
    "peace_inverted": ("backward", {"state": "moving", "position": (-1, 0)}),
    "two_up": ("rotate", {"state": "rotating", "heading": "down"}),
    "two_up_inverted": ("rotate_left", {"state": "rotating", "heading": "up"}),
    "stop_inverted": ("home", {"state": "moving", "position": (0, 0)}),
    "fist": ("pause", {"state": "paused"}),
    "ok": ("resume_pause", {"state": "active"}),
    "four": ("faster", {"speed": 3}),
    "three": ("slower", {"speed": 1}),
    "call": ("attention", {"state": "attention"}),
    "mute": ("mute", {"muted": True}),
    "three2": ("confirm", {"state": "active"}),
    "palm": ("greet", {"state": "greeting"}),
    "like": ("happy", {"state": "happy"}),
    "dislike": ("disappointed", {"state": "disappointed"}),
    "peace": ("celebrate", {"state": "celebrating"}),
    "rock": ("dance", {"state": "dancing"}),
}


@pytest.fixture(autouse=True)
def every_command(monkeypatch):
    """The Lab's logic is tested with one gesture per command, whichever subset the app currently uses."""
    real = load_behaviour()
    behaviour = real.model_copy(update={
        "mapping": {**{label: command for label, (command, _) in EXPECTED.items()}, "no_gesture": None},
        "instant_stop": frozenset({"stop"}), "hold_to_repeat": frozenset(), "flicker_ms": 0})
    for module in (lab_metrics, lab_schema, lab_service, command_service, robot_state_service):
        monkeypatch.setattr(module, "load_behaviour", lambda *_: behaviour)


def hand(label: str, score: float = 0.95, side: str = "Right") -> FakeResult:
    status = "uncertain" if score < 0.8 else ("no_gesture" if label == "no_gesture" else "gesture")
    return FakeResult(status, label, score, side)


def prediction(result: FakeResult):
    from app.services.recognition_service import to_prediction

    return to_prediction(result, 0)


def test_there_are_exactly_these_eighteen_commands():
    assert sorted(lab_metrics.command_gestures()) == sorted(EXPECTED)


@pytest.mark.parametrize("label", list(EXPECTED))
def test_gesture_drives_its_action_once_while_held(label):
    command, changes = EXPECTED[label]
    shadow = lab_metrics.ShadowEngine([command])
    issued, after = [], None
    for frame in range(150):  # held for five seconds
        done = shadow.frame([prediction(hand(label))], (frame + 1) * FRAME)
        if done:
            issued.append(done)
            after = shadow.robot.status()
    assert [(c["command"], c["accepted"]) for c in issued] == [(command, True)]
    for name, value in changes.items():
        actual = getattr(after, name)
        assert (actual.x, actual.y) == value if name == "position" else actual == value, name


def test_the_verification_report_passes_for_all_eighteen():
    rows = lab_metrics.verify_mappings()
    assert len(rows) == 18 and all(r["passed"] and r["times_issued"] == 1 for r in rows)


def test_a_raw_controller_repeats_on_flicker_and_the_engine_does_not():
    shadow = lab_metrics.ShadowEngine(["happy"])
    shown = [hand("like") if n % 20 else hand("like", 0.5) for n in range(90)]
    raw = lab_metrics.raw_commands(
        [lab_metrics.frame_command([prediction(r)], shadow.behaviour) for r in shown])
    issued = [shadow.frame([prediction(r)], (n + 1) * FRAME) for n, r in enumerate(shown)]
    assert len(raw) == 5 and len([c for c in issued if c]) == 1


def test_percentiles():
    assert lab_metrics.percentile([], 0.95) is None
    assert lab_metrics.percentile([10, 20, 30, 40, 50], 0.5) == 30
    assert lab_metrics.percentile([10, 20, 30, 40, 50], 0.95) == 48


class Rig:
    def __init__(self, tmp_path):
        self.now = 50.0
        self.lab = LabService(ModelService(FakeRecognizer), tmp_path, clock=lambda: self.now)
        self.lab.model.load()

    def create(self, **changes):
        self.lab.create(GuidedSetup(**{"participant": "P01", "purpose": "development",
                                       "gestures": ["like"], "hands": "Right", "shuffle": False,
                                       **changes}))

    def run(self, *results, seconds: float):
        for _ in range(round(seconds / FRAME)):
            self.now += FRAME
            self.lab.observe(list(results), [prediction(r) for r in results], self.now - 0.040)

    def trial(self, *results, seconds: float = 3.2):
        self.lab.start_trial()
        self.now += 3.0  # countdown
        self.run(*results, seconds=seconds)
        assert self.lab.phase == "confirm"


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_the_plan_covers_both_hands_and_repetitions():
    setup = GuidedSetup(participant="P01", purpose="evaluation", hands="both", repetitions=2,
                        shuffle=True)
    trials = build_trials(setup, seed=1)
    assert len(trials) == 18 * 2 * 2
    assert {(t.expected[0], t.hand, r) for t, r in trials} == {
        (g, side, r) for g in EXPECTED for side in ("Left", "Right") for r in (1, 2)}
    with_extras = build_trials(setup.model_copy(update={"include_reliability": True}), seed=1)
    assert {t.kind for t, _ in with_extras} == {
        "gesture", "quiet", "no_hand", "two", "transition", "observe"}


def test_a_correct_trial_is_hidden_until_confirmed_then_measured(rig, tmp_path):
    rig.create()
    rig.trial(hand("like"))
    state = rig.lab.state()
    assert state["results"] == [] and "verdict" not in json.dumps(state)
    rig.lab.confirm(True, None, "")
    result = rig.lab.state()["results"][0]
    assert result["verdict"] == "correct" and result["predicted"] == "like"
    assert result["command_success"] and [c["command"] for c in result["commands"]] == ["happy"]
    assert 350 <= result["command_latency_ms"] <= 450 and result["stability"] == 1
    assert rig.lab.phase == "finished"
    saved = json.loads(next(tmp_path.glob("session_*.json")).read_text(encoding="utf-8"))
    assert saved["trials"][0]["status"] == "valid" and "landmarks" not in json.dumps(saved)


@pytest.mark.parametrize("shown, verdict", [
    ([hand("peace")], "incorrect"), ([hand("like", 0.5)], "rejected"), ([], "missed")])
def test_failures_are_valid_outcomes(rig, shown, verdict):
    rig.create()
    rig.trial(*shown)
    rig.lab.confirm(True, None, "")
    summary = lab_metrics.summarize(rig.lab.sessions("development"))
    assert summary["gestures"]["trials"] == 1 and summary["gestures"][verdict] == 1
    assert summary["gestures"]["accuracy"] == 0 and summary["stabilized"]["success_rate"] == 0
    assert (summary["stability"] is None) == (verdict == "missed")


def test_only_documented_exclusions_leave_the_totals_and_the_trial_returns(rig):
    rig.create()
    rig.trial(hand("peace"))
    rig.lab.confirm(False, "wrong_gesture_performed", "")
    assert rig.lab.state()["trial"]["title"].startswith("like")
    rig.trial(hand("like"))
    rig.lab.confirm(True, None, "")
    summary = lab_metrics.summarize(rig.lab.sessions("development"))
    assert summary["excluded"] == {"wrong_gesture_performed": 1}
    assert summary["gestures"]["trials"] == 1 and summary["gestures"]["accuracy"] == 1
    assert lab_metrics.summarize(rig.lab.sessions("evaluation"))["valid_trials"] == 0


def test_quiet_trials_give_false_activations_per_minute(rig):
    rig.create(include_reliability=True)
    rig.lab.skip()  # the gesture trial
    assert rig.lab.state()["trial"]["kind"] == "quiet"
    rig.trial(hand("like"), seconds=10.2)  # a gesture where none was asked for
    rig.lab.confirm(True, None, "")
    summary = lab_metrics.summarize(rig.lab.sessions("development"))
    assert summary["no_command_minutes"] == pytest.approx(10 / 60, abs=0.01)
    assert summary["stabilized"]["false_per_minute"] == 6
    assert summary["reliability"][0]["passed"] is False


@pytest.mark.parametrize("pair, issued, verdict", [
    (("like", "like"), ["happy"], "correct"), (("peace", "ok"), [], "passed"),
    (("fist", "palm"), [], "passed")])
def test_two_hand_trials(pair, issued, verdict):
    from gesturecontrol.vision.guided import Trial

    results = [hand(pair[0]), hand(pair[1], side="Left")]
    frames = [lab_metrics.Frame(results, [prediction(r) for r in results], n * FRAME, n * FRAME)
              for n in range(1, 90)]
    measured = lab_metrics.measure_trial(Trial("two", "two", "", pair), frames, 3.0)
    assert [c["command"] for c in measured["commands"]] == issued
    assert measured["verdict"] == verdict and measured["command_success"]


def test_pause_camera_loss_and_end_never_record_a_trial(rig):
    rig.create()
    rig.lab.start_trial()
    rig.run(hand("like"), seconds=4)
    rig.lab.pause()
    rig.run(hand("like"), seconds=5)
    assert rig.lab.phase == "ready" and rig.lab.paused
    rig.lab.resume()
    rig.lab.start_trial()
    rig.lab.interrupted("the camera stopped")
    rig.lab.start_trial()
    rig.now += 20  # no frame at all
    assert rig.lab.state()["phase"] == "ready"
    rig.lab.start_trial()
    rig.lab.end()
    assert rig.lab.session["trials"] == [] and len(rig.lab.session["aborted"]) == 4
    assert lab_metrics.summarize(rig.lab.sessions("development"))["participants"] == 0
    assert not rig.lab.holds_gestures


def test_participants_are_codes_and_exclusions_need_a_reason(tmp_path):
    with make_client() as client:
        client.app.state.services.lab.folder = tmp_path
        body = {"participant": "Jane Doe", "purpose": "development"}
        assert client.post(f"{BASE}/guided", json=body).status_code == 422
        body["participant"] = "P01"
        assert client.post(f"{BASE}/guided", json={**body, "gestures": ["no_gesture"]}).status_code == 422
        assert client.post(f"{BASE}/guided/confirm", json={"performed": False}).status_code == 422
        assert client.post(f"{BASE}/guided", json=body).json()["total"] == 36
        assert client.post(f"{BASE}/guided", json=body).status_code == 409
        # no camera session, so no trial
        assert client.post(f"{BASE}/guided/trial").status_code == 503


def test_a_guided_session_holds_gestures_but_not_the_safety_stop(tmp_path):
    with make_client(ModelService(lambda: FakeRecognizer([hand("one")]))) as client:
        services = client.app.state.services
        services.lab.folder = tmp_path
        client.post(f"{BASE}/guided",
                    json={"participant": "P01", "purpose": "development"})
        for _ in range(60):
            services.recognition.process_hands([object()], 640, 480)
        assert services.robot.status().state == "idle"
        assert "do not drive" in services.recognition.decision.message
        services.recognition.model = ModelService(lambda: FakeRecognizer([hand("stop")]))
        services.recognition.model.load()
        services.robot.perform("dance")
        services.recognition.process_hands([object()], 640, 480)
        assert services.robot.status().state == "stopped"
        client.post(f"{BASE}/guided/end")
        # still stopped: ending a test releases nothing
        assert services.robot.status().state == "stopped"


def test_export_csv_and_json(tmp_path):
    rig = Rig(tmp_path)
    rig.create(conditions={"notes": "=HYPERLINK(1)"})
    rig.trial(hand("like"))
    rig.lab.confirm(True, None, "")
    with make_client() as client:
        client.app.state.services.lab.folder = tmp_path
        response = client.get(f"{BASE}/export?format=csv")
        assert response.headers["content-disposition"].endswith('trials.csv"')
        row = next(csv.DictReader(io.StringIO(response.text)))
        assert row["verdict"] == "correct" and row["participant"] == "P01"
        assert row["notes"].startswith("'=")
        document = client.get(f"{BASE}/export?format=json").json()
        assert document["summary"]["gestures"]["accuracy"] == 1
        assert client.get(f"{BASE}/results?purpose=evaluation").json()["valid_trials"] == 0


def test_dataset_test_runs_real_classification_and_never_names_the_test_set(tmp_path):
    samples = [("like", "a", None), ("peace", "b", None), ("fist", "c", None)]
    records = {"a": "ok", "b": "ok", "c": "not_detected"}

    def process(detector, instance, rows):
        return {"status": records[instance], "inference_ms": 20.0, "handedness": "Right",
                "handedness_score": 0.9, "width": 100, "height": 200,
                "landmarks": np.full((21, 3), 0.5, np.float32).tobytes()}

    with make_client(ModelService(lambda: FakeRecognizer([hand("like")]))) as client:
        services = client.app.state.services
        services.dataset = dataset_service.DatasetService(
            services.model, loader=lambda request: samples,
            detector_factory=lambda: nullcontext(), processor=process)
        assert client.post(f"{BASE}/dataset/run", json={"partition": "test"}).status_code == 422
        assert client.post(f"{BASE}/dataset/run", json={"partition": "validation"}).status_code == 202
        for _ in range(100):
            state = client.get(f"{BASE}/dataset").json()
            if state["status"] != "running":
                break
            time.sleep(0.02)
        assert [r["outcome"] for r in state["rows"]] == ["correct", "incorrect", "missed"]
        assert state["summary"]["accuracy"] == pytest.approx(1 / 3, abs=0.001)
        assert state["rows"][0]["points"][0] == [50.0, 100.0]
        text = client.get(f"{BASE}/export?data=dataset").text
        assert text.splitlines()[1].startswith("dataset_validation,1,like,like")
