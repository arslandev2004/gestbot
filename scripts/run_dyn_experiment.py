"""dyn-v1 / dyn-v2 experiment runner (27-class scope). Stages implemented here: preflight, benchmark.

  python scripts/run_dyn_experiment.py preflight
  python scripts/run_dyn_experiment.py benchmark [--workers N]

Uses TRAINING participants only; never opens sealed_test, never opens validation contents, trains
no reported model (the benchmark times representative fits and discards them). Threads are
limited to 1 per process to avoid CPU oversubscription; parallelism is across processes.
Outputs go to artifacts/results/dynamic_experiment/ and are never overwritten.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import ctypes
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "artifacts" / "results" / "dynamic_experiment"


def _guard(event, args):
    if event == "open" and "sealed_test" in str(args[0]).replace("\\", "/").lower():
        raise PermissionError(f"must not open sealed-test content: {args[0]}")


sys.addaudithook(_guard)

import numpy as np  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402

from gesturecontrol.dynamic import dataset as ds  # noqa: E402
from gesturecontrol.dynamic_v2 import experiment as ex  # noqa: E402
from gesturecontrol.dynamic_v2 import freeze as fz  # noqa: E402
from gesturecontrol.dynamic_v2 import training as tr  # noqa: E402

CONFIG = ds.load_config()
DATA_ROOT = ROOT / CONFIG["output"] / "all"
CACHE = ROOT / "data" / "processed" / "dynamic_models"
BACKGROUND = ROOT / "artifacts" / "results" / "dynamic_background" / "dhg_candidates_manifest.csv"


def memory() -> dict:
    class S(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong),
                    ("av", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong),
                    ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
    s = S()
    s.l = ctypes.sizeof(S)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return {"total_gb": round(s.tot / 1e9, 1), "available_gb": round(s.av / 1e9, 1)}


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def preflight() -> dict:
    res = {}
    prereg = json.loads((ROOT / "configs" / "dynamic_models.json").read_text(encoding="utf-8"))
    scope = json.loads((ROOT / "configs" / "dynamic_models_scope27.json").read_text(encoding="utf-8"))
    res["plan_hash"] = {"code": ex.plan()["plan_hash"], "preregistration": prereg["plan_hash"],
                        "scope_addendum_original": scope["original_plan_hash"],
                        "equal": ex.plan()["plan_hash"] == prereg["plan_hash"] == scope["original_plan_hash"]}
    t = time.time()
    kw = {"movement_dir": ROOT / "artifacts" / "results" / "dynamic_movement" / "all", "background_manifest": BACKGROUND}
    v = fz.verify_freeze(DATA_ROOT, CONFIG, ROOT, **kw)
    res["freeze_verify"] = {**v, "seconds": round(time.time() - t, 1)}
    split = ds.split_participants(CONFIG)
    train = np.load(DATA_ROOT / "datasets" / "train.npz")["participant"]
    res["participants"] = {"train_in_dataset": sorted(set(train.tolist())), "equals_split": sorted(set(train.tolist())) == sorted(split["train"]),
                           "validation_or_test_in_train": sorted(set(train.tolist()) & (set(split["validation"]) | set(split["test"])))}
    res["resources"] = {"cpus_logical": os.cpu_count(), **memory(), "disk_free_gb": round(shutil.disk_usage(ROOT).free / 1e9, 1),
                        "python_processes_running": subprocess.run("tasklist", capture_output=True, text=True).stdout.lower().count("python.exe")}
    res["git"] = {"head": git("rev-parse", "HEAD"), "tracked_changes": git("status", "--porcelain", "--untracked-files=no").splitlines()}
    res["scope"] = {"version": scope["scope_version"], "labels": "1..27", "plan_labels": "0..27 (original plan unchanged)"}
    res["ok"] = bool(res["plan_hash"]["equal"] and v["identical"] and res["participants"]["equals_split"]
                     and not res["participants"]["validation_or_test_in_train"])
    return res


def timed_fit(model, cond, Xall, y, p, parts_train, n_trees=None):
    """Time one inner-fold-sized fit and one refit-sized fit with probabilities (discarded)."""
    out = {}
    X = Xall[cond]
    sel = np.isin(p, parts_train)
    for params in tr.grid(model):
        t = time.perf_counter()
        est = tr.make_model(model, params, probability=False, n_trees=n_trees).fit(X[sel], y[sel])
        fit = time.perf_counter() - t
        out[json.dumps(params)] = {"inner_fit_s": fit}
    return out


def one_fit(model, cond, params, Xmat, y, probability):
    t = time.perf_counter()
    est = tr.make_model(model, params, probability=probability).fit(Xmat, y)
    fit = time.perf_counter() - t
    t = time.perf_counter()
    est.predict_proba(Xmat[:81]) if probability or model == "random_forest" else est.predict(Xmat[:81])
    return {"fit_s": fit, "predict81_s": time.perf_counter() - t}


def benchmark(workers: int) -> dict:
    data = tr.load_subset(DATA_ROOT, "train", CACHE)             # train participants only
    gest = data.y > 0
    people = sorted(set(data.participant[gest].tolist()))
    inner_people = people[:9]                                    # ~ an inner-fold training set (9 of 12)
    refit_people = people[:12]                                   # ~ an outer training set
    rows_inner = np.flatnonzero(gest & np.isin(data.participant, inner_people))
    rows_refit = np.flatnonzero(gest & np.isin(data.participant, refit_people))
    res = {"rows": {"inner_fold_train": int(len(rows_inner)), "outer_train": int(len(rows_refit))}, "cells": {}}
    mem0 = memory()
    for cond in ("A", "B"):
        Xi, yi = data.matrix(cond, rows_inner), data.y[rows_inner]
        Xr, yr = data.matrix(cond, rows_refit), data.y[rows_refit]
        for model in ex.MODELS:
            cell = {"width": ex.conditions()[cond].width, "inner": {}, "refit": None}
            for params in tr.grid(model):
                cell["inner"][json.dumps(params)] = one_fit(model, cond, params, Xi, yi, probability=False)
                print(cond, model, params, round(cell["inner"][json.dumps(params)]["fit_s"], 1), "s", flush=True)
            slow = max(tr.grid(model), key=lambda q: cell["inner"][json.dumps(q)]["fit_s"])
            cell["refit"] = one_fit(model, cond, slow, Xr, yr, probability=True)
            cell["refit_params"] = slow
            print(cond, model, "refit(prob)", round(cell["refit"]["fit_s"], 1), "s", flush=True)
            res["cells"][f"{cond}/{model}"] = cell
    # parallel speed-up: the same RF fit three times at once versus once
    Xb, yb = data.matrix("B", rows_inner), data.y[rows_inner]
    p0 = tr.grid("random_forest")[0]
    serial = one_fit("random_forest", "B", p0, Xb, yb, False)["fit_s"]
    res["parallel_test"] = {"workers": workers, "serial_s": serial}
    t = time.perf_counter()
    Parallel(n_jobs=workers)(delayed(one_fit)("random_forest", "B", p0, Xb, yb, False) for _ in range(workers))
    res["parallel_test"]["wall_s_for_workers_fits"] = time.perf_counter() - t
    res["parallel_test"]["efficiency"] = serial * workers / res["parallel_test"]["wall_s_for_workers_fits"]
    res["memory_before"], res["memory_after"] = mem0, memory()
    return res


def estimate(b: dict, outer: int = 13) -> dict:
    """Serial seconds of the full nested schedule per cell; C and D scale from A and B by width."""
    per_cell = {}
    for key, c in b["cells"].items():
        cond, model = key.split("/")
        inner = sum(v["fit_s"] for v in c["inner"].values())
        unit = 4 * inner * (97 / 81) + c["refit"]["fit_s"] + c["refit"]["predict81_s"]   # inner folds are slightly smaller than outer
        unit = 4 * inner + c["refit"]["fit_s"] + c["refit"]["predict81_s"]
        per_cell[key] = {"unit_s": unit, "cell_s": unit * outer}
    for cond, src in (("C", "A"), ("D", "B")):
        for model in ex.MODELS:
            ratio = ex.conditions()[cond].width / ex.conditions()[src].width
            s = per_cell[f"{src}/{model}"]
            per_cell[f"{cond}/{model}"] = {"unit_s": s["unit_s"] * ratio, "cell_s": s["cell_s"] * ratio, "scaled_from": src}
    serial = sum(v["cell_s"] for v in per_cell.values())
    eff = b["parallel_test"]["efficiency"]
    w = b["parallel_test"]["workers"]
    return {"per_cell": per_cell, "serial_hours": serial / 3600, "workers": w, "parallel_efficiency": eff,
            "wall_hours_full_nested": serial / (w * eff) / 3600}


def main() -> int:
    stage = sys.argv[1] if len(sys.argv) > 1 else ""
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{stage}.json"
    if stage not in ("preflight", "benchmark"):
        print(__doc__)
        return 2
    if target.exists():
        print(f"REFUSED: {target} exists; outputs are never overwritten")
        return 2
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 3
    if stage == "preflight":
        res = preflight()
    else:
        res = benchmark(workers)
        res["estimate"] = estimate(res)
    target.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps(res if stage == "preflight" else res["estimate"], indent=1, default=str)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
