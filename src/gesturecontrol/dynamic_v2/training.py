"""Participant-grouped nested training of the dyn-v1 / dyn-v2 comparison (27-class scope).

Follows docs/dynamic_training_protocol.md and configs/dynamic_models_scope27.json:
* labels 1..27; the unverified DHG candidates (label 0 in the datasets) are NEVER fitted, only scored
* outer: leave-one-participant-out; inner: GroupKFold by participant; seed 42
* scaling (robust clip + standard) is a pipeline step, so it is fitted inside every training fold only
* hyper-parameters per outer fold from the inner macro F1; ties go to the simpler setting

Nothing here opens sealed-test files (`freeze.assert_not_sealed` guards every read).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from gesturecontrol.dynamic_v2 import experiment as ex
from gesturecontrol.dynamic_v2 import features as f2
from gesturecontrol.dynamic_v2 import scaling
from gesturecontrol.dynamic_v2 import schema as sc
from gesturecontrol.dynamic_v2.freeze import assert_not_sealed, canonical

LABELS = list(range(1, 28))
SEED = ex.SEED
FULL_SCHEDULE = {"name": "full", "outer": "leave-one-participant-out over all 13 training participants",
                 "outer_participants": None, "inner_folds": 4, "search": "full grids of configs/dynamic_models.json",
                 "models": list(ex.MODELS), "conditions": list("ABCD")}


def schedule_hash(schedule: dict) -> str:
    return hashlib.sha256(canonical(schedule)).hexdigest()[:16]


def run_plan_hash(scope: dict, schedule: dict) -> str:
    return hashlib.sha256(canonical({"plan": ex.plan()["plan_hash"], "scope": scope["scope_version"],
                                     "labels": LABELS, "schedule": schedule})).hexdigest()[:16]


# ------------------------------------------------------------------ data

@dataclass
class Data:
    X1: np.ndarray            # (n, 32, 104) dyn-v1 as stored
    X2: np.ndarray | None     # (n, 32, 144) dyn-v2 built from the landmark files
    y: np.ndarray             # 0 = unverified candidate (scored only), 1..27 = gesture
    participant: np.ndarray
    key: np.ndarray

    def matrix(self, condition: str, rows: np.ndarray) -> np.ndarray:
        c = ex.conditions()[condition]
        if condition == "A":
            return self.X1[rows].reshape(len(rows), -1)
        idx = [sc.NAMES.index(n) for n in c.names]
        return self.X2[rows][:, :, idx].reshape(len(rows), -1)


def build_v2(root: Path, keys, first, last) -> np.ndarray:
    out = np.zeros((len(keys), 32, len(sc.NAMES)), np.float32)
    for i, (k, a, b) in enumerate(zip(keys, first, last)):
        path = Path(root) / "landmarks" / "development" / f"{k}.npz"
        assert_not_sealed(path)
        with np.load(path, allow_pickle=False) as z:
            arrays = {n: z[n] for n in z.files}
        out[i] = f2.build_sequence(arrays, int(a), int(b)).values
    return out


def load_subset(root: Path, subset: str, cache: Path, with_v2: bool = True) -> Data:
    """train or validation (never test). The dyn-v2 matrices are cached outside the frozen tree."""
    if subset not in ("train", "validation"):
        raise ValueError("only train and validation can be loaded")
    with np.load(Path(root) / "datasets" / f"{subset}.npz", allow_pickle=False) as z:
        d = {k: z[k] for k in z.files}
    X2 = None
    if with_v2:
        cache = Path(cache)
        cache.mkdir(parents=True, exist_ok=True)
        f = cache / f"dyn_v2_{subset}.npz"
        if f.exists():
            with np.load(f, allow_pickle=False) as z:
                if z["key"].tolist() != d["key"].tolist() or z["first"].tolist() != d["first"].tolist():
                    raise ValueError("cached dyn-v2 rows do not match the dataset; delete the cache folder")
                X2 = z["X"]
        else:
            X2 = build_v2(root, d["key"], d["first"], d["last"])
            tmp = cache / f"dyn_v2_{subset}.tmp.npz"
            np.savez(tmp, X=X2, key=d["key"], first=d["first"])
            os.replace(tmp, f)
    return Data(d["X"], X2, d["y"].astype(int), d["participant"].astype(int), d["key"])


# ------------------------------------------------------------------ models

class ClipScale(BaseEstimator, TransformerMixin):
    """Robust clip then standard scaling; fitted on whatever training rows it is given."""

    def fit(self, X, y=None):
        self.clip_ = scaling.RobustClipper(5.0).fit(X)
        self.std_ = StandardScaler().fit(self.clip_.transform(X))
        return self

    def transform(self, X):
        return self.std_.transform(self.clip_.transform(X)).astype(np.float32)


def grid(model: str) -> list[dict]:
    space = ex.MODELS[model]["search"]
    names = list(space)
    return [dict(zip(names, vals)) for vals in itertools.product(*(space[n] for n in names))]


def simplicity(model: str, p: dict):
    """Smaller sorts first: smaller max_depth then larger leaf (RF), smaller C / alpha (SVM, MLP)."""
    if model == "random_forest":
        return (p["max_depth"] if p["max_depth"] is not None else 10**9, -p["min_samples_leaf"])
    return (p.get("C", p.get("alpha", 0)),)


def make_model(model: str, params: dict, probability: bool = True, seed: int = SEED, n_trees: int | None = None):
    fixed = dict(ex.MODELS[model]["fixed"])
    if model == "random_forest":
        if n_trees:
            fixed["n_estimators"] = n_trees
        return RandomForestClassifier(**fixed, **params, random_state=seed)
    if model == "svm":
        fixed["probability"] = probability
        return Pipeline([("scale", ClipScale()), ("clf", SVC(**fixed, **params, random_state=seed))])
    fixed["hidden_layer_sizes"] = tuple(fixed["hidden_layer_sizes"])
    return Pipeline([("scale", ClipScale()), ("clf", MLPClassifier(**fixed, **params, random_state=seed))])


def macro_f1(y, pred) -> float:
    return float(f1_score(y, pred, labels=LABELS, average="macro", zero_division=0))


def inner_select(model: str, X, y, groups, folds: int = 4, n_trees: int | None = None, combos: list | None = None):
    """Best parameters by mean inner macro F1 over GroupKFold(participants); returns (params, table)."""
    table = []
    if combos is not None and len(combos) == 1:      # a fixed setting: nothing to select
        return combos[0], [{"params": combos[0], "mean_f1": None, "folds": 0}]
    for p in (combos or grid(model)):
        scores = []
        for tr, va in GroupKFold(n_splits=folds).split(X, y, groups):
            est = make_model(model, p, probability=False, n_trees=n_trees).fit(X[tr], y[tr])
            scores.append(macro_f1(y[va], est.predict(X[va])))
        table.append({"params": p, "mean_f1": round(float(np.mean(scores)), 12), "folds": len(scores)})
    best = sorted(table, key=lambda t: (-t["mean_f1"], simplicity(model, t["params"])))[0]
    return best["params"], table


def outer_unit(model: str, cond: str, data: Data, held_out: int, folds: int = 4, n_trees: int | None = None,
               combos: list | None = None) -> dict:
    """One outer fold: select hyper-parameters on the other participants, refit, score the held-out one."""
    t0 = time.perf_counter()
    gest = data.y > 0
    tr = np.flatnonzero(gest & (data.participant != held_out))
    te = np.flatnonzero(gest & (data.participant == held_out))
    cand = np.flatnonzero(~gest & (data.participant == held_out))
    if set(data.participant[tr]) & {held_out} or (data.y[tr] == 0).any():
        raise AssertionError("leakage: held-out participant or an unverified candidate is in training")
    Xtr, ytr, g = data.matrix(cond, tr), data.y[tr], data.participant[tr]
    best, table = inner_select(model, Xtr, ytr, g, folds, n_trees, combos)
    t1 = time.perf_counter()
    est = make_model(model, best, probability=True, n_trees=n_trees).fit(Xtr, ytr)
    fit_s = time.perf_counter() - t1
    Xte = data.matrix(cond, te)
    proba = est.predict_proba(Xte)
    pc = est.predict_proba(data.matrix(cond, cand)) if len(cand) else np.zeros((0, len(est.classes_)))
    lat = []
    for i in range(min(20, len(te))):
        s = time.perf_counter()
        est.predict_proba(Xte[i:i + 1])
        lat.append((time.perf_counter() - s) * 1000)
    return {"model": model, "condition": cond, "held_out": held_out, "params": best, "inner": table,
            "classes": est.classes_.tolist(), "test_rows": te, "y_test": data.y[te], "proba": proba,
            "candidate_rows": cand, "candidate_proba": pc, "fit_seconds": fit_s,
            "total_seconds": time.perf_counter() - t0, "latency_ms": float(np.mean(lat)) if lat else float("nan")}


def unit_metrics(r: dict) -> dict:
    classes = np.array(r["classes"])
    pred = classes[r["proba"].argmax(1)]
    y = r["y_test"]
    return {"accuracy": float(accuracy_score(y, pred)), "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
            "macro_f1": macro_f1(y, pred)}


def select_threshold(max_p_gest, correct, max_p_cand, r2: float = 0.05, r3: float = 0.05) -> dict:
    """Lowest threshold meeting BOTH ceilings (R2 then R3) with at least one accepted gesture; else none."""
    mg, ok, mc = (np.asarray(a) for a in (max_p_gest, correct, max_p_cand))
    for t in np.unique(np.concatenate([[0.0], np.round(np.concatenate([mg, mc]), 6)])):
        acc = mg >= t
        if not acc.any():
            continue
        wrong = float((~ok[acc]).mean())
        fa = float((mc >= t).mean()) if len(mc) else float("nan")
        if wrong <= r3 and (len(mc) == 0 or fa <= r2):
            return {"threshold": float(t), "coverage": float(acc.mean()), "wrong_command_rate": wrong,
                    "candidate_false_activation": fa, "qualifies": True}
    return {"threshold": None, "qualifies": False,
            "note": "no threshold meets both ceilings with at least one accepted gesture prediction"}
