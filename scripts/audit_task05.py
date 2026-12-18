"""Task 05 final audit (read-only). Trains nothing, modifies nothing, never opens sealed_test.

An audit hook refuses any open() under sealed_test and records every file this run opens, so
the "no sealed-test contents" result is evidence from this run. Sealed files are only listed
(names, sizes, times via os.scandir/stat). Output: artifacts/results/dynamic_task05_audit/
(new; refuses to overwrite). Usage: python scripts/audit_task05.py [--md5]
"""
from __future__ import annotations

import csv
import ctypes
import hashlib
import json
import os
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "artifacts" / "results" / "dynamic_task05_audit"
OPENED: list[str] = []


def hook(event, args):
    if event == "open":
        p = str(args[0]).replace("\\", "/")
        if "sealed_test" in p.lower():
            raise PermissionError(f"audit must not open sealed-test content: {p}")
        OPENED.append(p)


sys.addaudithook(hook)

import numpy as np  # noqa: E402

from gesturecontrol.dynamic import dataset as ds  # noqa: E402
from gesturecontrol.dynamic import features as v1  # noqa: E402
from gesturecontrol.dynamic_v2 import experiment as ex  # noqa: E402
from gesturecontrol.dynamic_v2 import features as f2  # noqa: E402
from gesturecontrol.dynamic_v2 import schema as sc  # noqa: E402

CFG = ds.load_config()
SPLIT = ds.split_participants(CFG)
OWNER = {p: s for s, ps in SPLIT.items() for p in ps}
ALL = ROOT / CFG["output"] / "all"
DS = ALL / "datasets"
MOV = ROOT / "artifacts" / "results" / "dynamic_movement" / "all"
RESULTS: list[dict] = []


