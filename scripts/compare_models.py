"""Task 03: Random Forest E8, SVM, KNN and MLP on the same validation hands.

All four saved models are loaded and read, never changed (checksums are compared
before and after). Training times are measured by refitting all four in memory,
one after another on one thread; those refits are discarded. Validation only; the
sealed test folder is blocked. Outputs: artifacts/results/mlp/.
Exit codes: 0 done, 2 refused.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn import metrics as skm
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_experiments as base  # noqa: E402
import run_svm_knn as task8  # noqa: E402

from gesturecontrol.dataset import splits  # noqa: E402
from gesturecontrol.evaluation import classification as cl  # noqa: E402
from gesturecontrol.features import normalization as nz  # noqa: E402
from gesturecontrol.models import experiments as ex  # noqa: E402
from gesturecontrol.models import mlp  # noqa: E402
from gesturecontrol.models import random_forest as rf  # noqa: E402
from gesturecontrol.models import svm_knn as sk  # noqa: E402
from gesturecontrol.vision.config import REPOSITORY, load_config  # noqa: E402

MODELS = REPOSITORY / "artifacts/models"
OUTPUT = REPOSITORY / "artifacts/results/mlp"
PLAN = REPOSITORY / "configs/mlp.json"
FILES = {"E8": (MODELS / "experiments", "random_forest_exp_e8_v1"),
         "SVM": (MODELS / "svm_knn", "svm_best_v1"),
         "KNN": (MODELS / "svm_knn", "knn_best_v1"),
         "MLP": (MODELS / "mlp", "mlp_best_v1")}
SHARED = ("train_partition_fingerprint", "transform_fingerprint", "dataset_fingerprints")


class AppForest:
    """E8 scored the way the live application does it: the trees called directly."""

    def __init__(self, candidate: ex.Candidate):
        self.trees = [e.tree_ for e in candidate.model.estimators_]
        self.classes_, self.transform = candidate.classes_, candidate.transform

    def predict_proba(self, X, handedness=None):
        inputs = np.ascontiguousarray(ex.apply(X, handedness, self.transform), dtype=np.float32)
        total = np.zeros((len(inputs), len(self.classes_)))
        for tree in self.trees:
            total += tree.predict(inputs)[:, : len(self.classes_)]
        return total / len(self.trees)


def checksums() -> dict:
    return {name: splits.sha256_file(folder / f"{stem}.joblib")
            for name, (folder, stem) in FILES.items()}


def fit_seconds(sidecars: dict, train, X, repeats: int = 3) -> dict:
    """Median wall time to fit each model again on the same rows, one thread."""
    e8 = sidecars["E8"]["config"]["params"]
    svm, knn, net = sidecars["SVM"], sidecars["KNN"], sidecars["MLP"]["config"]
    jobs = {
        "E8": lambda: rf.train(X, train.y, e8, 1),
        "SVM": lambda: sk.ScoredClassifier(svm["kind"], svm["hyperparameters"]).fit(X, train.y),
        "KNN": lambda: sk.ScoredClassifier(knn["kind"], knn["hyperparameters"]).fit(X, train.y),
        "MLP": lambda: mlp.fit(net["params"], X, train.y, train.groups, net["seed"],
                               net["early_stopping"]),
    }
    seconds = {name: [] for name in jobs}
    for _ in range(repeats):
        for name, job in jobs.items():
            start = time.perf_counter()
            job()
            seconds[name].append(time.perf_counter() - start)
    return {name: round(float(np.median(v)), 2) for name, v in seconds.items()}


def seed_check(sidecar: dict, plan: dict, saved, train, validation, X, transform) -> list[dict]:
    """The chosen network retrained with other seeds. Reported only, never selected from."""
    rows = []
    for seed in [plan["seed"], *plan["extra_seeds"]]:
        model, info = mlp.fit(sidecar["config"]["params"], X, train.y, train.groups, seed,
                              sidecar["config"]["early_stopping"])
        scores = ex.Candidate(model, transform).predict_proba(validation.X, validation.handedness)
        predicted = model.classes_[scores.argmax(axis=1)]
        if seed == plan["seed"] and not np.array_equal(
                scores, saved.predict_proba(validation.X, validation.handedness)):
            raise rf.ModelError("Retraining with the recorded seed does not reproduce the MLP")
        rows.append({"seed": seed, "epochs": info["best_epoch"],
                     "accuracy": float((predicted == validation.y).mean()),
                     "macro_f1": float(skm.f1_score(validation.y, predicted, average="macro"))})
    return rows


def matched_coverage(p, predicted, y, coverage: float) -> dict:
    """Errors when each model keeps the same share of predictions as E8 at 0.80."""
    top = p.max(axis=1)
    kept = top >= np.quantile(top, 1 - coverage) - 1e-12
    wrong = kept & (predicted != y) & (y != cl.NO_GESTURE) & (predicted != cl.NO_GESTURE)
    return {"coverage": float(kept.mean()), "wrong_gesture_commands": int(wrong.sum()),
            "false_commands_from_no_gesture": int(
                (kept & (y == cl.NO_GESTURE) & (predicted != y)).sum())}


def figures(matrices: dict, per_class: dict, output: Path) -> None:
    ink, muted = "#0b0b0b", "#52514e"
    figure, grid = plt.subplots(2, 2, figsize=(17, 16), layout="constrained")
    for axes, (name, matrix) in zip(grid.flat, matrices.items()):
        share = matrix.div(matrix.sum(axis=1), axis=0).to_numpy() * 100
        image = axes.imshow(share, cmap="Blues", vmin=0, vmax=100)
        for (row, column), value in np.ndenumerate(share):
            count = int(matrix.iat[row, column])
            if count:
                axes.text(column, row, count, ha="center", va="center", fontsize=6,
                          color="white" if value > 55 else ink)
        axes.set_xticks(range(len(matrix)), matrix.columns, rotation=90, fontsize=8, color=muted)
        axes.set_yticks(range(len(matrix)), matrix.index, fontsize=8, color=muted)
        axes.set_title(name, loc="left", color=ink)
        axes.set_xlabel("predicted", color=muted)
        axes.set_ylabel("true", color=muted)
    figure.colorbar(image, ax=grid, shrink=0.5, label="share of the true class (%)")
    figure.suptitle("Validation confusion matrices (cell numbers are hands)", color=ink)
    figure.savefig(output / "confusion_matrices.png", dpi=130)
    plt.close(figure)

    table = pd.DataFrame(per_class)
    figure, axes = plt.subplots(figsize=(7, 9), layout="constrained")
    values = table.to_numpy() * 100
    axes.imshow(values, cmap="Blues", vmin=85, vmax=100, aspect="auto")
    for (row, column), value in np.ndenumerate(values):
        axes.text(column, row, f"{value:.1f}", ha="center", va="center", fontsize=8,
                  color="white" if value > 94 else ink)
    axes.set_xticks(range(table.shape[1]), table.columns, color=muted)
    axes.set_yticks(range(table.shape[0]), table.index, color=muted)
    axes.set_title("Validation F1 by gesture (%)", loc="left", color=ink)
    figure.savefig(output / "per_class_f1.png", dpi=140)
    plt.close(figure)


def main() -> int:
    splits.block_sealed_test()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    spec, options = load_config()
    current = nz.feature_metadata(spec, options)
    try:
        before = checksums()
        if before["E8"] != task8.E8_SHA:
            raise rf.ModelError("E8 checksum differs from the recorded one")
        sidecars = {n: json.loads((f / f"{s}.json").read_text(encoding="utf-8"))
                    for n, (f, s) in FILES.items()}
        for key in SHARED:
            if len({json.dumps(m[key], sort_keys=True) for m in sidecars.values()}) != 1:
                raise rf.ModelError(f"The four models differ in {key}; not comparable")
        train = base.Partition("train", base.SPLITS, base.FEATURES, current)
        validation = base.Partition("validation", base.SPLITS, base.FEATURES, current)
        if set(train.ids) & set(validation.ids) or set(train.groups) & set(validation.groups):
            raise splits.SplitError("Training and validation overlap")
        classes = sorted(set(train.y))
        candidates = {n: ex.load_candidate(f, s, current) for n, (f, s) in FILES.items()}
        transform = candidates["MLP"].transform
        X = ex.apply(train.X, train.handedness, transform)
        OUTPUT.mkdir(parents=True, exist_ok=True)

        with threadpool_limits(1):
            times = fit_seconds(sidecars, train, X)
            print("fit seconds", times, flush=True)
            speed = base.latency({**candidates, "E8_app_path": AppForest(candidates["E8"])},
                                 validation, 10, 30)
            seeds = seed_check(sidecars["MLP"], plan, candidates["MLP"], train, validation, X,
                               transform)
        memory = {n: task8.memory_probe(f, s, n == "E8") for n, (f, s) in FILES.items()}

        thresholds = {"E8": 0.80, **{n: sidecars[n]["rejection_threshold"]
                                     for n in ("SVM", "KNN", "MLP")}}
        summary = {"rows": {"train": len(train.y), "validation": len(validation.y)},
                   "models": {}, "mlp_seeds": seeds,
                   "e8_app_path_latency": speed["E8_app_path"]}
        matrices, f1, predictions, coverage = {}, {}, {}, None
        for name, candidate in candidates.items():
            p = candidate.predict_proba(validation.X, validation.handedness)
            predicted = np.asarray(classes)[p.argmax(axis=1)]
            predictions[name] = predicted
            row, matrix, table, pairs = task8.quality(validation, predicted, classes)
            top, correct = p.max(axis=1), predicted == validation.y
            at = cl.rejection_table(validation.y, p, classes, [thresholds[name]]).iloc[0].to_dict()
            if name == "E8":
                coverage = float((top >= thresholds[name] - 1e-12).mean())
            folder, stem = FILES[name]
            row.update({"score_auc_correct_vs_wrong": float(skm.roc_auc_score(correct, top)),
                        "threshold": thresholds[name], "at_threshold": at,
                        "at_e8_coverage": matched_coverage(p, predicted, validation.y, coverage),
                        "fit_seconds": times[name], **speed[name], "memory": memory[name],
                        "model_bytes": (folder / f"{stem}.joblib").stat().st_size})
            if name != "E8":
                row["paired_vs_E8"] = cl.paired_bootstrap(
                    validation.y, predictions["E8"], predicted, validation.groups, classes)
            summary["models"][name] = row
            matrices[name], f1[name] = matrix, table["f1"]
            matrix.to_csv(OUTPUT / f"confusion_{name}.csv")
            table.to_csv(OUTPUT / f"per_class_{name}.csv")
            pairs.to_csv(OUTPUT / f"pairs_{name}.csv", index=False)
        figures(matrices, f1, OUTPUT)
        (OUTPUT / "comparison.json").write_text(json.dumps(summary, indent=2, default=str),
                                                encoding="utf-8")
        if checksums() != before:
            raise rf.ModelError("A model file changed during the run")
        print(json.dumps(summary, indent=1, default=str))
    except (rf.ModelError, splits.SplitError, nz.SchemaMismatchError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
