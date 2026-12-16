"""SVM and KNN classifiers on the E8 inputs: scaling, scores and out-of-fold estimates.

Every classifier is a StandardScaler followed by an estimator, fitted on the
training partition only. A ScoredClassifier adds the one thing the application
needs from any model: a score per class in [0, 1] that can be compared with a
rejection threshold. For KNN the score is the (weighted) share of the k
neighbours that voted for a class. For an SVM it is a softmax-style mapping of
its decision values, fitted on out-of-fold training predictions that never
share a recording group with the rows they score. Saving and loading reuse the
Random Forest rules: never overwrite, checksum and library versions checked
before unpickling (see random_forest.load_model).
"""

from __future__ import annotations

import time

import numpy as np
import scipy
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, LinearSVC

from gesturecontrol.models.random_forest import ModelError

KINDS = ("linear_svm", "rbf_svm", "knn")


def estimator(kind: str, params: dict):
    """The unfitted estimator. Parameters are validated here, once."""
    if kind == "linear_svm":
        allowed = {"C", "max_iter", "tol", "random_state"}
    elif kind == "rbf_svm":
        allowed = {"C", "gamma", "cache_size", "tol", "random_state"}
    elif kind == "knn":
        allowed = {"n_neighbors", "weights", "metric"}
    else:
        raise ModelError(f"Unknown model kind: {kind}")
    unknown = set(params) - allowed
    if unknown:
        raise ModelError(f"{kind}: unknown parameters {sorted(unknown)}")
    if kind == "linear_svm":
        return LinearSVC(dual="auto", **params)
    if kind == "rbf_svm":
        return SVC(kernel="rbf", decision_function_shape="ovr", **params)
    if params.get("weights", "uniform") not in ("uniform", "distance") \
            or params.get("metric", "euclidean") not in ("euclidean", "manhattan"):
        raise ModelError("KNN weights are uniform|distance and metric euclidean|manhattan")
    return KNeighborsClassifier(algorithm="brute", **params)


def pipeline(kind: str, params: dict) -> Pipeline:
    return Pipeline([("scale", StandardScaler()), ("model", estimator(kind, params))])


class ScoredClassifier:
    """Scaler + estimator + optional score mapping, with predict_proba like the forest."""

    def __init__(self, kind: str, params: dict):
        self.kind, self.params = kind, dict(params)
        self.pipe = pipeline(kind, params)
        self.mapping = None  # SVM only: decision values -> scores

    @property
    def classes_(self):
        return self.pipe.classes_

    @property
    def n_features_in_(self):
        return self.pipe.n_features_in_

    def fit(self, X, y):
        self.pipe.fit(X, y)
        return self

    def decision(self, X) -> np.ndarray:
        """Raw per-class values: SVM decision values, or KNN neighbour vote shares."""
        if self.kind == "knn":
            return self.pipe.predict_proba(X)
        return self.pipe.decision_function(X)

    def fit_mapping(self, decisions: np.ndarray, y: np.ndarray, strength: float = 1.0):
        """SVM score mapping from out-of-fold training decisions (multinomial logistic)."""
        mapping = LogisticRegression(C=strength, max_iter=500)
        mapping.fit(decisions, y)
        if list(mapping.classes_) != list(self.classes_):
            raise ModelError("Score mapping classes differ from the classifier")
        self.mapping = mapping
        return self

    def predict_proba(self, X) -> np.ndarray:
        values = self.decision(X)
        if self.kind == "knn":
            return values
        if self.mapping is None:
            raise ModelError("This SVM has no score mapping yet")
        return self.mapping.predict_proba(values)

    def predict(self, X) -> np.ndarray:
        return self.classes_[self.predict_proba(X).argmax(axis=1)]


def folds(groups: np.ndarray, splits_: int):
    """Group-aware folds: a recording group never sits on both sides."""
    return GroupKFold(n_splits=splits_).split(np.zeros(len(groups)), groups=groups)


def out_of_fold(kind: str, params: dict, X: np.ndarray, y: np.ndarray, groups: np.ndarray,
                n_splits: int) -> tuple[np.ndarray, dict]:
    """Raw decision values for every training row from a model that never saw its group."""
    classes = np.unique(y)
    result = np.zeros((len(y), len(classes)))
    seconds = []
    for train, test in folds(groups, n_splits):
        start = time.perf_counter()
        part = ScoredClassifier(kind, params).fit(X[train], y[train])
        if list(part.classes_) != list(classes):
            raise ModelError("A fold is missing a class; use fewer folds")
        result[test] = part.decision(X[test])
        seconds.append(time.perf_counter() - start)
    return result, {"folds": n_splits, "seconds_total": round(sum(seconds), 1),
                    "seconds_per_fold": round(float(np.mean(seconds)), 1)}


def versions() -> dict:
    import platform

    import joblib
    return {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
            "joblib": joblib.__version__, "numpy": np.__version__, "scipy": scipy.__version__}
