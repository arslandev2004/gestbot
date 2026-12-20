"""Reduced six-cell experiment (A, B x RF/SVM/MLP). Stages: cv, aggregate, validation, final.

  python scripts/run_reduced6.py cv [--workers 4]            resumable; finished units are skipped
  python scripts/run_reduced6.py aggregate                   after cv; writes cv_results/ once
  python scripts/run_reduced6.py validation                  ONE comparison of the six cells (lock file)
  python scripts/run_reduced6.py final                       selected cell on train + validation

Sealed test: never read (audit hook). Models and results are NOT committed (artifacts/ is ignored).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ["PYTHONWARNINGS"] = "ignore"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _guard(event, args):
    if event == "open" and "sealed_test" in str(args[0]).replace("\\", "/").lower():
        raise PermissionError(f"must not open sealed-test content: {args[0]}")


sys.addaudithook(_guard)

import numpy as np  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402

from gesturecontrol.dynamic import dataset as ds  # noqa: E402
from gesturecontrol.dynamic_v2 import runner as rn  # noqa: E402
from gesturecontrol.dynamic_v2 import training as tr  # noqa: E402

CONFIG = ds.load_config()
DATA_ROOT = ROOT / CONFIG["output"] / "all"
CACHE = ROOT / "data" / "processed" / "dynamic_models"
RUN = ROOT / "artifacts" / "results" / "dynamic_experiment" / "run_reduced6"
SCOPE = json.loads((ROOT / "configs" / "dynamic_models_scope27.json").read_text(encoding="utf-8"))
SCHEDULE = json.loads((ROOT / "configs" / "dynamic_schedule_reduced6.json").read_text(encoding="utf-8"))
RUN_HASH = tr.run_plan_hash(SCOPE, SCHEDULE)
PEOPLE = sorted(ds.split_participants(CONFIG)["train"])


def start_run() -> None:
    RUN.mkdir(parents=True, exist_ok=True)
    f = RUN / "run.json"
    meta = {"run_plan_hash": RUN_HASH, "plan_hash": tr.ex.plan()["plan_hash"], "scope": SCOPE["scope_version"],
            "schedule": SCHEDULE["schedule"], "participants": PEOPLE, "seed": tr.SEED}
    if f.exists():
        if json.loads(f.read_text()) | {} != json.loads(f.read_text()) or json.loads(f.read_text())["run_plan_hash"] != RUN_HASH:
            raise SystemExit("REFUSED: run folder belongs to a different plan/schedule")
    else:
        f.write_text(json.dumps({**meta, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}, indent=1), encoding="utf-8")


def stage_cv(workers: int) -> int:
    start_run()
    data = tr.load_subset(DATA_ROOT, "train", CACHE)
    assert set(data.participant.tolist()) == set(PEOPLE)
    t0 = time.time()
    for c, m in rn.CELLS:
        t1 = time.time()
        todo = [p for p in PEOPLE if not rn.unit_file(RUN, c, m, p).exists()]
        results = Parallel(n_jobs=workers)(delayed(rn.run_unit)(RUN, c, m, p, data) for p in todo)
        errors = [r for r in results if r[3].startswith("ERROR")]
        if errors:
            print("ERRORS", errors, flush=True)
            return 1
        units = rn.load_units(RUN, c, m, PEOPLE)
        f1 = [tr.unit_metrics(u | {"classes": u["classes"]})["macro_f1"] for u in units]
        print(f"[{time.strftime('%H:%M:%S')}] cell {c}/{m} finished: {len(todo)} units run, "
              f"mean participant macro F1 {np.mean(f1):.3f}  ({time.time() - t1:.0f}s; total {time.time() - t0:.0f}s)", flush=True)
    return 0


def stage_aggregate() -> int:
    res = rn.aggregate(RUN, PEOPLE)
    for k, s in res["cells"].items():
        print(f"{k:22s} macroF1 {s['mean_macro_f1']:.3f} (SE {s['se_macro_f1']:.3f}) acc {s['pooled_accuracy']:.3f} "
              f"bal {s['pooled_balanced_accuracy']:.3f} thr {s['threshold'].get('threshold')} qualifies {s['threshold']['qualifies']}")
    print("selection:", json.dumps(res["selection"]))
    return 0


def stage_validation(workers: int) -> int:
    lock = RUN / "validation_look.json"
    if lock.exists() and "--resume-validation" not in sys.argv:
        print("REFUSED: the single validation comparison was already started; no second look")
        return 2
    summary = json.loads((RUN / "cv_results" / "summary.json").read_text())
    if not lock.exists():
        lock.write_text(json.dumps({"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "run_plan_hash": RUN_HASH,
                                    "cells": [rn.cell_name(*c) for c in rn.CELLS]}), encoding="utf-8")
    (RUN / "validation").mkdir(exist_ok=True)
    train = tr.load_subset(DATA_ROOT, "train", CACHE)
    val = tr.load_subset(DATA_ROOT, "validation", CACHE)
    todo = [c for c in rn.CELLS if not (RUN / "validation" / f"{rn.cell_name(*c)}.json").exists()]
    jobs = [delayed(rn.validation_cell)(RUN, c, m, train, val, summary["cells"][rn.cell_name(c, m)]["threshold"], RUN_HASH) for c, m in todo]
    for (c, m), res in zip(todo, Parallel(n_jobs=min(workers, len(todo)))(jobs)):
        (RUN / "validation" / f"{rn.cell_name(c, m)}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        print(f"validation {c}/{m}: macro F1 {res['macro_f1']:.3f} acc {res['accuracy']:.3f} bal {res['balanced_accuracy']:.3f} "
              f"fit {res['fit_seconds']:.0f}s latency {res['latency_ms']:.1f} ms", flush=True)
    return 0


def stage_final() -> int:
    sel = json.loads((RUN / "cv_results" / "summary.json").read_text())
    key = sel["selection"]["selected"]
    c, m = key.split("_", 1)
    threshold = sel["cells"][key]["threshold"]
    train = tr.load_subset(DATA_ROOT, "train", CACHE)
    val = tr.load_subset(DATA_ROOT, "validation", CACHE)
    both = tr.Data(np.concatenate([train.X1, val.X1]), np.concatenate([train.X2, val.X2]), np.concatenate([train.y, val.y]),
                   np.concatenate([train.participant, val.participant]), np.concatenate([train.key, val.key]))
    rows = np.flatnonzero(both.y > 0)
    est, params, table, times = rn.fit_cell(c, m, both, rows)
    meta = rn.contract(c, m, params, threshold, RUN_HASH, {"fitted_on": "17 participants (train + validation), gesture windows only",
                                                           "participants": sorted(set(both.participant[rows].tolist())), **times,
                                                           "selected_by": sel["selection"]})
    out = rn.save_model(RUN / "models", f"final_{key}", est, meta)
    print("final model", out["model_file"], out["model_sha256"][:16], times)
    return 0


def main() -> int:
    stage = sys.argv[1] if len(sys.argv) > 1 else ""
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    return {"cv": lambda: stage_cv(workers), "aggregate": stage_aggregate, "validation": lambda: stage_validation(workers),
            "final": stage_final}.get(stage, lambda: print(__doc__) or 2)()


if __name__ == "__main__":
    raise SystemExit(main())
