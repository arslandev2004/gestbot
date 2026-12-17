import json
from pathlib import Path

import numpy as np
import pytest

from gesturecontrol.models import experiments as ex
from gesturecontrol.models import mlp
from gesturecontrol.models import random_forest as rf
from gesturecontrol.models import svm_knn as sk

ROOT = Path(__file__).resolve().parents[1]
RECORD = {"inputs": {"d": 1}, "partition_fingerprints": {"train": "t"},
          "algorithm": "a", "config": {"seed": 1}}
CURRENT = {"schema_fingerprint": "s", "extraction_fingerprint": "e"}
PARAMS = {"hidden_layer_sizes": [16], "alpha": 1e-3, "learning_rate_init": 0.01, "batch_size": 32}
STOPPING = {"holdout_fraction": 0.2, "max_epochs": 80, "patience": 5, "min_delta": 1e-4}


def data(rows=360, seed=0):
    rng = np.random.default_rng(seed)
    y = np.array(["a", "b", "c"])[np.arange(rows) % 3]
    centres = {"a": 0.0, "b": 2.0, "c": -2.0}
    X = rng.normal(size=(rows, 8)) * 50 + np.array([centres[v] * 50 for v in y])[:, None]
    groups = np.array([f"g{i // 6}" for i in range(rows)])
    return X, y, groups


def test_unknown_parameters_are_refused():
    with pytest.raises(rf.ModelError):
        mlp.estimator({"early_stopping": True}, 42)  # the leaking built-in option


def test_holdout_never_splits_a_group():
    _, _, groups = data()
    fit, held = mlp.holdout(groups, 0.2, 42)
    assert not set(groups[fit]) & set(groups[held])
    assert sorted([*fit, *held]) == list(range(len(groups)))


def test_early_stopping_scales_on_fit_rows_then_refits_on_all_rows():
    X, y, groups = data()
    model, info = mlp.fit(PARAMS, X, y, groups, 42, STOPPING)
    assert 1 <= info["best_epoch"] <= info["epochs_run"] <= STOPPING["max_epochs"]
    assert info["epochs_run"] - info["best_epoch"] <= STOPPING["patience"]
    assert model["model"].t_ == info["best_epoch"] * len(y)  # samples seen: every row, each epoch
    assert np.allclose(model["scale"].mean_, X.mean(axis=0))


def test_training_is_reproducible_and_scores_are_probabilities():
    X, y, groups = data()
    first, _ = mlp.fit(PARAMS, X, y, groups, 42, STOPPING)
    second, _ = mlp.fit(PARAMS, X, y, groups, 42, STOPPING)
    scores = first.predict_proba(X)
    assert np.array_equal(scores, second.predict_proba(X))
    assert list(first.classes_) == ["a", "b", "c"]
    assert np.allclose(scores.sum(axis=1), 1) and scores.min() >= 0
    assert (first.predict(X) == y).mean() > 0.9
    assert mlp.parameter_count(first) == (8 + 1) * 16 + (16 + 1) * 3


def test_out_of_fold_scores_cover_every_row():
    X, y, groups = data()
    scores, epochs = mlp.out_of_fold(PARAMS, X, y, groups, 42, STOPPING, 3)
    assert scores.shape == (len(y), 3) and len(epochs) == 3
    assert np.allclose(scores.sum(axis=1), 1)


def test_saved_model_reloads_through_the_classifier_interface(tmp_path):
    transform = ex.full_transform({"mirror_left": True, "geometry": True})
    rng = np.random.default_rng(1)
    X63 = rng.normal(size=(180, 63)).astype(np.float32)
    hands = np.where(np.arange(180) % 2, "Left", "Right")
    y = np.array(["a", "b", "c"])[np.arange(180) % 3]
    X = ex.apply(X63, hands, transform)
    model = mlp.train_epochs(PARAMS, X, y, 3, 42)
    meta = {**ex.transform_metadata(transform), "versions": sk.versions()}
    config = {"name": "mlp_t", "version": "v1", "transform": transform}
    rf.save_model(model, tmp_path, config, CURRENT, RECORD, {"epochs": 3}, meta)
    loaded = ex.load_candidate(tmp_path, "mlp_t_v1", CURRENT)
    assert np.array_equal(loaded.predict_proba(X63, hands),
                          ex.Candidate(model, transform).predict_proba(X63, hands))
    with pytest.raises(rf.ModelError, match="already exists"):
        rf.save_model(model, tmp_path, config, CURRENT, RECORD, {}, meta)
    (tmp_path / "mlp_t_v1.joblib").write_bytes(b"tampered")
    with pytest.raises(rf.ModelError, match="checksum"):
        ex.load_candidate(tmp_path, "mlp_t_v1", CURRENT)


def test_runners_block_the_sealed_test_and_the_search_never_reads_validation():
    search = (ROOT / "scripts/train_mlp.py").read_text(encoding="utf-8")
    compare = (ROOT / "scripts/compare_models.py").read_text(encoding="utf-8")
    for text in (search, compare):
        assert "splits.block_sealed_test()" in text
        assert "load_final_test" not in text and "confirm_final_evaluation" not in text
    assert 'Partition("validation"' not in search
    plan = json.loads((ROOT / "configs/mlp.json").read_text(encoding="utf-8"))
    assert plan["transform"] == json.loads(
        (ROOT / "configs/svm_knn.json").read_text(encoding="utf-8"))["transform"]
