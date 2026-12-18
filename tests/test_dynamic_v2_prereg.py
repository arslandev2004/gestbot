import json
from pathlib import Path

from gesturecontrol.dynamic_v2 import experiment as ex

CFG = json.loads((Path(__file__).resolve().parents[1] / "configs" / "dynamic_models.json").read_text(encoding="utf-8"))


def test_preregistration_matches_the_experiment_plan():
    assert CFG["plan_hash"] == ex.plan()["plan_hash"]          # drift in code changes the hash
    assert CFG["models"] == json.loads(json.dumps(ex.MODELS))
    assert set(CFG["conditions"]) == {"A", "B", "C", "D"}
    assert [CFG["conditions"][k]["columns"] for k in "ABCD"] == [104, 144, 106, 141]
    assert CFG["metrics"] == list(ex.METRICS)


def test_preregistration_sets_no_target_and_one_validation_look():
    assert CFG["evaluation"]["validation_looks_allowed"] == 1
    assert "no accuracy or F1 target" in CFG["model_selection"]["no_numeric_acceptance_target"]
    assert "once" in " ".join(CFG["sealed_test_protocol"]).lower()
    assert CFG["data"]["background_status"].startswith("all 544 windows are unverified")


def test_threshold_ceilings_are_dated_numeric_and_recorded_before_results():
    note = CFG["decision_note"]
    assert note["date"] == "2026-12-18"
    assert note["threshold_ceilings"]["R2_background_false_activation_rate_max"] == 0.05
    assert note["threshold_ceilings"]["R3_wrong_command_rate_max"] == 0.05
    assert note["primary_rule"].startswith("R2 then R3")
    assert CFG["approvals"]["training"].startswith("NOT authorized")


def test_validation_comparison_restrictions_documented():
    rules = " ".join(CFG["evaluation"]["validation_comparison_restrictions"]).lower()
    for phrase in ("exactly one look", "all 12 cells", "no re-tuning", "deviation", "sealed test"):
        assert phrase in rules
