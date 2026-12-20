"""The scoring of the guided live test, with made-up events (the real test needs a person)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("guided", Path(__file__).resolve().parents[2] / "scripts" / "guided_live_test.py")
guided = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guided)


def pred(label, status="recognized", score=0.9):
    return {"type": "recognition.prediction", "payload": {"predictions": [{"label": label, "status": status, "score": score}]}}


def test_static_correct_wrong_and_rejected() -> None:
    assert guided.judge_static([pred("fist"), pred("fist")], "fist")["outcome"] == "correct"
    wrong = guided.judge_static([pred("palm"), pred("palm")], "fist")
    assert wrong["outcome"] == "wrong" and wrong["reported"] == "palm"
    assert guided.judge_static([pred(None, "no_hand")], "fist")["outcome"] == "rejected"


def dyn(seq, state, label, conf=0.8):
    return {"payload": {"result_seq": seq, "state": state, "label": label, "confidence": conf}}


def test_dynamic_counts_each_result_once() -> None:
    result = guided.judge_dynamic([dyn(1, "accepted", "class_12"), dyn(1, "accepted", "class_12"),
                                   dyn(2, "low_confidence", None)], "class_12")
    assert result["outcome"] == "correct" and result["rejected_events"] == 1


def test_asl_reads_each_segment_once() -> None:
    event = lambda n, status, word: {"payload": {"segments": n, "last": {"status": status, "id": word, "confidence": 0.8, "latency_ms": 70}}}
    result = guided.judge_asl([event(1, "accepted", "yes"), event(1, "accepted", "yes"), event(2, "rejected", "no")], "yes")
    assert result["outcome"] == "correct" and result["result_latency_ms"] == 70 and result["rejected_events"] == 1


def test_only_properly_performed_attempts_count_towards_accuracy() -> None:
    rows = [{"phase": "static", "performed_ok": "yes", "outcome": "correct"},
            {"phase": "static", "performed_ok": "yes", "outcome": "wrong"},
            {"phase": "static", "performed_ok": "no", "outcome": "rejected"}]
    summary = guided.summarise(rows)["static"]
    assert summary["attempts_counted"] == 2 and summary["accuracy"] == 0.5 and summary["excluded_bad_performance"] == 1
