"""The dyn-v1 / dyn-v2 comparison, defined once (EXPERIMENTAL; nothing here trains a model).

Four feature conditions x three model families = 12 cells, all under identical conditions:
the same rows, folds, seed, preprocessing recipe, class set and metrics. Only the feature
columns (and the model family) differ.

  A  dyn-v1                       104 columns, dyn-v1 extractor exactly as stored
  B  dyn-v2                       all 144 columns
  C  dyn-v2 without finger        drops the `finger` group (33 geometry derivatives + 5 finger speeds)
  D  dyn-v2 without orientation   drops the `orientation` group (orient_sin, orient_cos, orient_rate)

Inputs are the 32 steps x columns flattened (step-major). `duration_s` and `detected_share` are
NOT inputs in the primary comparison (duration explains 89% of class variance, so it would
dominate); a pre-declared secondary ablation adds duration to all four conditions equally.
The sealed test is not part of any cell; it is opened once, after freezing (Task 06 gate).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from gesturecontrol.dynamic import features as v1
from gesturecontrol.dynamic_v2 import schema as sc

STEPS = 32
LABELS = tuple(range(0, 28))          # 0 = background / no_gesture, 1..27 = class_01..class_27
SEED = 42
FOLDS = "leave_one_participant_out over the 13 training participants"


class IncompatibleError(ValueError):
    """A model was trained on a different feature layout than the one it is being given."""


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def v1_schema_hash(steps: int = STEPS) -> str:
    """dyn-v1 has no hash of its own (and must not be edited): hash its published schema here."""
    return _hash(v1.schema(steps))


@dataclass(frozen=True)
class Condition:
    id: str
    label: str
    schema_version: str            # "dyn-v1" or "dyn-v2"
    names: tuple[str, ...]         # the selected columns, in input order
    source_hash: str               # hash of the full schema these columns are selected from

    @property
    def width(self) -> int:
        return len(self.names)

    @property
    def flat_width(self) -> int:
        return STEPS * self.width

    def contract(self) -> dict:
        """What a model trained on this condition must be given."""
        return {"condition": self.id, "schema_version": self.schema_version, "source_hash": self.source_hash,
                "steps": STEPS, "names_hash": _hash(list(self.names)), "width": self.width,
                "layout": "steps x columns, flattened step-major", "labels": list(LABELS)}


def _v2(drop: tuple[str, ...]) -> tuple[str, ...]:
    keep = [g for g in sc.GROUPS if g not in drop]
    return tuple(sc.NAMES[i] for i in sc.columns(keep))


def conditions() -> dict[str, Condition]:
    h2 = sc.schema_hash()
    return {
        "A": Condition("A", "dyn-v1", "dyn-v1", tuple(v1.NAMES), v1_schema_hash()),
        "B": Condition("B", "dyn-v2", "dyn-v2", _v2(()), h2),
        "C": Condition("C", "dyn-v2 without finger features", "dyn-v2", _v2(("finger",)), h2),
        "D": Condition("D", "dyn-v2 without orientation features", "dyn-v2", _v2(("orientation",)), h2),
    }


# Model families: hyper-parameters are fixed here, identical across conditions. Any search
# runs inside the training folds with the same budget for every condition.
MODELS = {
    "random_forest": {"library": "sklearn.ensemble.RandomForestClassifier",
                      "fixed": {"n_estimators": 300, "class_weight": "balanced", "n_jobs": 1},
                      "search": {"max_depth": [None, 20], "min_samples_leaf": [1, 3]},
                      "preprocess": "none"},
    "svm": {"library": "sklearn.svm.SVC",
            "fixed": {"kernel": "rbf", "class_weight": "balanced", "probability": True},
            "search": {"C": [1, 10], "gamma": ["scale"]},
            "preprocess": "RobustClipper then StandardScaler, fitted on the training fold only"},
    "mlp": {"library": "sklearn.neural_network.MLPClassifier",
            "fixed": {"hidden_layer_sizes": [256, 128], "early_stopping": True, "max_iter": 300},
            "search": {"alpha": [1e-4, 1e-2]},
            "preprocess": "RobustClipper then StandardScaler, fitted on the training fold only"},
}
METRICS = ("macro_f1", "accuracy", "balanced_accuracy", "per_class_precision_recall", "confusion_matrix",
           "inference_latency_ms", "false_command_activation_rate", "background_false_activation_rate")


def plan() -> dict:
    """The complete experiment plan; its hash is what a results file must quote."""
    conds = conditions()
    body = {
        "version": 1, "seed": SEED, "folds": FOLDS, "steps": STEPS, "labels": list(LABELS),
        "extras_as_inputs": False, "class_balance": "class_weight balanced; no resampling in the primary run",
        "same_rows": "every cell uses the intersection of rows that exist for all four conditions",
        "sealed_test": "not used by any cell",
        "conditions": {k: {**c.contract(), "label": c.label, "flat_width": c.flat_width} for k, c in conds.items()},
        "models": MODELS, "metrics": list(METRICS),
        "cells": [f"{c}/{m}" for c in conds for m in MODELS],
        "comparisons": {"primary": ["B", "A"], "finger_ablation": ["B", "C"], "orientation_ablation": ["B", "D"]},
    }
    return {**body, "plan_hash": _hash(body)}


def check_model_compatible(model_meta: dict, condition: Condition) -> None:
    """Raise `IncompatibleError` unless the model was trained on exactly this condition's layout."""
    want = condition.contract()
    for key in ("schema_version", "source_hash", "steps", "names_hash", "width"):
        if model_meta.get(key) != want[key]:
            raise IncompatibleError(f"model {key}={model_meta.get(key)!r}, input has {want[key]!r}")
    if list(model_meta.get("labels", [])) != want["labels"]:
        raise IncompatibleError("model label set differs from the plan's labels")
