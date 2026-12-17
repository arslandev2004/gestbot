"""MLP classifier on the E8 inputs, with early stopping that respects participants.

The saved model is a plain scikit-learn Pipeline (StandardScaler, MLPClassifier), so
experiments.load_candidate loads it like any other candidate.

scikit-learn's own early_stopping picks its hold-out rows at random, which would put
one participant on both sides. Here whole recording groups are held out of the
training rows to choose the number of epochs, and the network is then fitted again
from the start on all the training rows for that many epochs.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import log_loss
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from gesturecontrol.models.random_forest import ModelError

ALLOWED = {"hidden_layer_sizes", "alpha", "learning_rate_init", "batch_size"}


def estimator(params: dict, seed: int) -> MLPClassifier:
    """The unfitted network: ReLU layers, softmax output, Adam."""
    unknown = set(params) - ALLOWED
    if unknown:
        raise ModelError(f"mlp: unknown parameters {sorted(unknown)}")
    values = dict(params)
    if "hidden_layer_sizes" in values:
        values["hidden_layer_sizes"] = tuple(values["hidden_layer_sizes"])
    return MLPClassifier(activation="relu", solver="adam", shuffle=True,
                         random_state=seed, **values)


def holdout(groups: np.ndarray, fraction: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """(fit rows, held-out rows); a recording group is never on both sides."""
    splitter = GroupShuffleSplit(n_splits=1, test_size=fraction, random_state=seed)
    return next(splitter.split(np.zeros(len(groups)), groups=groups))


def find_epochs(params: dict, X, y, groups, seed: int, stopping: dict) -> dict:
    """Train on part of the training groups until the loss on the others stops falling."""
    fit, held = holdout(groups, stopping["holdout_fraction"], seed)
    classes = np.unique(y)
    if set(y[fit]) != set(classes):
        raise ModelError("The fitting rows miss a class; use a smaller holdout")
    scaler = StandardScaler().fit(X[fit])
    fit_X, held_X = scaler.transform(X[fit]), scaler.transform(X[held])
    model = estimator(params, seed)
    best, best_epoch, losses = np.inf, 0, []
    for epoch in range(1, stopping["max_epochs"] + 1):
        model.partial_fit(fit_X, y[fit], classes=classes)
        loss = float(log_loss(y[held], model.predict_proba(held_X), labels=classes))
        losses.append(loss)
        if loss < best - stopping["min_delta"]:
            best, best_epoch = loss, epoch
        elif epoch - best_epoch >= stopping["patience"]:
            break
    return {"best_epoch": best_epoch, "epochs_run": len(losses), "best_holdout_log_loss": best,
            "holdout_rows": int(len(held)), "holdout_groups": int(len(set(groups[held]))),
            "holdout_log_loss": losses}


def train_epochs(params: dict, X, y, epochs: int, seed: int) -> Pipeline:
    """Scaler and network fitted on all the given rows for a fixed number of epochs."""
    scaler = StandardScaler().fit(X)
    scaled, classes = scaler.transform(X), np.unique(y)
    model = estimator(params, seed)
    for _ in range(epochs):
        model.partial_fit(scaled, y, classes=classes)
    return Pipeline([("scale", scaler), ("model", model)])


def fit(params: dict, X, y, groups, seed: int, stopping: dict) -> tuple[Pipeline, dict]:
    """The whole training procedure: choose the epochs, then refit on every row."""
    info = find_epochs(params, X, y, groups, seed, stopping)
    return train_epochs(params, X, y, info["best_epoch"], seed), info


def out_of_fold(params: dict, X, y, groups, seed: int, stopping: dict,
                n_splits: int) -> tuple[np.ndarray, list[int]]:
    """Scores for every training row from a network that never saw its group."""
    classes = np.unique(y)
    scores, epochs = np.zeros((len(y), len(classes))), []
    splitter = GroupKFold(n_splits=n_splits)
    for train, test in splitter.split(np.zeros(len(groups)), groups=groups):
        model, info = fit(params, X[train], y[train], groups[train], seed, stopping)
        if list(model.classes_) != list(classes):
            raise ModelError("A fold is missing a class; use fewer folds")
        scores[test] = model.predict_proba(X[test])
        epochs.append(info["best_epoch"])
    return scores, epochs


def parameter_count(model: Pipeline) -> int:
    network = model.named_steps["model"]
    return int(sum(w.size for w in network.coefs_) + sum(b.size for b in network.intercepts_))
