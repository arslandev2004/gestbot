"""Task 03: select and train the MLP on the E8 inputs.

Hyperparameters and the rejection threshold are chosen with group-aware
cross-validation inside the TRAINING partition only; validation is not read by
this script. The sealed test folder is blocked. The chosen network is saved
once (never overwritten); a second run retrains it and confirms identical
scores. Outputs: artifacts/models/mlp/ and artifacts/results/mlp/.
Exit codes: 0 done, 2 refused.
"""

from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed
from sklearn import metrics as skm
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_experiments as base  # noqa: E402

from gesturecontrol.dataset import splits  # noqa: E402
from gesturecontrol.evaluation import classification as cl  # noqa: E402
from gesturecontrol.features import normalization as nz  # noqa: E402
from gesturecontrol.models import experiments as ex  # noqa: E402
from gesturecontrol.models import mlp  # noqa: E402
from gesturecontrol.models import random_forest as rf  # noqa: E402
from gesturecontrol.models import svm_knn as sk  # noqa: E402
from gesturecontrol.vision.config import REPOSITORY, load_config  # noqa: E402

FEATURES, SPLITS = base.FEATURES, base.SPLITS
MODELS = REPOSITORY / "artifacts/models/mlp"
OUTPUT = REPOSITORY / "artifacts/results/mlp"
PLAN = REPOSITORY / "configs/mlp.json"
STEM = "mlp_best_v1"


def grid(plan: dict) -> list[tuple[str, dict]]:
    out = []
    for hidden, alpha in itertools.product(plan["grid"]["hidden"], plan["grid"]["alpha"]):
        name = f"mlp_{'x'.join(map(str, hidden))}_a{alpha:g}"
        out.append((name, {"hidden_layer_sizes": hidden, "alpha": alpha, **plan["fixed"]}))
    return out


def weights(params: dict, inputs: int, classes: int) -> int:
    sizes = [inputs, *params["hidden_layer_sizes"], classes]
    return sum((a + 1) * b for a, b in zip(sizes, sizes[1:]))


def evaluate(name, params, X, y, groups, plan) -> dict:
    """One candidate, cross-validated on training rows. Runs in a worker process."""
    with threadpool_limits(1):
        start = time.perf_counter()
        scores, epochs = mlp.out_of_fold(params, X, y, groups, plan["seed"],
                                         plan["early_stopping"], plan["scores"]["cv_folds"])
    classes = np.unique(y)
    predicted = classes[scores.argmax(axis=1)]
    quiet = y == cl.NO_GESTURE
    return {"name": name, "params": params,
            "accuracy": float((predicted == y).mean()),
            "macro_f1": float(skm.f1_score(y, predicted, average="macro")),
            "no_gesture_recall": float((predicted[quiet] == y[quiet]).mean()),
            "log_loss": float(skm.log_loss(y, scores, labels=classes)),
            "fold_epochs": epochs, "parameters": weights(params, X.shape[1], len(classes)),
            "seconds": round(time.perf_counter() - start, 1), "scores": scores}


def choose(rows: list, rules: dict) -> dict:
    """Best cross-validated macro F1; within the tie margin, the smallest network."""
    ok = [r for r in rows if r["no_gesture_recall"] >= rules["min_no_gesture_recall"]] or rows
    best = max(r["macro_f1"] for r in ok)
    tied = [r for r in ok if best - r["macro_f1"] <= rules["macro_f1_tie"]]
    return min(tied, key=lambda r: (r["parameters"], -r["macro_f1"]))


def main() -> int:
    splits.block_sealed_test()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    spec, options = load_config()
    current = nz.feature_metadata(spec, options)
    try:
        record = json.loads((SPLITS / "split.json").read_text(encoding="utf-8"))
        train = base.Partition("train", SPLITS, FEATURES, current)
        transform = ex.full_transform(plan["transform"])
        X = ex.apply(train.X, train.handedness, transform)
        classes = sorted(set(train.y))
        print("training rows", X.shape, "groups", len(set(train.groups)), flush=True)

        rows = Parallel(n_jobs=plan["search_jobs"], verbose=10)(
            delayed(evaluate)(name, params, X, train.y, train.groups, plan)
            for name, params in grid(plan))
        chosen = choose(rows, plan["selection"])
        print("chosen", chosen["name"], flush=True)
        oof = chosen["scores"]
        table = cl.rejection_table(train.y, oof, classes, plan["scores"]["thresholds"])
        enough = table[table["correct_gesture_acceptance"]
                       >= plan["scores"]["min_correct_gesture_acceptance"]]
        threshold = float(enough["threshold"].max()) if len(enough) else 0.0

        with threadpool_limits(1):
            model, info = mlp.fit(chosen["params"], X, train.y, train.groups, plan["seed"],
                                  plan["early_stopping"])
        fresh = ex.Candidate(model, transform).predict_proba(train.X, train.handedness)
        config = {"name": "mlp_best", "version": "v1", "params": chosen["params"],
                  "transform": transform, "seed": plan["seed"],
                  "early_stopping": plan["early_stopping"], "threshold": threshold,
                  "scaling": "StandardScaler fitted on training rows only"}
        existed = (MODELS / f"{STEM}.joblib").exists()
        if not existed:
            rf.save_model(model, MODELS, config, current, record,
                          {"epochs": info["best_epoch"], "early_stopping": info},
                          {**ex.transform_metadata(transform), "versions": sk.versions(),
                           "rejection_threshold": threshold,
                           "threshold_basis": "training out-of-fold, group-aware",
                           "selected_on": "training cross-validation macro F1",
                           "parameter_count": mlp.parameter_count(model)})
        loaded = ex.load_candidate(MODELS, STEM, current)
        if not np.array_equal(fresh, loaded.predict_proba(train.X, train.handedness)):
            raise rf.ModelError(f"{STEM}: the stored model does not reproduce this training")
        print("reloaded model reproduces training;", "confirmed existing" if existed else "saved")

        OUTPUT.mkdir(parents=True, exist_ok=True)
        public = [{k: v for k, v in r.items() if k != "scores"} for r in rows]
        (OUTPUT / "search.json").write_text(json.dumps(
            {"chosen": chosen["name"], "threshold": threshold, "final_fit": info,
             "candidates": public}, indent=2), encoding="utf-8")
        table.to_csv(OUTPUT / "rejection_train_oof_mlp.csv", index=False)
        for row in sorted(public, key=lambda r: -r["macro_f1"]):
            print(f"{row['name']:22s} cv acc {row['accuracy']:.4f} F1 {row['macro_f1']:.4f} "
                  f"loss {row['log_loss']:.4f} epochs {row['fold_epochs']}")
    except (rf.ModelError, splits.SplitError, nz.SchemaMismatchError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
