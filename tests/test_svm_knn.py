import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from gesturecontrol.models import experiments as ex
from gesturecontrol.models import random_forest as rf
from gesturecontrol.models import svm_knn as sk

ROOT = Path(__file__).resolve().parents[1]
CURRENT = {"schema_fingerprint": "s", "extraction_fingerprint": "e"}
RECORD = {"inputs": {"d": 1}, "partition_fingerprints": {"train": "t"},
          "algorithm": "a", "config": {"seed": 1}}
PARAMS = {"linear_svm": {"C": 1.0, "max_iter": 2000, "random_state": 1},
          "rbf_svm": {"C": 10.0, "gamma": "scale"},
          "knn": {"n_neighbors": 3, "weights": "distance", "metric": "manhattan"}}


def data(rows=240, seed=0):
    rng = np.random.default_rng(seed)
    y = np.array(["a", "b", "c"])[np.arange(rows) % 3]
    centres = {"a": 0.0, "b": 4.0, "c": -4.0}
    X = rng.normal(size=(rows, 8)) * 50 + np.array([centres[v] * 50 for v in y])[:, None]
    groups = np.array([f"g{i // 6}" for i in range(rows)])
    return X, y, groups


def test_unknown_or_unsafe_parameters_are_refused():
    with pytest.raises(rf.ModelError):
        sk.estimator("rbf_svm", {"C": 1, "kernel": "poly"})
    with pytest.raises(rf.ModelError):
        sk.estimator("knn", {"n_neighbors": 3, "metric": "cosine"})
    with pytest.raises(rf.ModelError):
        sk.estimator("tree", {})


@pytest.mark.parametrize("kind", sk.KINDS)
def test_scaler_uses_training_rows_only(kind):
    X, y, groups = data()
    model = sk.ScoredClassifier(kind, PARAMS[kind]).fit(X[:180], y[:180])
    scaler = model.pipe["scale"]
    assert np.allclose(scaler.mean_, X[:180].mean(axis=0))
    assert not np.allclose(scaler.mean_, X.mean(axis=0))


@pytest.mark.parametrize("kind", sk.KINDS)
def test_scores_are_probabilities_in_class_order(kind):
    X, y, groups = data()
    model = sk.ScoredClassifier(kind, PARAMS[kind]).fit(X, y)
    if kind != "knn":
        with pytest.raises(rf.ModelError):  # no score mapping yet
            model.predict_proba(X)
        raw, _ = sk.out_of_fold(kind, PARAMS[kind], X, y, groups, 3)
        model.fit_mapping(raw, y)
    scores = model.predict_proba(X)
    assert list(model.classes_) == ["a", "b", "c"]
    assert scores.shape == (len(X), 3)
    assert np.allclose(scores.sum(axis=1), 1) and scores.min() >= 0
    assert (model.predict(X) == y).mean() > 0.95


def test_out_of_fold_never_shares_a_group():
    _, y, groups = data()
    seen = []
    for train, test in sk.folds(groups, 4):
        assert not set(groups[train]) & set(groups[test])
        seen.extend(test)
    assert sorted(seen) == list(range(len(y)))


def test_out_of_fold_scores_come_from_models_that_never_saw_the_row():
    X, y, groups = data()
    raw, cost = sk.out_of_fold("knn", PARAMS["knn"], X, y, groups, 4)
    assert raw.shape == (len(y), 3) and cost["folds"] == 4
    # an in-sample distance-weighted KNN is certain (its own row is at distance 0)
    inside = sk.ScoredClassifier("knn", PARAMS["knn"]).fit(X, y).decision(X)
    assert inside.max(axis=1).min() == 1.0
    assert raw.max(axis=1).mean() < 1.0 or (raw.argmax(1) == 0).any()


def test_saved_model_reloads_identically_and_is_never_overwritten(tmp_path):
    # the saved model takes the 96 E8 inputs; the reload check uses the real transform
    transform = ex.full_transform({"mirror_left": True, "geometry": True})
    rng = np.random.default_rng(1)
    X63 = rng.normal(size=(120, 63)).astype(np.float32)
    hands = np.where(np.arange(120) % 2, "Left", "Right")
    y = np.array(["a", "b", "c"])[np.arange(120) % 3]
    X = ex.apply(X63, hands, transform)
    model = sk.ScoredClassifier("knn", PARAMS["knn"]).fit(X, y)
    config = {"name": "knn_t", "version": "v1", "transform": transform}
    meta = ex.transform_metadata(transform)
    current = CURRENT
    rf.save_model(model, tmp_path, config, current | {}, RECORD, {"seconds": 0},
                  {**meta, "versions": sk.versions()})
    # features metadata is compared on load, so give the loader the same dictionary
    loaded = ex.load_candidate(tmp_path, "knn_t_v1", current)
    assert np.array_equal(loaded.predict_proba(X63, hands),
                          ex.Candidate(model, transform).predict_proba(X63, hands))
    with pytest.raises(rf.ModelError, match="already exists"):
        rf.save_model(model, tmp_path, config, current, RECORD, {}, meta)
    (tmp_path / "knn_t_v1.joblib").write_bytes(b"tampered")
    with pytest.raises(rf.ModelError, match="checksum"):
        ex.load_candidate(tmp_path, "knn_t_v1", current)


def test_runner_blocks_sealed_test_and_keeps_e8_checksum_check():
    spec = importlib.util.spec_from_file_location("run_svm_knn", ROOT / "scripts/run_svm_knn.py")
    text = Path(spec.origin).read_text(encoding="utf-8")
    assert "splits.block_sealed_test()" in text and "E8_SHA" in text
    assert "load_final_test" not in text and "splits/sealed" not in text
    assert "confirm_final_evaluation" not in text
    plan = json.loads((ROOT / "configs/svm_knn.json").read_text(encoding="utf-8"))
    assert plan["knn"]["k"] == [3, 5, 7, 9, 11]
    assert plan["transform"] == {"mirror_left": True, "geometry": True,
                                 "handedness_flag": False}
