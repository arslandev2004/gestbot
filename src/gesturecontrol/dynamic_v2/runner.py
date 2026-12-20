"""Checkpointed stages of the reduced six-cell experiment (conditions A, B x RF, SVM, MLP).

cv         78 units (6 cells x 13 held-out training participants); each unit is saved atomically, so a
           stopped run resumes without repeating finished units
aggregate  metrics, per-class tables, confusion matrices, thresholds (R2 then R3), model selection
validation ONE comparison of the six cells (lock file; fitted on the 13 training participants)
final      the selected cell refitted on train + validation with the frozen configuration

Random Forest uses the fixed setting (no inner search); SVM and MLP use the inner GroupKFold(4).
The sealed test is never read.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from gesturecontrol.dynamic_v2 import experiment as ex
from gesturecontrol.dynamic_v2 import training as tr

CELLS = [(c, m) for m in ("random_forest", "svm", "mlp") for c in ("A", "B")]
RF_FIXED = [{"max_depth": None, "min_samples_leaf": 1}]
CEILINGS = {"r2": 0.05, "r3": 0.05}


def combos_for(model: str):
    return RF_FIXED if model == "random_forest" else None


def cell_name(c: str, m: str) -> str:
    return f"{c}_{m}"


def unit_file(run: Path, c: str, m: str, p: int) -> Path:
    return Path(run) / "units" / f"{cell_name(c, m)}_p{p:02d}.npz"


def write_atomic_npz(path: Path, **arrays) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez(tmp, **arrays)
    os.replace(tmp, path)


def run_unit(run: Path, c: str, m: str, p: int, data: tr.Data, folds: int = 4, n_trees: int | None = None) -> tuple:
    f = unit_file(run, c, m, p)
    if f.exists():
        return (c, m, p, "skipped", 0.0)
    try:
        r = tr.outer_unit(m, c, data, p, folds, n_trees=n_trees, combos=combos_for(m))
    except Exception as error:                                    # reported, never swallowed silently
        return (c, m, p, f"ERROR {type(error).__name__}: {error}", 0.0)
    meta = {k: r[k] for k in ("model", "condition", "held_out", "params", "inner", "classes", "fit_seconds",
                              "total_seconds", "latency_ms")}
    write_atomic_npz(f, proba=r["proba"], y_test=r["y_test"], test_rows=r["test_rows"], candidate_rows=r["candidate_rows"],
                     candidate_proba=r["candidate_proba"], meta=np.array(json.dumps(meta)))
    return (c, m, p, "done", r["total_seconds"])


def load_units(run: Path, c: str, m: str, people: list[int]) -> list[dict]:
    out = []
    for p in people:
        f = unit_file(run, c, m, p)
        if not f.exists():
            raise FileNotFoundError(f"unit missing: {f.name}")
        with np.load(f, allow_pickle=False) as z:
            u = {k: z[k] for k in z.files if k != "meta"}
            u.update(json.loads(str(z["meta"])))
        out.append(u)
    return out


def metrics_from(y, proba, classes) -> dict:
    pred = np.array(classes)[np.asarray(proba).argmax(1)]
    pr, rc, f1, sup = precision_recall_fscore_support(y, pred, labels=tr.LABELS, zero_division=0)
    from sklearn.metrics import accuracy_score, balanced_accuracy_score
    return {"accuracy": float(accuracy_score(y, pred)), "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
            "macro_f1": tr.macro_f1(y, pred), "per_class": {"precision": pr, "recall": rc, "f1": f1, "support": sup},
            "confusion": confusion_matrix(y, pred, labels=tr.LABELS), "pred": pred}


def aggregate_cell(units: list[dict]) -> dict:
    classes = units[0]["classes"]
    y = np.concatenate([u["y_test"] for u in units])
    proba = np.vstack([u["proba"] for u in units])
    cand = np.vstack([u["candidate_proba"] for u in units if len(u["candidate_proba"])])
    pooled = metrics_from(y, proba, classes)
    folds = []
    for u in units:
        mt = tr.unit_metrics(u | {"classes": classes})
        folds.append({"participant": int(u["held_out"]), "n_test": int(len(u["y_test"])), **mt,
                      "latency_ms": float(u["latency_ms"]), "fit_seconds": float(u["fit_seconds"]),
                      "unit_seconds": float(u["total_seconds"]), "params": u["params"]})
    pred = pooled["pred"]
    thr = tr.select_threshold(proba.max(1), pred == y, cand.max(1), CEILINGS["r2"], CEILINGS["r3"])
    return {"folds": folds, "pooled": pooled, "threshold": thr, "n_candidates": int(len(cand)),
            "cand_max_p": cand.max(1), "gest_max_p": proba.max(1), "correct": pred == y}


def bootstrap_se(values: np.ndarray, n: int = 2000, seed: int = 0) -> float:
    rng = np.random.default_rng(seed)
    return float(rng.choice(values, size=(n, len(values)), replace=True).mean(axis=1).std())


def select_cell(summary: dict[str, dict]) -> dict:
    """Preregistered rule: best mean outer macro F1; within one bootstrap SE prefer fewer columns, then latency."""
    best = max(summary, key=lambda k: summary[k]["mean_macro_f1"])
    se = summary[best]["se_macro_f1"]
    floor = summary[best]["mean_macro_f1"] - se
    eligible = [k for k, v in summary.items() if v["mean_macro_f1"] >= floor]
    chosen = sorted(eligible, key=lambda k: (summary[k]["columns"], summary[k]["latency_ms"]))[0]
    return {"best_by_mean": best, "one_se": se, "eligible": eligible, "selected": chosen,
            "rule": "highest mean outer macro F1; cells within one bootstrap SE prefer fewer columns, then lower latency"}


def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "x", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def aggregate(run: Path, people: list[int]) -> dict:
    run = Path(run)
    out = run / "cv_results"
    out.mkdir(exist_ok=False)
    summary, fold_rows, per_class_rows, cell_rows = {}, [], [], []
    for c, m in CELLS:
        a = aggregate_cell(load_units(run, c, m, people))
        key = cell_name(c, m)
        f1 = np.array([f["macro_f1"] for f in a["folds"]])
        summary[key] = {"condition": c, "model": m, "columns": ex.conditions()[c].width, "participants": len(f1),
                        "mean_macro_f1": float(f1.mean()), "sd_macro_f1": float(f1.std(ddof=1)), "se_macro_f1": bootstrap_se(f1),
                        "pooled_macro_f1": a["pooled"]["macro_f1"], "pooled_accuracy": a["pooled"]["accuracy"],
                        "pooled_balanced_accuracy": a["pooled"]["balanced_accuracy"],
                        "latency_ms": float(np.mean([f["latency_ms"] for f in a["folds"]])),
                        "mean_fit_seconds": float(np.mean([f["fit_seconds"] for f in a["folds"]])),
                        "total_unit_seconds": float(np.sum([f["unit_seconds"] for f in a["folds"]])),
                        "threshold": a["threshold"], "candidate_windows": a["n_candidates"],
                        "candidate_false_activation_at_0": float((a["cand_max_p"] >= 0).mean()),
                        "chosen_params": [f["params"] for f in a["folds"]]}
        for f in a["folds"]:
            fold_rows.append({"condition": c, "model": m, "fold_participant": f["participant"], "n_test": f["n_test"],
                              "accuracy": f["accuracy"], "balanced_accuracy": f["balanced_accuracy"], "macro_f1": f["macro_f1"],
                              "latency_ms": f["latency_ms"], "background_false_activation_rate": ""})
        pc = a["pooled"]["per_class"]
        for i, k in enumerate(tr.LABELS):
            per_class_rows.append({"condition": c, "model": m, "class": f"class_{k:02d}", "precision": pc["precision"][i],
                                   "recall": pc["recall"][i], "f1": pc["f1"][i], "support": int(pc["support"][i])})
        np.savetxt(out / f"confusion_{key}.csv", a["pooled"]["confusion"], fmt="%d", delimiter=",")
        np.savez(out / f"oof_scores_{key}.npz", gest_max_p=a["gest_max_p"], correct=a["correct"], cand_max_p=a["cand_max_p"])
    write_csv(out / "fold_metrics.csv", fold_rows)
    write_csv(out / "per_class_metrics.csv", per_class_rows)
    cell_rows = [{k: v for k, v in s.items() if k not in ("threshold", "chosen_params")} | {"cell": n}
                 for n, s in summary.items()]
    write_csv(out / "cell_summary.csv", cell_rows)
    selection = select_cell(summary)
    paired = {}
    for m in ("random_forest", "svm", "mlp"):
        from gesturecontrol.dynamic_v2 import evaluation as ev
        fa = [r for r in fold_rows if r["condition"] == "A" and r["model"] == m]
        fb = [r for r in fold_rows if r["condition"] == "B" and r["model"] == m]
        paired[m] = ev.paired_participant_bootstrap([r["fold_participant"] for r in fa], [r["macro_f1"] for r in fa],
                                                    [r["macro_f1"] for r in fb])
    (out / "summary.json").write_text(json.dumps({"cells": summary, "selection": selection, "paired_B_minus_A_macro_f1": paired,
                                                  "ceilings": CEILINGS, "note": "candidate-based rates are not proof of real-world background rejection"},
                                                 indent=1, default=str), encoding="utf-8")
    return {"cells": summary, "selection": selection, "paired": paired}


# ------------------------------------------------------------------ model artefacts

def contract(cond: str, model: str, params: dict, threshold: dict | None, run_hash: str, extra: dict) -> dict:
    c = ex.conditions()[cond].contract()
    return {**c, "scope": "27-class-v1", "classes": tr.LABELS, "model": model, "params": params, "threshold": threshold,
            "run_plan_hash": run_hash, "preprocessing": "robust clip (IQR, 5.0) then standard scaling, fitted on the training rows (RF: none)",
            "input": "32 steps x columns flattened step-major; dyn-v1 stored features for A, dyn-v2 build_sequence columns for B",
            "decision": "accept when max class probability >= threshold, else reject; rejected never maps to a command",
            "not_for_use": "no class has a verified name or approved command mapping; no sealed-test evaluation yet", **extra}


def save_model(folder: Path, name: str, est, meta: dict) -> dict:
    import joblib
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.joblib"
    if path.exists():
        raise FileExistsError(path)
    joblib.dump(est, path)
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    meta = {**meta, "model_file": path.name, "model_sha256": h, "bytes": path.stat().st_size}
    (folder / f"{name}.contract.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    return meta


def fit_cell(c: str, m: str, data: tr.Data, rows: np.ndarray, folds: int = 4, n_trees: int | None = None):
    X, y, g = data.matrix(c, rows), data.y[rows], data.participant[rows]
    t0 = time.perf_counter()
    params, table = tr.inner_select(m, X, y, g, folds, n_trees, combos_for(m))
    t1 = time.perf_counter()
    est = tr.make_model(m, params, probability=True, n_trees=n_trees).fit(X, y)
    return est, params, table, {"search_seconds": t1 - t0, "fit_seconds": time.perf_counter() - t1}


def validation_cell(run: Path, c: str, m: str, train: tr.Data, val: tr.Data, threshold: dict, run_hash: str) -> dict:
    gt = np.flatnonzero(train.y > 0)
    est, params, table, times = fit_cell(c, m, train, gt)
    gv = np.flatnonzero(val.y > 0)
    cv_ = np.flatnonzero(val.y == 0)
    proba = est.predict_proba(val.matrix(c, gv))
    cp = est.predict_proba(val.matrix(c, cv_)) if len(cv_) else np.zeros((0, 27))
    classes = est.classes_.tolist()
    mt = metrics_from(val.y[gv], proba, classes)
    t0 = time.perf_counter()
    for i in range(min(20, len(gv))):
        est.predict_proba(val.matrix(c, gv[i:i + 1]))
    lat = (time.perf_counter() - t0) / min(20, len(gv)) * 1000
    pred = mt["pred"]
    res = {"cell": cell_name(c, m), "condition": c, "model": m, "params": params, "inner": table, **times, "latency_ms": lat,
           "accuracy": mt["accuracy"], "balanced_accuracy": mt["balanced_accuracy"], "macro_f1": mt["macro_f1"]}
    people = sorted(set(val.participant[gv].tolist()))
    res["by_participant"] = {int(p): tr.macro_f1(val.y[gv][val.participant[gv] == p], pred[val.participant[gv] == p]) for p in people}
    t = threshold.get("threshold") if threshold.get("qualifies") else None
    res["threshold"] = threshold
    if t is not None:
        acc = proba.max(1) >= t
        res["at_threshold"] = {"coverage": float(acc.mean()), "wrong_command_rate": float((pred[acc] != val.y[gv][acc]).mean()) if acc.any() else None,
                               "candidate_false_activation": float((cp.max(1) >= t).mean()) if len(cp) else None,
                               "candidates": int(len(cp)),
                               "note": "validation candidates are unverified; not proof of real-world background rejection"}
    else:
        res["at_threshold"] = {"note": "no threshold qualified on training out-of-fold data; nothing would be accepted"}
    np.savetxt(Path(run) / "validation" / f"confusion_{cell_name(c, m)}.csv", mt["confusion"], fmt="%d", delimiter=",")
    pc = mt["per_class"]
    res["per_class"] = [{"class": f"class_{k:02d}", "precision": float(pc["precision"][i]), "recall": float(pc["recall"][i]),
                         "f1": float(pc["f1"][i]), "support": int(pc["support"][i])} for i, k in enumerate(tr.LABELS)]
    save_model(Path(run) / "models", f"validation_{cell_name(c, m)}", est,
               contract(c, m, params, threshold, run_hash, {"fitted_on": "13 training participants", **times}))
    return res
