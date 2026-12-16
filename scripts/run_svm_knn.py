"""Task 8: train SVM and KNN on the E8 inputs and compare them with Random Forest E8.

Training and validation only; the sealed test folder is blocked for the whole
process. E8 is read, never changed (its checksum is checked before and after).
Stages: grid (every candidate, training fit, validation scoring), then the best
SVM and the best KNN get training-only, group-aware score mappings and
thresholds, are saved once, reloaded and benchmarked against E8.
Private outputs: artifacts/models/svm_knn/ and artifacts/results/svm_knn/.
Exit codes: 0 done, 2 refused.
"""

from __future__ import annotations

import io
import itertools
import json
import subprocess
import sys
import time
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn import metrics as skm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_experiments as base  # noqa: E402

from gesturecontrol.dataset import splits  # noqa: E402
from gesturecontrol.evaluation import classification as cl  # noqa: E402
from gesturecontrol.features import normalization as nz  # noqa: E402
from gesturecontrol.models import experiments as ex  # noqa: E402
from gesturecontrol.models import random_forest as rf  # noqa: E402
from gesturecontrol.models import svm_knn as sk  # noqa: E402
from gesturecontrol.utils import resources  # noqa: E402
from gesturecontrol.vision.config import REPOSITORY, load_config  # noqa: E402

FEATURES, SPLITS = base.FEATURES, base.SPLITS
MODELS = REPOSITORY / "artifacts/models/svm_knn"
OUTPUT = REPOSITORY / "artifacts/results/svm_knn"
PLAN = REPOSITORY / "configs/svm_knn.json"
E8 = ("experiments", "random_forest_exp_e8_v1")
E8_SHA = "b3aeb35b0fc83660dd729ade8c367d02e4008baa9b0f325e274c21f0873c44b7"


def grid(plan: dict) -> list[tuple[str, str, dict]]:
    svm, knn = plan["svm"], plan["knn"]
    out = [(f"linear_C{c}", "linear_svm",
            {"C": c, "max_iter": svm["linear_max_iter"], "random_state": plan["seed"]})
           for c in svm["linear_C"]]
    out += [(f"rbf_C{c}_g{g}", "rbf_svm", {"C": c, "gamma": g}) for c, g in
            itertools.product(svm["rbf_C"], svm["rbf_gamma"])]
    out += [(f"knn_{m[:3]}_k{k}_{w[:4]}", "knn", {"n_neighbors": k, "weights": w, "metric": m})
            for m, k, w in itertools.product(knn["metrics"], knn["k"], knn["weights"])]
    return out


def quality(validation, predicted: np.ndarray, classes: list[str]) -> dict:
    y = validation.y
    precision, recall, f1, _ = skm.precision_recall_fscore_support(
        y, predicted, labels=classes, average="macro", zero_division=0)
    matrix = cl.confusion(y, predicted, classes)
    table = cl.per_class(y, predicted, classes)
    aware, _ = cl.detection_aware(validation.accounting, set(validation.ids[predicted == y]))
    gesture = y != cl.NO_GESTURE
    quiet = cl.no_gesture_report(matrix)
    row = {"accuracy": float((predicted == y).mean()),
           "balanced_accuracy": float(skm.balanced_accuracy_score(y, predicted)),
           "macro_precision": float(precision), "macro_recall": float(recall),
           "macro_f1": float(f1), "detection_aware_accuracy": aware["detection_aware_accuracy"],
           "no_gesture_recall": float(table.loc[cl.NO_GESTURE, "recall"]),
           "false_commands": quiet["classified_as_a_gesture"],
           "wrong_gesture_commands": int(
               (gesture & (predicted != y) & (predicted != cl.NO_GESTURE)).sum()),
           "weakest_class": str(table["f1"].idxmin()), "weakest_f1": float(table["f1"].min())}
    pairs = cl.pair_counts(matrix, base.PAIRS)
    return row, matrix, table, pairs


def single_latency(model, X: np.ndarray, calls: int = 100) -> dict:
    """One-hand-per-call latency of the scaler + estimator on one row (E8 inputs)."""
    for i in range(10):
        model.decision(X[i:i + 1])
    samples = []
    for i in range(calls):
        start = time.perf_counter_ns()
        model.decision(X[i:i + 1])
        samples.append((time.perf_counter_ns() - start) / 1e6)
    return {"median_ms": float(np.median(samples)), "p95_ms": float(np.percentile(samples, 95))}


