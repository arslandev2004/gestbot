import json

import numpy as np
import pytest

from gesturecontrol.dynamic_v2 import runner as rn
from gesturecontrol.dynamic_v2 import training as tr


def synthetic(participants=range(1, 7), classes=(1, 2, 3), per=3, candidates=2, seed=0):
    rng = np.random.default_rng(seed)
    X1, X2, y, p, key = [], [], [], [], []
    for pid in participants:
        for c in list(classes) + [0] * candidates:
            for t in range(per if c else 1):
                base = np.full((32, 104), float(c))
                X1.append(base + rng.normal(0, 0.1, base.shape))
                b2 = np.full((32, 144), float(c))
                X2.append(b2 + rng.normal(0, 0.1, b2.shape))
                y.append(c); p.append(pid); key.append(f"k{pid}_{c}_{t}")
    return tr.Data(np.array(X1, np.float32), np.array(X2, np.float32), np.array(y), np.array(p), np.array(key))


def test_outer_unit_never_trains_on_the_held_out_participant_or_candidates():
    data = synthetic()
    r = tr.outer_unit("random_forest", "B", data, 3, folds=2, n_trees=10, combos=rn.RF_FIXED)
    assert set(data.participant[r["test_rows"]]) == {3} and (data.y[r["test_rows"]] > 0).all()
    assert (data.y[r["candidate_rows"]] == 0).all() and set(data.participant[r["candidate_rows"]]) == {3}
    assert r["proba"].shape[0] == len(r["test_rows"]) and len(r["classes"]) == 3
    assert tr.unit_metrics(r)["accuracy"] == 1.0           # the synthetic classes are separable


def test_condition_matrices_have_the_contract_widths():
    data = synthetic()
    rows = np.arange(4)
    assert data.matrix("A", rows).shape == (4, 32 * 104)
    assert data.matrix("B", rows).shape == (4, 32 * 144)
    assert data.matrix("C", rows).shape == (4, 32 * 106) and data.matrix("D", rows).shape == (4, 32 * 141)


def test_fixed_random_forest_skips_the_search_and_ties_prefer_the_simpler_setting():
    data = synthetic()
    rows = np.flatnonzero(data.y > 0)
    X, y, g = data.matrix("A", rows), data.y[rows], data.participant[rows]
    best, table = tr.inner_select("random_forest", X, y, g, 2, 10, rn.RF_FIXED)
    assert best == rn.RF_FIXED[0] and table[0]["folds"] == 0
    best, table = tr.inner_select("svm", X, y, g, 2)       # separable data: all settings tie
    assert best == {"C": 1, "gamma": "scale"} and len(table) == 2


def test_scaler_is_fitted_on_the_rows_it_is_given_only():
    rng = np.random.default_rng(0)
    train = rng.normal(0, 1, (200, 5)).astype(np.float32)
    s = tr.ClipScale().fit(train)
    before = s.clip_.center_.copy()
    s.transform(np.full((3, 5), 1e6, np.float32))
    assert np.allclose(s.clip_.center_, before) and np.isfinite(s.transform(np.full((3, 5), 1e6, np.float32))).all()


def test_threshold_rule_needs_both_ceilings_and_an_accepted_prediction():
    g = np.array([0.9, 0.8, 0.7, 0.6, 0.55, 0.5])
    ok = np.array([1, 1, 1, 1, 0, 0], bool)
    cand = np.array([0.4, 0.3, 0.2, 0.52, 0.1, 0.1] * 4)
    t = tr.select_threshold(g, ok, cand, 0.05, 0.05)
    assert t["qualifies"] and t["wrong_command_rate"] <= 0.05 and t["candidate_false_activation"] <= 0.05
    assert t["coverage"] > 0
    assert not tr.select_threshold(g, np.zeros(6, bool), cand)["qualifies"]
    assert not tr.select_threshold(np.array([0.9]), np.array([True]), np.array([0.95] * 5))["qualifies"]


def test_checkpointed_units_are_skipped_on_resume(tmp_path):
    data = synthetic()
    first = rn.run_unit(tmp_path, "A", "random_forest", 2, data, folds=2, n_trees=10)
    again = rn.run_unit(tmp_path, "A", "random_forest", 2, data, folds=2, n_trees=10)
    assert first[3] == "done" and again[3] == "skipped"
    u = rn.load_units(tmp_path, "A", "random_forest", [2])[0]
    assert u["held_out"] == 2 and u["params"] == rn.RF_FIXED[0]
    with pytest.raises(FileNotFoundError):
        rn.load_units(tmp_path, "A", "random_forest", [2, 5])


def test_selection_rule_prefers_fewer_columns_within_one_se():
    s = {"A_svm": {"mean_macro_f1": 0.80, "se_macro_f1": 0.03, "columns": 104, "latency_ms": 5.0},
         "B_svm": {"mean_macro_f1": 0.82, "se_macro_f1": 0.03, "columns": 144, "latency_ms": 4.0},
         "B_mlp": {"mean_macro_f1": 0.70, "se_macro_f1": 0.03, "columns": 144, "latency_ms": 1.0}}
    r = rn.select_cell(s)
    assert r["best_by_mean"] == "B_svm" and r["selected"] == "A_svm" and "B_mlp" not in r["eligible"]
    s["A_svm"]["mean_macro_f1"] = 0.70
    assert rn.select_cell(s)["selected"] == "B_svm"


def test_sealed_and_test_subsets_cannot_be_loaded(tmp_path):
    with pytest.raises(ValueError):
        tr.load_subset(tmp_path, "test", tmp_path)
    assert tr.run_plan_hash({"scope_version": "x"}, {"a": 1}) != tr.run_plan_hash({"scope_version": "x"}, {"a": 2})
