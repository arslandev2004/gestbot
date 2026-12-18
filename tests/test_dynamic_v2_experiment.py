import csv
import json

import numpy as np
import pytest

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic_v2 import background as bg
from gesturecontrol.dynamic_v2 import experiment as ex
from gesturecontrol.dynamic_v2 import readiness as rd
from gesturecontrol.dynamic_v2 import reporting as rp
from gesturecontrol.dynamic_v2 import schema as sc

CONFIG = ds.load_config()


def test_every_schema_check_passes():
    failed = [c for c in rd.schema_checks() if not c.ok]
    assert not failed, failed


def test_conditions_are_identical_except_columns():
    c = ex.conditions()
    assert [x.width for x in c.values()] == [104, 144, 106, 141]
    assert c["A"].schema_version == "dyn-v1" and {c[k].schema_version for k in "BCD"} == {"dyn-v2"}
    assert c["B"].flat_width == 32 * 144
    p = ex.plan()
    assert p["cells"] == [f"{k}/{m}" for k in "ABCD" for m in ex.MODELS] and len(p["cells"]) == 12
    assert p["sealed_test"].startswith("not used") and p["extras_as_inputs"] is False
    assert p["labels"] == list(range(28))


def test_model_feature_compatibility_is_enforced():
    c = ex.conditions()
    meta = {k: c["C"].contract()[k] for k in ("schema_version", "source_hash", "steps", "names_hash", "width", "labels")}
    ex.check_model_compatible(meta, c["C"])
    for other in "ABD":
        with pytest.raises(ex.IncompatibleError):
            ex.check_model_compatible(meta, c[other])
    with pytest.raises(ex.IncompatibleError):
        ex.check_model_compatible({**meta, "labels": list(range(27))}, c["C"])


def test_hashes_follow_content():
    assert ex.plan()["plan_hash"] == ex.plan()["plan_hash"]
    assert ex.v1_schema_hash() != sc.schema_hash()


def rows(participants=range(1, 22), classes=range(1, 28), duration=2.0, share=1.0):
    split = ds.split_participants(CONFIG)
    owner = {p: s for s, ps in split.items() for p in ps}
    return [{"gesture": g, "participant": p, "subset": owner[p], "duration_s": duration, "detected_share": share}
            for g in classes for p in participants]


def test_class_coverage_and_separation():
    assert rd.class_coverage(rows())["complete"]
    assert rd.class_coverage(rows(classes=range(1, 18)))["classes_missing"] == list(range(18, 28))
    assert rd.participant_separation(rows(), CONFIG)["ok"]
    bad = rows()
    bad[0] = {**bad[0], "subset": "test" if bad[0]["subset"] != "test" else "train"}
    assert not rd.participant_separation(bad, CONFIG)["ok"]


def test_imbalance_duration_missing():
    assert rd.imbalance([1, 1, 1, 2])["ratio_max_min"] == 3
    assert rd.imbalance([])["classes"] == 0
    d = rd.duration_summary(rows(duration=0.9))
    assert d["share_under_32_frames_1.03s"] == 1.0
    m = rd.missing_hand(rows(share=0.7))
    assert m["videos_below_min_share"] == len(rows())


def test_background_provenance_summary():
    assert rd.background_provenance([])["examples"] == 0
    ex1 = bg.NegativeExample("a", "consented_recording", "bg_p01", "train", "idle_hand", 0, 1000,
                             how_identified="r", limitations="l", consent_ref="c")
    s = rd.background_provenance([ex1])
    assert s["valid"] and s["share_reviewed"] == 0 and s["test_examples"] == 0
    bad = bg.NegativeExample("b", "consented_recording", "bg_p01", "test", "idle_hand", 0, 1000,
                             how_identified="r", limitations="l", consent_ref="c")
    assert not rd.background_provenance([bad])["valid"]


# ---------------------------------------------------------------- reporting (synthetic inputs, test-only)

def write_run(folder, plan_hash=None, scores=None):
    folder.mkdir(exist_ok=True)
    (folder / "run.json").write_text(json.dumps({"plan_hash": plan_hash or ex.plan()["plan_hash"]}))
    rng = np.random.default_rng(0)
    with (folder / "fold_metrics.csv").open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(rp.FOLD_COLUMNS)
        for c, bump in zip("ABCD", (0.0, 0.1, 0.05, 0.09)):
            for m in ex.MODELS:
                for p in range(1, 9):
                    f1 = 0.5 + bump + rng.normal(0, 0.01) + 0.01 * p / 8
                    w.writerow([c, m, p, 81, f1, f1, f1, 5.0, ""])


def test_reporter_refuses_wrong_or_missing_inputs(tmp_path):
    with pytest.raises(rp.ResultsError):
        rp.load_folds(tmp_path)
    write_run(tmp_path / "bad", plan_hash="0" * 16)
    with pytest.raises(rp.ResultsError):
        rp.load_folds(tmp_path / "bad")


def test_reporter_tables_and_plots_from_given_numbers(tmp_path):
    write_run(tmp_path / "r")
    folds = rp.load_folds(tmp_path / "r")
    table = rp.summary_table(folds)
    assert len(table) == 12 and all(t["folds"] == 8 for t in table)
    paired = rp.paired_table(folds)
    assert len(paired) == 9
    b_a = next(p for p in paired if p["comparison"] == "primary" and p["model"] == "svm")
    assert b_a["mean_difference"] == pytest.approx(0.1, abs=0.02) and b_a["ci_excludes_zero"]
    rp.write_csv(tmp_path / "summary.csv", table)
    with pytest.raises(FileExistsError):
        rp.write_csv(tmp_path / "summary.csv", table)
    assert rp.markdown(table).startswith("| condition")
    rp.plot_summary(folds, tmp_path / "s.png")
    rp.plot_differences(paired, tmp_path / "d.png")
    assert (tmp_path / "s.png").stat().st_size > 1000


def test_missing_cells_are_reported_missing_not_filled(tmp_path):
    write_run(tmp_path / "r")
    folds = [r for r in rp.load_folds(tmp_path / "r") if r["condition"] != "D"]
    t = [x for x in rp.summary_table(folds) if x["condition"] == "D"]
    assert all(x["folds"] == 0 and np.isnan(x["mean"]) for x in t)