def run_grid(plan, train, validation, classes, cache: Path):
    X_train = ex.apply(train.X, train.handedness, plan["transform"])
    X_val = ex.apply(validation.X, validation.handedness, plan["transform"])
    results = json.loads(cache.read_text()) if cache.exists() else {}
    for name, kind, params in grid(plan):
        if name in results:
            continue
        before = resources.memory_mb()["current"]
        model = sk.ScoredClassifier(kind, params)
        start = time.perf_counter()
        model.fit(X_train, train.y)
        fit = time.perf_counter() - start
        after = resources.memory_mb()["current"]
        start = time.perf_counter()
        decision = model.decision(X_val)
        batch = (time.perf_counter() - start) / len(X_val) * 1000
        predicted = np.asarray(classes)[decision.argmax(axis=1)]
        row, matrix, table, pairs = quality(validation, predicted, classes)
        steps = model.pipe.named_steps["model"]
        row.update({
            "name": name, "kind": kind, "params": params, "fit_seconds": round(fit, 1),
            "model_bytes": _pickled(model.pipe), "memory_growth_mb": round(after - before, 1),
            "batch_ms_per_hand": round(batch, 4),
            "training_accuracy": float((np.asarray(classes)[model.decision(X_train).argmax(1)]
                                        == train.y).mean()) if kind != "knn" else None,
            "support_vectors": int(steps.n_support_.sum()) if kind == "rbf_svm" else None,
            "converged": bool(steps.n_iter_ < params["max_iter"]) if kind == "linear_svm" else None,
            **{f"single_{k}": v for k, v in single_latency(model, X_val).items()}})
        results[name] = {"row": row, "f1": table["f1"].to_dict(),
                         "confusion": matrix.to_dict(), "pairs": pairs.to_dict("records")}
        cache.write_text(json.dumps(results), encoding="utf-8")
        print(f"{name}: acc {row['accuracy']:.4f} F1 {row['macro_f1']:.4f} fit {fit:.0f}s "
              f"single {row['single_median_ms']:.1f}ms", flush=True)
    return results


def _pickled(obj) -> int:
    buffer = io.BytesIO()
    joblib.dump(obj, buffer)
    return buffer.getbuffer().nbytes


def choose(results: dict, kinds: tuple, rules: dict) -> str:
    rows = [r["row"] for r in results.values() if r["row"]["kind"] in kinds]
    ok = [r for r in rows if r["no_gesture_recall"] >= rules["min_no_gesture_recall"]] or rows
    best = max(r["macro_f1"] for r in ok)
    tied = [r for r in ok if best - r["macro_f1"] <= rules["macro_f1_tie"]]
    # among near-equal quality, the cheaper model to run
    return min(tied, key=lambda r: (r["single_median_ms"], r["model_bytes"]))["name"]


