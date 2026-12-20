"""ASL context: catalogue, segmenter and service with a stand-in worker (no camera, no model, no sandbox)."""

import time

import numpy as np

from app.api.websocket.manager import EventManager
from app.services.asl_service import AslService
from gesturecontrol.asl import core
from gesturecontrol.asl.segmenter import Segmenter


def test_status_is_off_by_default_and_not_ieee(client) -> None:
    body = client.get("/api/v1/asl/status").json()
    assert body["enabled"] is False and body["is_ieee_dataset"] is False
    assert body["live_accuracy_measured"] is False
    assert body["runtime"]["state"] == "off" and body["runtime"]["hand_gestures_paused"] is False


def test_activate_and_deactivate_toggle_the_context(client) -> None:
    assert client.post("/api/v1/asl/activate").json()["active"] is True
    assert client.get("/api/v1/asl/status").json()["runtime"]["hand_gestures_paused"] is True
    assert client.post("/api/v1/asl/deactivate").json()["active"] is False


def feed(segmenter: Segmenter, pattern: list[int], step: float = 33.0):
    out, now = [], 0.0
    for hands in pattern:
        now += step
        if (segment := segmenter.update(now, hands)) is not None:
            out.append(segment)
    return out


def test_segmenter_ends_a_sign_after_the_hands_leave() -> None:
    (segment,) = feed(Segmenter(), [0] * 5 + [1] * 30 + [0] * 25)
    assert segment.reason == "ended" and segment.hand_frames >= 30


def test_segmenter_rejects_a_brief_flicker() -> None:
    (segment,) = feed(Segmenter(), [1] * 3 + [0] * 25)
    assert segment.reason == "too_short"


def test_segmenter_cuts_a_sign_that_never_ends() -> None:
    (segment, *_rest) = feed(Segmenter(), [1] * 200)
    assert segment.reason == "max_length" and segment.duration_ms <= 4100


def test_frame_filter_drops_empty_frames() -> None:
    empty = np.full((core.ROWS, 3), np.nan, np.float32)
    full = empty.copy()
    full[core.LHAND] = 0.5
    assert core.usable([empty, empty, empty]) is None
    assert core.usable([empty, full, full, full]).shape == (3, core.ROWS, 3)
    assert core.hands_visible(full) == 1


class StubWorker:
    def __init__(self, top):
        self.top, self.closed = top, False

    def frame(self, image, ts=0.0):
        return {"ms": 12.0, "hands": self.hands, "usable": True}

    def predict(self, frames, dump=False):
        return {"top": self.top, "ms": 60.0, "frames": frames}

    def close(self):
        self.closed = True


def run_sign(service: AslService, worker: StubWorker) -> None:
    now = 0.0
    for hands in [1] * 30 + [0] * 25:
        worker.hands = hands
        now += 33.0
        service.process(None, now)


def ready(service: AslService) -> None:
    """The worker starts in the background (the camera keeps going meanwhile): the first frame only begins that."""
    assert service.process(None, 0.0) is None
    for _ in range(200):
        if service.state in ("ready", "error"):
            return
        time.sleep(0.01)


def make(top):
    worker = StubWorker(top)
    worker.hands = 0
    service = AslService(EventManager(8, 2, 1.0), factory=lambda: worker)
    service.activate()
    ready(service)
    return service, worker


def test_confident_word_is_accepted_and_counted() -> None:
    service, worker = make([("hello", 0.9), ("bye", 0.05)])
    run_sign(service, worker)
    assert service.last["status"] == "accepted" and service.last["id"] == "hello"
    assert service.status()["accepted"] == 1 and service.status()["inference_ms"] == 60.0


def test_unsure_word_is_rejected_not_forced() -> None:
    service, worker = make([("hello", 0.3), ("bye", 0.2)])
    run_sign(service, worker)
    assert service.last["status"] == "rejected" and service.last["reason"] == "low_confidence"
    assert service.status()["rejected_low_confidence"] == 1


def test_a_failing_worker_turns_asl_off_with_a_message() -> None:
    def broken():
        raise RuntimeError("sandbox refused")
    service = AslService(EventManager(8, 2, 1.0), factory=broken)
    service.activate()
    ready(service)
    status = service.status()
    assert status["state"] == "error" and status["active"] is False and "sandbox refused" in status["error"]


def test_release_ends_the_worker() -> None:
    service, worker = make([("hello", 0.9)])
    service.release()
    assert worker.closed


def test_stop_still_works_and_is_not_changed_while_asl_is_on(client) -> None:
    client.post("/api/v1/asl/activate")
    assert client.post("/api/v1/robot/stop").json()["state"] == "stopped"
    assert client.get("/api/v1/robot/state").json()["state"] == "stopped"
    assert client.post("/api/v1/robot/resume").json()["state"] == "idle"  # Resume is still required and still works


def test_asl_never_issues_a_robot_command() -> None:
    service, worker = make([("go", 0.99)])
    before = len(service.events.clients) if hasattr(service.events, "clients") else 0
    run_sign(service, worker)
    assert service.last["status"] == "accepted"
    assert not hasattr(service, "commands") and not hasattr(service, "robot")  # no path from a sign to the robot
    assert before == (len(service.events.clients) if hasattr(service.events, "clients") else 0)
