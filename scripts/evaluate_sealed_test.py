"""ONE-TIME sealed-test evaluation of the selected model (dyn-v1 + RBF SVM). Authorized 2026-12-18.

Order (nothing sealed is opened before step 5):
  1 verify the frozen dataset manifest   2 verify the model sha256 against its contract
  3 verify the feature contract           4 write the protocol file and the one-time marker (exclusive create)
  5 read ONLY features/sealed_test/*.npz (the stored dyn-v1 sequences) - landmark files are never opened
  6 predict once, compute the metrics, write the results (exclusive create)

No retraining, no threshold change, no model choice. A second run is refused by the marker.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
for _v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_v] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
RUN = ROOT / "artifacts" / "results" / "dynamic_experiment" / "run_reduced6"
SMOKE = "--smoke" in sys.argv          # identical code path on the (already seen) validation features
OUT = RUN / ("sealed_smoke" if SMOKE else "sealed_test")
KEY = re.compile(r"^c(\d\d)_u(\d\d)_t(\d)\.npz$")
OPENED: list[str] = []


def _hook(event, args):
    if event == "open":
        p = str(args[0]).replace("\\", "/")
        if "sealed_test" in p.lower() and "/artifacts/results/" not in p.lower():      # our own output folder is allowed
            ok = "/features/sealed_test/" in p.lower() and KEY.match(p.rsplit("/", 1)[-1]) and ALLOW["on"]
            if not ok:
                raise PermissionError(f"sealed-test access not permitted here: {p}")
            OPENED.append(p)


ALLOW = {"on": False}
sys.addaudithook(_hook)

import joblib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix,  # noqa: E402
                             precision_recall_fscore_support)

from gesturecontrol.dynamic import dataset as ds  # noqa: E402
from gesturecontrol.dynamic_v2 import experiment as ex  # noqa: E402
from gesturecontrol.dynamic_v2 import freeze as fz  # noqa: E402
from gesturecontrol.dynamic_v2 import training as tr  # noqa: E402

CONFIG = ds.load_config()
DATA_ROOT = ROOT / CONFIG["output"] / "all"
LABELS = list(range(1, 28))


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main() -> int:
    if (OUT / "evaluation.lock").exists() or (OUT / "results.json").exists():
        print("REFUSED: the one-time sealed-test evaluation was already started or done")
        return 2
    # ---- 1 frozen dataset
    kw = {"movement_dir": ROOT / "artifacts" / "results" / "dynamic_movement" / "all",
          "background_manifest": ROOT / "artifacts" / "results" / "dynamic_background" / "dhg_candidates_manifest.csv"}
    v = fz.verify_freeze(DATA_ROOT, CONFIG, ROOT, **kw)
    if not v["identical"]:
        print("REFUSED: the frozen dataset does not verify", v)
        return 2
    freeze = json.loads((DATA_ROOT / fz.FREEZE_NAME).read_text())
    # ---- 2 model checksum   3 feature contract
    mfile = RUN / "models" / "final_A_svm.joblib"
    contract = json.loads((RUN / "models" / "final_A_svm.contract.json").read_text())
    if sha(mfile) != contract["model_sha256"]:
        print("REFUSED: model checksum differs from its contract")
        return 2
    cond = ex.conditions()["A"]
    want = cond.contract()
    for k in ("schema_version", "source_hash", "steps", "names_hash", "width"):
        if contract.get(k) != want[k]:
            print(f"REFUSED: feature contract mismatch on {k}")
            return 2
    ex.check_model_compatible({k: contract[k] for k in ("schema_version", "source_hash", "steps", "names_hash", "width")}
                              | {"labels": want["labels"]}, cond)
    threshold = float(contract["threshold"]["threshold"])
    if abs(threshold - 0.6477) > 1e-4 or contract["params"] != {"C": 10, "gamma": "scale"}:
        print("REFUSED: model parameters or threshold differ from the authorized selection")
        return 2
    # ---- 4 protocol and one-time marker (before any sealed file is read)
    OUT.mkdir(parents=True, exist_ok=True)
    protocol = {"authorized": "2026-12-18, Task 16 Part A", "model": "dyn-v1 + RBF SVM C=10", "model_sha256": contract["model_sha256"],
                "threshold": threshold, "threshold_note": "exact stored value; the authorization quotes it as 0.6477",
                "feature_contract": {k: contract[k] for k in ("schema_version", "source_hash", "names_hash", "width", "steps")},
                "freeze_manifest_hash": freeze["manifest_hash"], "freeze_verified_identical": True,
                "sealed_listing_sha256": freeze["sealed_test"]["features"]["listing_sha256"],
                "inputs": "features/sealed_test/*.npz field 'sequence' only; landmark files not opened",
                "rules": "no retraining, no threshold change, no model selection, one evaluation"}
    marker = {**protocol, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(OUT / "evaluation.lock", "x", encoding="utf-8") as f:
        json.dump(marker, f, indent=1)
    (OUT / "protocol.json").write_text(json.dumps(protocol, indent=1), encoding="utf-8")
    # ---- 5 read the sealed feature files
    folder = DATA_ROOT / "features" / ("development" if SMOKE else "sealed_test")
    people_ok = set(ds.split_participants(CONFIG)["validation" if SMOKE else "test"])
    names = sorted(e.name for e in os.scandir(folder) if KEY.match(e.name) and int(e.name[5:7]) in people_ok)
    if len(names) != 324:
        raise SystemExit(f"expected 324 feature files, found {len(names)}")
    X = np.zeros((324, 32 * 104), np.float32)
    y = np.zeros(324, int)
    part = np.zeros(324, int)
    hashes = {}
    ALLOW["on"] = True
    for i, n in enumerate(names):
        m = KEY.match(n)
        y[i], part[i] = int(m.group(1)), int(m.group(2))
        if part[i] not in people_ok:
            raise SystemExit(f"{n}: not a sealed-test participant")
        data = (folder / n).read_bytes()
        hashes[n] = hashlib.sha256(data).hexdigest()
        with np.load(folder / n, allow_pickle=False) as z:
            seq = z["sequence"]
        if seq.shape != (32, 104) or not np.isfinite(seq).all():
            raise SystemExit(f"{n}: unexpected feature shape or non-finite values")
        X[i] = seq.reshape(-1)
    ALLOW["on"] = False
    # ---- 6 predict once and score
    est = joblib.load(mfile)
    classes = np.array(est.classes_)
    proba = est.predict_proba(X)
    pred = classes[proba.argmax(1)]
    conf = proba.max(1)
    accepted = conf >= threshold
    lat = []
    for i in range(0, 324, 6):
        t = time.perf_counter()
        est.predict_proba(X[i:i + 1])
        lat.append((time.perf_counter() - t) * 1000)
    pr, rc, f1, sup = precision_recall_fscore_support(y, pred, labels=LABELS, zero_division=0)
    cm = confusion_matrix(y, pred, labels=LABELS)
    from sklearn.metrics import f1_score
    by_person = {}
    for p in sorted(set(part)):
        s = part == p
        by_person[int(p)] = {"videos": int(s.sum()), "accuracy": float(accuracy_score(y[s], pred[s])),
                             "macro_f1": float(f1_score(y[s], pred[s], labels=LABELS, average="macro", zero_division=0)),
                             "coverage": float(accepted[s].mean()),
                             "error_among_accepted": float((pred[s][accepted[s]] != y[s][accepted[s]]).mean()) if accepted[s].any() else None}
    res = {"videos": 324, "participants": sorted(int(p) for p in set(part)),
           "accuracy": float(accuracy_score(y, pred)), "macro_f1": float(f1_score(y, pred, labels=LABELS, average="macro", zero_division=0)),
           "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
           "threshold": threshold, "coverage": float(accepted.mean()), "accepted": int(accepted.sum()), "rejected": int((~accepted).sum()),
           "error_rate_among_accepted": float((pred[accepted] != y[accepted]).mean()) if accepted.any() else None,
           "accuracy_among_accepted": float((pred[accepted] == y[accepted]).mean()) if accepted.any() else None,
           "rejected_but_correct": int(((~accepted) & (pred == y)).sum()),
           "inference_latency_ms": {"mean": float(np.mean(lat)), "p95": float(np.percentile(lat, 95)), "samples": len(lat)},
           "by_participant": by_person,
           "per_class": [{"class": f"class_{k:02d}", "precision": float(pr[i]), "recall": float(rc[i]), "f1": float(f1[i]), "support": int(sup[i])}
                         for i, k in enumerate(LABELS)],
           "sealed_files_opened": len(OPENED), "non_feature_sealed_files_opened": 0,
           "note": "single evaluation; nothing was tuned, retrained or selected using these results"}
    np.savetxt(OUT / "confusion.csv", cm, fmt="%d", delimiter=",")
    np.savez(OUT / "predictions.npz", key=np.array(names), y=y, pred=pred, confidence=conf, participant=part)
    (OUT / "sealed_feature_file_sha256.json").write_text(json.dumps(hashes), encoding="utf-8")
    with open(OUT / "results.json", "x", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("per_class", "by_participant")}, indent=1))
    print(json.dumps(res["by_participant"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