def finalist(label, kind, params, plan, train, validation, classes, X_train, X_val, record,
             current):
    """Fit, build training-only scores and threshold, save once, reload and check."""
    scores = plan["scores"]
    model = sk.ScoredClassifier(kind, params)
    start = time.perf_counter()
    model.fit(X_train, train.y)
    fit = time.perf_counter() - start
    raw, cost = sk.out_of_fold(kind, params, X_train, train.y, train.groups, scores["cv_folds"])
    if kind != "knn":
        model.fit_mapping(raw, train.y, scores["mapping_strength"])
        start = time.perf_counter()
        oof = model.mapping.predict_proba(raw)
        cost["mapping_seconds"] = round(time.perf_counter() - start, 2)
    else:
        oof = raw
    table = cl.rejection_table(train.y, oof, classes, scores["thresholds"])
    enough = table[table["correct_gesture_acceptance"] >= scores["min_correct_gesture_acceptance"]]
    threshold = float(enough["threshold"].max()) if len(enough) else 0.0
    transform = ex.full_transform(plan["transform"])
    config = {"name": f"{label}", "version": "v1", "kind": kind, "params": params,
              "transform": transform, "scores": scores, "threshold": threshold,
              "class_order": classes, "scaling": "StandardScaler fitted on training rows only"}
    stem = f"{label}_v1"
    extra = {**ex.transform_metadata(transform), "kind": kind, "hyperparameters": params,
             "rejection_threshold": threshold, "threshold_basis": "training out-of-fold, "
             "group-aware (GroupKFold on split_group)", "score_cost": cost,
             "scaler_mean_first5": model.pipe["scale"].mean_[:5].tolist(),
             "versions": sk.versions(), "class_order": classes,
             "selected_on": "validation macro F1 (candidate choice only)"}
    if not (MODELS / f"{stem}.joblib").exists():
        rf.save_model(model, MODELS, config, current, record, {"seconds": round(fit, 1)}, extra)
    loaded = ex.load_candidate(MODELS, stem, current)
    fresh = ex.Candidate(model, transform).predict_proba(validation.X, validation.handedness)
    if not np.array_equal(fresh, loaded.predict_proba(validation.X, validation.handedness)):
        raise rf.ModelError(f"{stem}: stored model does not reproduce this training")
    metadata = json.loads((MODELS / f"{stem}.json").read_text(encoding="utf-8"))
    return loaded, {"stem": stem, "fit_seconds": round(fit, 1), "threshold": threshold,
                    "score_cost": cost, "oof_rejection": table, "metadata": metadata}


