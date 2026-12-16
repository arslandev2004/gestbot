"""Training-only pilot: time SVM and KNN on small subsamples before any full training.

Reads the training partition only (sealed test blocked). Output:
artifacts/results/svm_knn/pilot.json. No model is saved.
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np

from gesturecontrol.dataset import splits
from gesturecontrol.features import normalization as nz
from gesturecontrol.models import experiments as ex
from gesturecontrol.models import random_forest as rf
from gesturecontrol.models import svm_knn as sk
from gesturecontrol.vision.config import REPOSITORY, load_config

FEATURES = REPOSITORY / "data/processed/landmarks"
SPLITS = REPOSITORY / "data/processed/splits"
OUTPUT = REPOSITORY / "artifacts/results/svm_knn"
PLAN = REPOSITORY / "configs/svm_knn.json"


def main() -> int:
    splits.block_sealed_test()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    spec, options = load_config()
    current = nz.feature_metadata(spec, options)
    X63, y, _ = splits.load_partition("train", SPLITS, FEATURES, current)
    accounting = splits.load_accounting("train", SPLITS)
    _, _, references = splits.load_partition("train", SPLITS, FEATURES, current)
    ids = references["instance_id"].to_numpy(str)
    hands = hand_side(ids, accounting, FEATURES)
    X = ex.apply(X63, hands, ex.full_transform(plan["transform"]))
    print("training rows", X.shape)
    pilot, rows = plan["pilot"], []
    cases = [("linear_svm", {"C": 1.0, "max_iter": plan["svm"]["linear_max_iter"], "random_state": 42}),
             ("rbf_svm", {"C": 10.0, "gamma": "scale"}),
             ("rbf_svm", {"C": 100.0, "gamma": 0.03}),
             ("knn", {"n_neighbors": 7, "weights": "distance", "metric": "euclidean"}),
             ("knn", {"n_neighbors": 7, "weights": "distance", "metric": "manhattan"})]
    for size in pilot["sizes"]:
        index = rf.pilot_indices(y, size, plan["seed"])
        test = np.setdiff1d(rf.pilot_indices(y, size * 2, plan["seed"] + 1), index)[:pilot["predict_rows"]]
        for kind, params in cases:
            model = sk.ScoredClassifier(kind, params)
            start = time.perf_counter()
            model.fit(X[index], y[index])
            fit = time.perf_counter() - start
            start = time.perf_counter()
            model.decision(X[test])
            batch = (time.perf_counter() - start) / len(test) * 1000
            one = []
            for row in test[:30]:
                start = time.perf_counter_ns()
                model.decision(X[row:row + 1])
                one.append((time.perf_counter_ns() - start) / 1e6)
            rows.append({"kind": kind, "params": params, "train_rows": int(len(index)),
                         "fit_seconds": round(fit, 2), "batch_ms_per_row": round(batch, 3),
                         "single_median_ms": round(float(np.median(one)), 2)})
            print(rows[-1], flush=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "pilot.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return 0


def hand_side(ids, accounting, features):
    from gesturecontrol.evaluation.subgroups import hand_details
    details = hand_details(accounting, features).set_index("instance_id").loc[ids]
    return details["handedness"].to_numpy(str)


if __name__ == "__main__":
    sys.exit(main())