def check(n, name, ok, detail):
    RESULTS.append({"n": n, "check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    try:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    if OUT.exists():
        print("REFUSED: output folder exists; outputs are never overwritten")
        return 2
    t0 = time.time()
    summary = json.loads((DS / "dataset.json").read_text())["summary"]
    run_json = json.loads((ALL / "run.json").read_text())

    # ---- 1 datasets
    facts, bad = {}, []
    arr = {}
    for s in ("train", "validation"):
        with np.load(DS / f"{s}.npz", allow_pickle=False) as z:
            a = {k: z[k] for k in z.files}
        arr[s] = a
        n = len(a["y"])
        if a["X"].shape != (n, 32, 104) or a["X"].dtype != np.float32:
            bad.append(f"{s}: X {a['X'].shape} {a['X'].dtype}")
        if not np.isfinite(a["X"]).all():
            bad.append(f"{s}: non-finite X")
        if not (set(a["y"].tolist()) <= set(range(28))):
            bad.append(f"{s}: labels outside 0..27")
        got = dict(sorted(Counter(a["y"].tolist()).items()))
        want = {int(k): v for k, v in summary[s]["per_class"].items()}
        if got != want:
            bad.append(f"{s}: class counts differ from dataset.json")
        digest = sha(DS / f"{s}.npz")
        if digest != summary[s]["sha256"]:
            bad.append(f"{s}: sha256 differs from dataset.json")
        facts[s] = {"rows": n, "gestures": int((a["y"] > 0).sum()), "no_gesture": int((a["y"] == 0).sum()),
                    "sha256": digest}
        rows = list(csv.DictReader(open(DS / f"{s}_manifest.csv", newline="")))
        if len(rows) != n or [r["key"] for r in rows] != a["key"].tolist() \
                or [int(r["label"]) for r in rows] != a["y"].tolist():
            bad.append(f"{s}: manifest does not match arrays")
        facts[s]["manifest_sha256"] = sha(DS / f"{s}_manifest.csv")
        arr[s]["rows"] = rows
    want_counts = {"train": (1053, 446), "validation": (324, 98)}
    for s, (g, z0) in want_counts.items():
        if (facts[s]["gestures"], facts[s]["no_gesture"]) != (g, z0):
            bad.append(f"{s}: counts {facts[s]['gestures']}/{facts[s]['no_gesture']} != reported {g}/{z0}")
    check(1, "Datasets: shapes, dtype, finite, labels, counts, sha256, manifests", not bad, bad or facts)

    # ---- 2 participant separation
    bad = []
    pt, pv = set(arr["train"]["participant"].tolist()), set(arr["validation"]["participant"].tolist())
    if pt != set(SPLIT["train"]) or pv != set(SPLIT["validation"]):
        bad.append("dataset participants differ from the frozen split")
    if pt & pv or (pt | pv) & set(SPLIT["test"]):
        bad.append("participant overlap or test participant present")
    for s in ("train", "validation"):
        if any(r["subset"] != s for r in arr[s]["rows"]):
            bad.append(f"{s}: a row carries another subset")
        if any(OWNER[int(p)] != s for p in arr[s]["participant"]):
            bad.append(f"{s}: a participant belongs elsewhere")
    ledger = list(csv.DictReader(open(ALL / "videos.csv", newline="")))
    if any(OWNER[int(r["participant"])] != r["subset"] for r in ledger):
        bad.append("ledger subset disagrees with the split")
    check(2, "Participant separation (train/validation/test)", not bad,
          bad or {"train": sorted(pt), "validation": sorted(pv), "test_in_datasets": []})

    # ---- 3 sealed test untouched by this audit; static evidence for the rest
    sealed = {}
    for kind in ("landmarks", "features"):
        entries = sorted(e.name for e in os.scandir(ALL / kind / "sealed_test"))
        sealed[kind] = len(entries)
    mt = [e.stat().st_mtime for kind in ("landmarks", "features") for e in os.scandir(ALL / kind / "sealed_test")]
    ended = (ALL / "run.json").stat().st_mtime
    sealed_opened = [p for p in OPENED if "sealed_test" in p.lower()]
    sealed_ok = (not sealed_opened and sealed == {"landmarks": 324, "features": 324} and max(mt) <= ended)
    check(3, "No sealed-test contents accessed (this audit)", sealed_ok,
          {"sealed_files_listed": sealed, "opens_of_sealed_paths_this_run": len(sealed_opened),
           "newest_sealed_mtime_not_after_run_json": max(mt) <= ended,
           "limit": "Windows keeps no reliable access time and earlier scripts cannot be replayed, so past accesses "
                    "rest on the audit guards in those scripts (static check recorded in the report), not on proof."})

    # ---- 4 dimensions and schema consistency / 5 v1-v2 compatibility on every development file
    dev = sorted(e.name for e in os.scandir(ALL / "landmarks" / "development"))
    mism = v2fail = nonfinite = shape_bad = compat_bad = 0
    names_ok = list(v1.NAMES) == list(json.loads((DS / "dataset.json").read_text())["schema"]["names"]) \
        == run_json["features"]["names"]
    legacy = f2.V2Config(resampling="nearest", velocity="step_interval")
    detail_fail = []
    for n in dev:
        with np.load(ALL / "features" / "development" / n, allow_pickle=False) as z:
            stored = z["sequence"]
        with np.load(ALL / "landmarks" / "development" / n, allow_pickle=False) as z:
            a = {k: z[k] for k in z.files}
        first, last = (int(v) for v in a["segment"])
        if stored.shape != (32, 104):
            shape_bad += 1
        nonfinite += int(not np.isfinite(stored).all())
        again, _ = v1.segment_features(a, first, last)
        if not np.allclose(stored, again, rtol=1e-5, atol=1e-5):
            mism += 1
            detail_fail.append(n)
        try:
            new = f2.build_sequence(a, first, last)
            if new.values.shape != (32, 144) or not np.isfinite(new.values).all():
                v2fail += 1
            old = f2.build_v1_compatible(a, first, last, legacy)
            if not np.allclose(old.values[:, :104], stored, rtol=1e-5, atol=1e-5):
                compat_bad += 1
        except Exception:
            v2fail += 1
    check(4, "Feature dimensions and schema consistency (all development files, datasets, run.json)",
          names_ok and not shape_bad and not nonfinite and not mism,
          {"development_files": len(dev), "wrong_shape": shape_bad, "non_finite": nonfinite,
           "stored_differs_from_recomputed": mism, "names_equal_in_code_dataset_run_json": names_ok,
           "examples": detail_fail[:5]})
    check(5, "dyn-v1 / dyn-v2 compatibility (all development files)", not v2fail and not compat_bad,
          {"v2_build_failures_or_nonfinite": v2fail, "v2_legacy_mode_differs_from_stored_v1": compat_bad,
           "v1_schema_hash": ex.v1_schema_hash(), "v2_schema_hash": sc.schema_hash(),
           "plan_hash": ex.plan()["plan_hash"]})

    # ---- 6 manifest and checksums
    bad = []
    keys = [r["key"] for r in ledger]
    if len(ledger) != 1701 or len(set(keys)) != 1701:
        bad.append(f"ledger rows {len(ledger)}, unique {len(set(keys))}")
    sub = Counter(r["subset"] for r in ledger)
    if dict(sub) != {"train": 1053, "validation": 324, "test": 324}:
        bad.append(f"ledger subsets {dict(sub)}")
    size_bad = 0
    for r in ledger:
        folder = "sealed_test" if r["subset"] == "test" else "development"
        for kind, col in (("landmarks", "landmark_bytes"), ("features", "feature_bytes")):
            f = ALL / kind / folder / f"{r['key']}.npz"
            if not f.is_file() or f.stat().st_size != int(r[col]):
                size_bad += 1
    if size_bad:
        bad.append(f"{size_bad} files missing or with a size different from the ledger")
    if sum(int(r["detector_errors"]) for r in ledger):
        bad.append("ledger records detector errors")
    if any(int(r["frames"]) != int(r["expected_frames"]) for r in ledger):
        bad.append("some videos have unexpected frame counts")
    timing = ROOT / CFG["dataset"]["timing"]
    manifest = {"ledger_sha256": sha(ALL / "videos.csv"), "run_json_sha256": sha(ALL / "run.json"),
                "timing_csv_sha256": sha(timing), "archive_md5_recorded": run_json["dataset"]["archive_md5"],
                "archive_size_matches": (ROOT / CFG["dataset"]["archive"]).stat().st_size
                == run_json["dataset"]["archive_bytes"]}
    if "--md5" in sys.argv:
        h = hashlib.md5()
        with open(ROOT / CFG["dataset"]["archive"], "rb") as f:
            for b in iter(lambda: f.read(1 << 24), b""):
                h.update(b)
        manifest["archive_md5_computed"] = h.hexdigest()
        if h.hexdigest() != run_json["dataset"]["archive_md5"]:
            bad.append("archive md5 differs from the recorded value")
    else:
        manifest["archive_md5_computed"] = "not computed in this run (use --md5; 22.9 GB)"
    if not manifest["archive_size_matches"]:
        bad.append("archive size differs from run.json")
    check(6, "Extraction manifest (ledger, sizes, run.json) and checksums", not bad, bad or manifest)

    # ---- 7 freeze without overwriting
    freeze_script = ROOT / "scripts" / "freeze_dynamic_dataset.py"
    free_gb = shutil.disk_usage(ROOT).free / 1e9
    blockers = []
    if not freeze_script.exists():
        blockers.append("scripts/freeze_dynamic_dataset.py does not exist yet (F1)")
    if (ALL / "dataset_freeze.json").exists():
        blockers.append("dataset_freeze.json already exists")
    if not (ALL / "tmp").is_dir() or any(os.scandir(ALL / "tmp")):
        blockers.append("tmp is missing or not empty")
    check(7, "Dataset can be frozen without overwriting anything", False,
          {"safe_to_freeze_data": not (ALL / "dataset_freeze.json").exists() and not any(os.scandir(ALL / "tmp")),
           "free_disk_gb": round(free_gb, 1), "blockers": blockers,
           "note": "FAIL means 'not yet performable': the data are ready, the freeze tool is not written."})

    # ---- 8 background provenance
    ng = [r for r in arr["train"]["rows"] + arr["validation"]["rows"] if r["kind"] == "no_gesture"]
    led = {r["key"]: r for r in ledger}
    margin_viol = 0
    for r in ng:
        L = led[r["key"]]
        s0, s1 = int(L["segment_first"]), int(L["segment_last"])
        a, b = int(r["first"]), int(r["last"])
        if not (b < s0 - 9 or a > s1 + 9):          # 300 ms at 30 fps
            margin_viol += 1
    speeds = np.array([float(r["speed_p50"]) for r in ng])
    gest = np.array([float(r["speed_p50"]) for r in arr["train"]["rows"] if r["kind"] == "gesture"])
    cols = list(arr["train"]["rows"][0])
    prov_cols = {"how_identified", "limitations", "confirmation", "consent_ref"} & set(cols)
    check(8, "Background examples have sufficient provenance for classifier training", False,
          {"no_gesture_windows": len(ng), "source": "DHG outside the annotated span, chosen by rule in analyze_dynamic build",
           "outside_annotation_with_300ms_margin": margin_viol == 0, "margin_violations": margin_viol,
           "provenance_columns_in_manifest": sorted(prov_cols),
           "reviewed_by_a_person": 0, "consented_recordings": 0,
           "median_wrist_speed_p50_no_gesture": float(np.median(speeds)),
           "median_wrist_speed_p50_gestures": float(np.median(gest)),
           "share_no_gesture_windows_with_speed_p50_above_1": float((speeds > 1).mean()),
           "verdict": "usable only as labelled 'DHG outside-annotation candidates'; not verified negatives; "
                      "no per-example provenance record (docs/dynamic_background_data.md rules not applied)"})

    # ---- 9 thresholds from training data only
    grid = list(csv.DictReader(open(MOV / "threshold_grid.csv", newline="")))
    sel = json.loads((MOV / "threshold_selection.json").read_text())
    gcols = list(grid[0])
    val_cols = [c for c in gcols if c.startswith("validation") or c.startswith("val_")]
    best = max(grid, key=lambda r: (float(r["train_score"]), float(r["speed_on"]), float(r["candidate_ms"]),
                                    -float(r["depth_weight"])))
    ch = sel["chosen"]
    same = (float(best["speed_on"]), float(best["speed_off"]), float(best["candidate_ms"])) == \
           (ch["speed_on"], ch["speed_off"], ch["candidate_ms"])
    train_only = sel["selection"]["data"] == "train participants only" and not val_cols
    check(9, "Movement thresholds selected using training data only", train_only and same,
          {"grid_rows": len(grid), "validation_columns_in_grid": val_cols,
           "recomputed_argmax_of_train_score_matches_chosen": same,
           "chosen": {k: ch[k] for k in ("speed_on", "speed_off", "candidate_ms")},
           "caveat": sel["selection"]["grid_note"],
           "weak_result": {"train_quiet_candidate_rate": sel["metrics"]["train"]["quiet_candidate_rate"],
                           "validation_quiet_candidate_rate": sel["metrics"]["validation"]["quiet_candidate_rate"],
                           "speed_auc_inside_vs_quiet_train": sel["metrics"]["train"]["speed_auc_inside_vs_quiet"],
                           "validation_movement_detected_rate": sel["metrics"]["validation"]["movement_detected_rate"]}})

    # ---- 10 locations
    expected = {
        "landmarks development / sealed_test": [ALL / "landmarks" / "development", ALL / "landmarks" / "sealed_test"],
        "features development / sealed_test": [ALL / "features" / "development", ALL / "features" / "sealed_test"],
        "datasets": [DS / "train.npz", DS / "validation.npz", DS / "dataset.json"],
        "ledger and run.json": [ALL / "videos.csv", ALL / "run.json"],
        "movement reports": [MOV / n for n in ("verification.json", "threshold_selection.json", "threshold_grid.csv",
                                                "distribution.csv", "detection_stats.json", "class_speed.csv",
                                                "class_movement.csv")],
        "audit output": [OUT]}
    missing = [k for k, v in expected.items() if k != "audit output" and not all(p.exists() for p in v)]
    check(10, "Output locations confirmed", not missing, missing or {k: [str(p.relative_to(ROOT)) for p in v] for k, v in expected.items()})

    OUT.mkdir(parents=True)
    report = {"results": RESULTS, "seconds": round(time.time() - t0, 1),
              "files_opened_by_this_run": len(OPENED),
              "sealed_opens": len([p for p in OPENED if "sealed_test" in p.lower()]),
              "trained": False}
    (OUT / "audit.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    for r in RESULTS:
        print(f"{r['n']:>2} {r['result']}  {r['check']}")
    print("sealed opens:", report["sealed_opens"], "| seconds:", report["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
