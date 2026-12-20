"""Loads the selected dyn-v1 dynamic model for shadow mode, after checking it.

The model is a pickle, so it is only opened when (1) its SHA-256 equals the one in its
contract file, (2) the contract describes exactly the dyn-v1 layout this code produces
(schema version, source hash, names hash, steps, width, labels) and (3) the estimator
reports the dataset classes 1..27. Anything else raises `ModelRejected` and the caller
runs without a dynamic model. Nothing here changes the model, its threshold or its files.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from gesturecontrol.dynamic import features as dyn
from gesturecontrol.dynamic_v2 import experiment as ex
from gesturecontrol.realtime.dynamic_classifier import ScoringClassifier
from gesturecontrol.vision.config import REPOSITORY

DEFAULT_FOLDER = (REPOSITORY / "artifacts" / "results" / "dynamic_experiment" / "run_reduced6" / "models")
DEFAULT_NAME = "final_A_svm"
EXPECTED_CLASSES = tuple(range(1, 28))


class ModelRejected(RuntimeError):
    """The model file is missing, altered or does not match the dyn-v1 input."""


@dataclass(frozen=True)
class LoadedDynamicModel:
    classifier: ScoringClassifier
    sha256: str
    threshold: float
    classes: tuple[int, ...]
    contract: dict


def verify_contract(contract: dict) -> float:
    """dyn-v1 compatibility of a contract; returns its threshold."""
    ex.check_model_compatible({k: contract.get(k) for k in
                               ("schema_version", "source_hash", "steps", "names_hash", "width", "labels")},
                              ex.conditions()["A"])
    if contract.get("condition") != "A" or contract.get("schema_version") != dyn.VERSION:
        raise ModelRejected("the model is not a dyn-v1 (condition A) model")
    if contract.get("steps") != dyn.STEPS or contract.get("width") != len(dyn.NAMES):
        raise ModelRejected("the model's input shape differs from the dyn-v1 sequence")
    threshold = (contract.get("threshold") or {}).get("threshold")
    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool) or not 0 < threshold <= 1:
        raise ModelRejected("the contract has no valid threshold")
    return float(threshold)


def load_dynamic_model(folder: Path = DEFAULT_FOLDER, name: str = DEFAULT_NAME) -> LoadedDynamicModel:
    model_path, contract_path = Path(folder) / f"{name}.joblib", Path(folder) / f"{name}.contract.json"
    try:
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ModelRejected("the model contract cannot be read") from error
    try:
        threshold = verify_contract(contract)
    except ex.IncompatibleError as error:
        raise ModelRejected(f"incompatible with dyn-v1: {error}") from error
    try:
        digest = hashlib.sha256(model_path.read_bytes()).hexdigest()
    except OSError as error:
        raise ModelRejected("the model file cannot be read") from error
    if digest != contract.get("model_sha256"):
        raise ModelRejected("the model file does not match its contract (SHA-256 differs)")
    import joblib  # only needed here; the model file was just verified
    try:
        estimator = joblib.load(model_path)
        classes = tuple(int(c) for c in estimator.classes_)
        estimator.predict_proba  # noqa: B018 - the model must provide probabilities
    except Exception as error:
        raise ModelRejected("the model could not be loaded") from error
    if classes != EXPECTED_CLASSES:
        raise ModelRejected(f"the model reports classes {classes}, expected 1..27")
    width = dyn.STEPS * len(dyn.NAMES)

    def scorer(sequence: np.ndarray) -> np.ndarray:
        row = np.asarray(sequence, np.float32).reshape(1, -1)  # step-major, as in training
        if row.shape[1] != width:
            raise ValueError("unexpected input width")
        return estimator.predict_proba(row)[0]

    return LoadedDynamicModel(ScoringClassifier(scorer, classes, threshold, f"dyn-v1/{name}"),
                              digest, threshold, classes, contract)
