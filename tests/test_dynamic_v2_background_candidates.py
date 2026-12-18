from pathlib import Path

import pytest

from gesturecontrol.dynamic_v2 import background as bg

MANIFEST = Path(__file__).resolve().parents[1] / "artifacts/results/dynamic_background/dhg_candidates_manifest.csv"


def candidate():
    return bg.NegativeExample("c01_u02_t1_f15-45", "dhg_outside_annotation", "2", "train",
                              "outside_annotation_unclassified", 500, 1500, video_key="c01_u02_t1",
                              how_identified="rule", evidence="before the gesture", limitations="not verified")


def test_candidates_start_unverified_and_only_a_named_review_changes_that():
    c = candidate()
    assert c.confirmation == "rule_only" and not bg.validate(c)
    r = bg.apply_review(c, "reviewed", "R1", "hand resting")
    assert r.confirmation == "reviewed" and "R1" in r.evidence and r.limitations == c.limitations
    assert bg.apply_review(c, "rejected", "R1").confirmation == "rejected"
    with pytest.raises(bg.BackgroundError):
        bg.apply_review(c, "genuine", "R1")
    with pytest.raises(bg.BackgroundError):
        bg.apply_review(c, "reviewed", "")
    with pytest.raises(bg.BackgroundError):
        bg.apply_review(r, "rejected", "R2")           # a decision is not silently reversed


@pytest.mark.skipif(not MANIFEST.exists(), reason="candidate manifest not generated")
def test_generated_manifest_is_all_unverified_and_never_test():
    items = bg.read_manifest(MANIFEST)
    assert len(items) == 544 and not bg.validate_manifest(items)
    assert {e.confirmation for e in items} == {"rule_only"}
    assert {e.subset for e in items} <= {"train", "validation"}
    assert all(e.limitations and e.how_identified for e in items)
