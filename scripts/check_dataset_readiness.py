"""Dataset and schema readiness for the dyn-v1 / dyn-v2 comparison. Trains nothing.

Guards (audit hook): opens only finished TRAINING-participant landmark/feature files. Validation
and sealed-test files are only counted from directory listings (names), never opened; videos.csv,
run.json and .partial files are never opened. Below-normal priority. Outputs go to
artifacts/results/dynamic_readiness/ and are never overwritten.

Usage: python scripts/check_dataset_readiness.py [--max-videos N]
"""
from __future__ import annotations

import csv
import ctypes
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "artifacts" / "results" / "dynamic_readiness"

from gesturecontrol.dynamic import dataset as ds  # noqa: E402

CONFIG = ds.load_config()
SPLIT = ds.split_participants(CONFIG)
TRAIN = set(SPLIT["train"])
DATA = ROOT / CONFIG["output"] / "all"
KEY = re.compile(r"^c(\d\d)_u(\d\d)_t(\d)\.npz$")


def install_guard() -> None:
    data = str(DATA).replace("\\", "/").lower()

    def hook(event, arguments):
        if event != "open":
            return
        path = str(arguments[0]).replace("\\", "/").lower()
        name = path.rsplit("/", 1)[-1]
        if "sealed_test" in path or (name in ("videos.csv", "run.json") and "dynamic" in path):
            raise PermissionError(f"must not open {name}")
        if path.startswith(data) and name.endswith(".npz"):
            m = KEY.match(name)
            if not m or int(m.group(2)) not in TRAIN:
                raise PermissionError(f"may open only finished training files: {name}")

    sys.addaudithook(hook)


install_guard()

import numpy as np  # noqa: E402

from gesturecontrol.dynamic import features as v1  # noqa: E402
from gesturecontrol.dynamic_v2 import experiment as ex  # noqa: E402
from gesturecontrol.dynamic_v2 import features as f2  # noqa: E402
from gesturecontrol.dynamic_v2 import readiness as rd  # noqa: E402


def names(folder: Path) -> list[str]:
    try:
        return sorted(e.name for e in os.scandir(folder) if e.is_file() and KEY.match(e.name))
    except FileNotFoundError:
        return []


def main() -> int:
    try:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    OUT.mkdir(parents=True, exist_ok=True)
    targets = [OUT / n for n in ("readiness.json", "per_video_metadata.csv", "experiment_plan.json")]
    if any(t.exists() for t in targets):
        print("REFUSED: outputs exist and are never overwritten")
        return 2
    limit = int(sys.argv[sys.argv.index("--max-videos") + 1]) if "--max-videos" in sys.argv else None
    started = time.time()

    checks = rd.schema_checks()
    lm_names = {s: names(DATA / "landmarks" / sub) for s, sub in (("dev", "development"), ("test", "sealed_test"))}
    ft_dev = set(names(DATA / "features" / "development"))
    finished = [n for n in lm_names["dev"] if n in ft_dev]
    train_files = [n for n in finished if int(n[5:7]) in TRAIN]
    other_dev = [n for n in finished if int(n[5:7]) not in TRAIN]       # validation participants: names only
    if limit:
        train_files = train_files[:limit]

    rows, problems = [], []
    stored_mismatch, nonfinite_v1, v2_failed, zero_rows_not_flagged = 0, 0, [], 0
    for n in train_files:
        key = n[:-4]
        try:
            with np.load(DATA / "features" / "development" / n, allow_pickle=False) as z:
                seq = z["sequence"]
                meta = {k: z[k] for k in ("gesture", "participant", "take", "duration_s", "detected_share", "segment")}
            with np.load(DATA / "landmarks" / "development" / n, allow_pickle=False) as z:
                arrays = {k: z[k] for k in z.files}
            first, last = (int(v) for v in arrays["segment"])
            again, _ = v1.segment_features(arrays, first, last)
            if seq.shape != (32, 104) or not np.allclose(seq, again, rtol=1e-5, atol=1e-5):
                stored_mismatch += 1
            nonfinite_v1 += int(not np.isfinite(seq).all())
            detected = seq[:, v1.NAMES.index("detected")] == 1
            zero_rows_not_flagged += int((np.abs(seq[~detected]).sum(axis=1) > 0).sum())
            try:
                f2.build_sequence(arrays, first, last)
            except Exception as e:
                v2_failed.append(f"{key}: {type(e).__name__}: {e}")
            rows.append({"key": key, "gesture": int(meta["gesture"]), "participant": int(meta["participant"]),
                         "subset": "train", "duration_s": float(meta["duration_s"]),
                         "detected_share": float(meta["detected_share"]),
                         "segment_frames": last - first + 1})
        except Exception as e:
            problems.append(f"{key}: {type(e).__name__}: {e}")

    by_subset_names = {"train_files_finished": len([n for n in finished if int(n[5:7]) in TRAIN]),
                       "validation_files_finished_names_only": len(other_dev),
                       "sealed_test_files_listed_names_only": len(lm_names["test"])}
    coverage = rd.class_coverage(rows)
    people = sorted({r["participant"] for r in rows})
    report = {
        "snapshot": "extraction was still running; counts are of finished files at this moment",
        "files": by_subset_names,
        "schema_checks": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in checks],
        "schema_checks_failed": [c.name for c in c_ if not c.ok] if (c_ := checks) else [],
        "stored_v1_features_equal_recomputed": {"videos": len(rows), "mismatches": stored_mismatch},
        "missing_value_handling": {"v1_stored_with_nonfinite_values": nonfinite_v1,
                                   "v1_undetected_steps_not_all_zero": zero_rows_not_flagged,
                                   "v2_build_failures": v2_failed[:10], "v2_build_failure_count": len(v2_failed)},
        "class_coverage_train": coverage,
        "participants_seen_train": people,
        "participant_separation": rd.participant_separation(rows, CONFIG),
        "imbalance_train": rd.imbalance([r["gesture"] for r in rows]),
        "duration_train": rd.duration_summary(rows),
        "missing_hand_train": rd.missing_hand(rows),
        "background": rd.background_provenance([]),
        "read_errors": problems[:10],
        "note": "Metadata and schema checks only. No model was trained; validation and sealed-test contents were not opened.",
        "seconds": round(time.time() - started, 1),
    }
    (OUT / "experiment_plan.json").write_text(json.dumps(ex.plan(), indent=2), encoding="utf-8")
    if rows:
        with (OUT / "per_video_metadata.csv").open("x", newline="") as h:
            w = csv.DictWriter(h, list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    (OUT / "readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("schema_checks", "class_coverage_train")}, indent=2))
    print("classes missing:", coverage["classes_missing"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
