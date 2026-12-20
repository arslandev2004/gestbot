"""Plain-language advice when a movement is not recognised. Built from measured movement time, hand visibility and frame rate."""
from types import SimpleNamespace

from app.services.dynamic_shadow import DynamicShadowService, _Last


def service(**fields):
    shadow = DynamicShadowService.__new__(DynamicShadowService)
    shadow.__dict__.update(model_status="loaded", threshold=0.65, _last=None, _live=[], _mv_start=None, _mv_end=None,
                           _mv_ended_at=None, _hint=None, capture_quality=lambda: {"fps": 15.0, "ok": True})
    shadow.__dict__.update(fields)
    return shadow


def frames(found: int, total: int = 20):
    return [(i * 66.0, [object()] if i < found else [], 640, 480) for i in range(total)]


def test_nothing_to_say_without_a_movement():
    assert service().coach(10.0) is None


def test_slow_camera_comes_first():
    shadow = service(capture_quality=lambda: {"fps": 4.0, "ok": False})
    assert shadow.coach(10.0)["code"] == "slow_camera"


def test_hand_lost_during_a_movement():
    shadow = service(_live=frames(5), _mv_start=9.0)
    assert shadow.coach(10.0)["code"] == "hand_lost"


def test_too_fast_and_too_slow_after_the_movement_ends():
    fast = service(_live=frames(20), _mv_end=0.2, _mv_ended_at=8.0)
    assert fast.coach(10.0)["code"] == "too_fast"
    slow = service(_live=frames(20), _mv_end=5.0, _mv_ended_at=8.0)
    assert slow.coach(10.0)["code"] == "too_slow"


def test_unclear_names_the_models_best_guess_and_the_threshold():
    shadow = service(_live=frames(20), _mv_end=1.5, _mv_ended_at=8.0, _hint=("class_03", 0.52, 9.0))
    advice = shadow.coach(10.0)
    assert advice["code"] == "unclear" and "class_03" in advice["message"] and "0.65" in advice["message"]


def test_no_advice_after_a_recognised_gesture_or_when_it_is_old():
    accepted = service(_live=frames(20), _mv_end=0.2, _mv_ended_at=8.0, _last=_Last("accepted", "class_03", 3, 0.9, "x", None, 9.0))
    assert accepted.coach(10.0) is None
    old = service(_live=frames(20), _mv_end=0.2, _mv_ended_at=1.0)
    assert old.coach(10.0) is None