def memory_probe(folder: Path, stem: str, e8: bool) -> dict:
    """Fresh process: working set after load, and after 50 one-hand predictions."""
    code = (
        "import sys,json,numpy as np;from pathlib import Path;"
        "from gesturecontrol.models import experiments as ex;"
        "from gesturecontrol.features import normalization as nz;"
        "from gesturecontrol.utils import resources as r;"
        "from gesturecontrol.vision.config import load_config;"
        "s,o=load_config();cur=nz.feature_metadata(s,o);b=r.memory_mb()['current'];"
        f"c=ex.load_candidate(Path(r'{folder}'),'{stem}',cur);l=r.memory_mb()['current'];"
        "x=np.zeros((1,63),dtype=np.float32);h=np.array(['Right']);"
        "[c.predict_proba(x,h) for _ in range(50)];m=r.memory_mb();"
        "print(json.dumps({'before_mb':b,'after_load_mb':l,'after_use_mb':m['current'],'peak_mb':m['peak']}))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def main() -> int:
    splits.block_sealed_test()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    spec, options = load_config()
    current = nz.feature_metadata(spec, options)
    try:
        if splits.sha256_file(REPOSITORY / "artifacts/models" / E8[0] / f"{E8[1]}.joblib") != E8_SHA:
            raise rf.ModelError("E8 checksum differs from the recorded one")
        record = json.loads((SPLITS / "split.json").read_text(encoding="utf-8"))
        train = base.Partition("train", SPLITS, FEATURES, current)
        validation = base.Partition("validation", SPLITS, FEATURES, current)
        if set(train.ids) & set(validation.ids) or set(train.groups) & set(validation.groups):
            raise splits.SplitError("Training and validation overlap")
        classes = sorted(set(train.y))
        print("rows", len(train.y), len(validation.y), "features 96", flush=True)
        OUTPUT.mkdir(parents=True, exist_ok=True)
        results = run_grid(plan, train, validation, classes, OUTPUT / "grid_cache.json")
        picks = {"svm": choose(results, ("linear_svm", "rbf_svm"), plan["selection"]),
                 "knn": choose(results, ("knn",), plan["selection"])}
        print("picked", picks, flush=True)
        X_train = ex.apply(train.X, train.handedness, plan["transform"])
        X_val = ex.apply(validation.X, validation.handedness, plan["transform"])
        loaded, facts = {}, {}
        for label, pick in (("svm_best", picks["svm"]), ("knn_best", picks["knn"])):
            row = results[pick]["row"]
            loaded[label], facts[label] = finalist(
                label, row["kind"], row["params"], plan, train, validation, classes,
                X_train, X_val, record, current)
            print(label, pick, "threshold", facts[label]["threshold"], flush=True)

        e8 = ex.load_candidate(REPOSITORY / "artifacts/models" / E8[0], E8[1], current)
        candidates = {"E8": e8, **loaded}
        rounds = base.latency(candidates, validation, 10, 30)
        summary = {"picks": picks, "models": {}}
        probabilities = {}
        for name, cand in candidates.items():
            p = cand.predict_proba(validation.X, validation.handedness)
            probabilities[name] = p
            predicted = np.asarray(classes)[p.argmax(axis=1)]
            row, matrix, table, pairs = quality(validation, predicted, classes)
            top, correct = p.max(axis=1), predicted == validation.y
            row["score_auc_correct_vs_wrong"] = float(skm.roc_auc_score(correct, top))
            row["mean_top_score_correct"] = float(top[correct].mean())
            row["mean_top_score_wrong"] = float(top[~correct].mean())
            row["log_loss"] = float(skm.log_loss(validation.y, np.clip(p, 1e-7, 1),
                                                 labels=classes))
            row.update(rounds[name])
            if name == "E8":
                row.update({"model_bytes": 24695905, "threshold": 0.80})
                row["memory"] = memory_probe(REPOSITORY / "artifacts/models" / E8[0], E8[1], True)
            else:
                f = facts[name]
                row.update({"model_bytes": f["metadata"]["model_bytes"],
                            "threshold": f["threshold"], "fit_seconds": f["fit_seconds"],
                            "score_cost": f["score_cost"], "stem": f["stem"],
                            "model_sha256": f["metadata"]["model_sha256"],
                            "memory": memory_probe(MODELS, f["stem"], False)})
            threshold = row["threshold"]
            table_val = cl.rejection_table(validation.y, p, classes,
                                           sorted(set(plan["scores"]["thresholds"]) | {threshold}))
            table_val.to_csv(OUTPUT / f"rejection_validation_{name}.csv", index=False)
            at = table_val[table_val["threshold"] == threshold].iloc[0].to_dict()
            row["at_threshold"] = at
            if name != "E8":
                facts[name]["oof_rejection"].to_csv(OUTPUT / f"rejection_train_oof_{name}.csv",
                                                    index=False)
            matrix.to_csv(OUTPUT / f"confusion_{name}.csv")
            table.to_csv(OUTPUT / f"per_class_{name}.csv")
            pairs.assign(model=name).to_csv(OUTPUT / f"pairs_{name}.csv", index=False)
            summary["models"][name] = row
            if name != "E8":
                row["paired_vs_E8"] = cl.paired_bootstrap(
                    validation.y,
                    np.asarray(classes)[probabilities["E8"].argmax(axis=1)], predicted,
                    validation.groups, classes)
        rows = [r["row"] for r in results.values()]
        pd.DataFrame(rows).drop(columns=["params"]).to_csv(OUTPUT / "grid.csv", index=False)
        pd.DataFrame({k: v["f1"] for k, v in results.items()}).to_csv(OUTPUT / "grid_f1.csv")
        pd.DataFrame(summary["models"]).T.to_csv(OUTPUT / "finalists_vs_e8.csv")
        (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str),
                                             encoding="utf-8")
        figure(rows, OUTPUT)
        if splits.sha256_file(REPOSITORY / "artifacts/models" / E8[0] / f"{E8[1]}.joblib") != E8_SHA:
            raise rf.ModelError("E8 changed during the run")
        print("E8 checksum unchanged", flush=True)
    except (rf.ModelError, splits.SplitError, nz.SchemaMismatchError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


def figure(rows: list, output: Path) -> None:
    frame = pd.DataFrame(rows).sort_values("macro_f1")
    fig, axes = plt.subplots(1, 2, figsize=(13, 7))
    colors = {"linear_svm": "#2a78d6", "rbf_svm": "#1baf7a", "knn": "#d98a1c"}
    axes[0].barh(frame["name"], frame["macro_f1"] * 100, color=[colors[k] for k in frame["kind"]])
    axes[0].set_xlim(frame["macro_f1"].min() * 90, 100)
    axes[0].set_title("Validation macro F1 (%)", loc="left")
    axes[1].scatter(frame["single_median_ms"], frame["macro_f1"] * 100,
                    c=[colors[k] for k in frame["kind"]])
    axes[1].set_xlabel("one-hand median ms")
    axes[1].set_title("Quality against latency", loc="left")
    for axis in axes:
        axis.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(output / "grid.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
