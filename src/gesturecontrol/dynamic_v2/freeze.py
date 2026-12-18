"""Dataset freeze manifest for the DHG dynamic dataset (EXPERIMENTAL tooling; changes no data).

`build_manifest` verifies the extraction outputs and records everything that must not change
before any model is trained: participant assignment, schema names/dimensions/hashes, file
checksums, dataset and code hashes, library versions.

Sealed-test rule: sealed files are only LISTED (name and size from os.scandir/stat). Their
contents are never opened and never hashed; they get a listing hash, and the single final
evaluation hashes their contents once. `assert_not_sealed` guards every open made here.

The manifest hash covers everything except `created_utc` and itself, so the same data and code
produce the same hash on any day (`verify_freeze` recomputes and compares).
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import stat
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features as v1
from gesturecontrol.dynamic_v2 import experiment as ex
from gesturecontrol.dynamic_v2 import schema as sc

FREEZE_NAME = "dataset_freeze.json"
VERSION = 1
LIBRARIES = ("numpy", "scikit-learn", "mediapipe", "opencv-python", "scipy", "pandas")
CODE_FILES = (
    "src/gesturecontrol/dynamic/features.py", "src/gesturecontrol/dynamic/dataset.py",
    "src/gesturecontrol/dynamic/extraction.py", "src/gesturecontrol/movement/pipeline.py",
    "src/gesturecontrol/dynamic_v2/schema.py", "src/gesturecontrol/dynamic_v2/features.py",
    "src/gesturecontrol/dynamic_v2/experiment.py", "src/gesturecontrol/dynamic_v2/background.py",
    "scripts/extract_dynamic.py", "scripts/analyze_dynamic.py", "scripts/freeze_dynamic_dataset.py",
    "configs/dynamic_gestures.json", "configs/movement.json", "configs/dynamic_v2.json",
    "configs/dynamic_models.json", "configs/realtime_dynamic.json",
)


UNHASHED = ("created_utc", "manifest_hash", "code_revision")   # the revision is recorded, not part of the hash


class FreezeError(Exception):
    pass


def assert_not_sealed(path) -> None:
    if "sealed_test" in Path(path).parts:
        raise FreezeError(f"refusing to open a sealed-test file: {path}")


def sha256_file(path: Path) -> str:
    assert_not_sealed(path)
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def manifest_hash(manifest: dict) -> str:
    body = {k: v for k, v in manifest.items() if k not in UNHASHED}
    return hashlib.sha256(canonical(body)).hexdigest()


def _listing(folder: Path) -> list[tuple[str, int]]:
    """(name, size) of the files in a folder from directory metadata only."""
    return sorted((e.name, e.stat().st_size) for e in os.scandir(folder) if e.is_file())


def _library_versions() -> dict:
    out = {"python": sys.version.split()[0]}
    for name in LIBRARIES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def verify_outputs(root: Path, config: dict) -> tuple[list[dict], list[str]]:
    """Ledger rows and a list of problems (empty = all 1,701 outputs consistent)."""
    problems: list[str] = []
    for needed in ("videos.csv", "run.json"):
        if not (root / needed).is_file():
            problems.append(f"{needed} is missing (the extraction has not finished)")
    if problems:
        return [], problems
    with open(root / "videos.csv", newline="", encoding="utf-8") as f:
        ledger = list(csv.DictReader(f))
    split = ds.split_participants(config)
    owner = {p: s for s, people in split.items() for p in people}
    classes, takes = config["dataset"]["classes"], config["dataset"]["takes"]
    expected = {s: len(people) * classes * takes for s, people in split.items()}
    total = sum(expected.values())
    keys = [r["key"] for r in ledger]
    if len(ledger) != total or len(set(keys)) != total:
        problems.append(f"ledger has {len(ledger)} rows ({len(set(keys))} unique), expected {total}")
    counts = {s: sum(1 for r in ledger if r["subset"] == s) for s in split}
    if counts != expected:
        problems.append(f"ledger subsets {counts} differ from the split {expected}")
    if any(owner.get(int(r["participant"])) != r["subset"] for r in ledger):
        problems.append("a ledger row's subset differs from the participant's assigned subset")
    if any(int(r["detector_errors"]) for r in ledger):
        problems.append("the ledger records detector errors")
    if any(int(r["frames"]) != int(r["expected_frames"]) for r in ledger):
        problems.append("a video has an unexpected number of frames")
    folders = {"landmarks": "landmark_bytes", "features": "feature_bytes"}
    for kind, column in folders.items():
        for sub, folder in (("development", "development"), ("sealed", "sealed_test")):
            path = root / kind / folder
            if not path.is_dir():
                problems.append(f"{path} is missing")
                continue
            listing = dict(_listing(path))
            for name in listing:
                if ".partial" in name or not name.endswith(".npz"):
                    problems.append(f"unfinished or foreign file {kind}/{folder}/{name}")
            want = {f"{r['key']}.npz": int(r[column]) for r in ledger
                    if (r["subset"] == "test") == (sub == "sealed")}
            for name, size in want.items():
                if listing.get(name) != size:
                    problems.append(f"{kind}/{folder}/{name}: missing or size differs from the ledger")
            for name in set(listing) - set(want):
                problems.append(f"{kind}/{folder}/{name}: not in the ledger")
    tmp = root / "tmp"
    if tmp.is_dir() and any(os.scandir(tmp)):
        problems.append("tmp is not empty")
    return ledger, problems[:50]


def build_manifest(root: Path, config: dict, repo: Path, *, movement_dir: Path | None = None,
                   background_manifest: Path | None = None, code_revision: dict | None = None) -> dict:
    root, repo = Path(root), Path(repo)
    ledger, problems = verify_outputs(root, config)
    if problems:
        raise FreezeError("verification failed: " + "; ".join(problems[:5]) + f" ({len(problems)} problems)")
    split = ds.split_participants(config)
    run = json.loads((root / "run.json").read_text(encoding="utf-8"))

    files: dict[str, str] = {}
    for kind in ("landmarks", "features"):
        for name, _ in _listing(root / kind / "development"):
            files[f"{kind}/development/{name}"] = sha256_file(root / kind / "development" / name)
    tree = hashlib.sha256(canonical(files)).hexdigest()

    sealed = {}
    for kind in ("landmarks", "features"):
        entries = _listing(root / kind / "sealed_test")
        sealed[kind] = {"files": len(entries), "bytes": sum(s for _, s in entries),
                        "listing_sha256": hashlib.sha256(canonical(entries)).hexdigest()}

    datasets = {}
    dsdir = root / "datasets"
    for name in ("train.npz", "validation.npz", "train_manifest.csv", "validation_manifest.csv", "dataset.json"):
        datasets[name] = sha256_file(dsdir / name) if (dsdir / name).is_file() else None
    missing = [k for k, v in datasets.items() if v is None]
    if missing:
        raise FreezeError(f"datasets not built: {missing}")

    movement = {}
    if movement_dir and Path(movement_dir).is_dir():
        for name in ("verification.json", "threshold_selection.json", "threshold_grid.csv",
                     "distribution.csv", "detection_stats.json"):
            p = Path(movement_dir) / name
            movement[name] = sha256_file(p) if p.is_file() else None

    code = {rel: (sha256_file(repo / rel) if (repo / rel).is_file() else None) for rel in CODE_FILES}
    timing = repo / config["dataset"]["timing"]
    conditions = {k: c.contract() for k, c in ex.conditions().items()}
    manifest = {
        "freeze_version": VERSION,
        "dataset": {k: config["dataset"][k] for k in ("name", "doi", "source", "licence", "classes", "participants", "takes")},
        "provenance": {"archive_md5_recorded": run["dataset"]["archive_md5"],
                       "archive_bytes_recorded": run["dataset"]["archive_bytes"],
                       "extraction_ledger_sha256": sha256_file(root / "videos.csv"),
                       "run_json_sha256": sha256_file(root / "run.json"),
                       "timing_csv_sha256": sha256_file(timing) if timing.is_file() else None,
                       "note": "the archive MD5 is the value verified at extraction; not recomputed here"},
        "split": {"seed": config["split"]["seed"], "participants": split,
                  "videos": {s: sum(1 for r in ledger if r["subset"] == s) for s in split}},
        "schema": {
            "dyn-v1": {"version": v1.VERSION, "steps": v1.STEPS, "columns": len(v1.NAMES), "names": list(v1.NAMES),
                       "schema_hash": ex.v1_schema_hash(),
                       "names_hash": hashlib.sha256(canonical(list(v1.NAMES))).hexdigest()[:16]},
            "dyn-v2": {"version": sc.VERSION, "steps": sc.STEPS, "columns": len(sc.NAMES), "names": list(sc.NAMES),
                       "groups": {g: len(n) for g, n in sc.GROUPS.items()}, "schema_hash": sc.schema_hash(),
                       "names_hash": hashlib.sha256(canonical(list(sc.NAMES))).hexdigest()[:16]},
            "conditions": conditions, "experiment_plan_hash": ex.plan()["plan_hash"],
            "stored_feature_files": "dyn-v1 only (32 x 104); dyn-v2 is built from the landmark files by the hashed builder",
        },
        "development_files": {"count": len(files), "tree_sha256": tree, "sha256": files},
        "sealed_test": {**sealed, "contents": "never opened or hashed at freeze; hash once at the final evaluation"},
        "datasets": datasets,
        "movement_reports": movement,
        "background": {"manifest_sha256": sha256_file(Path(background_manifest)) if background_manifest else None,
                       "status": "unverified candidates only" if background_manifest else "none recorded"},
        "code_and_config_sha256": code,
        "libraries": _library_versions(),
    }
    manifest["code_revision"] = code_revision or {"commit": None, "note": "not recorded"}
    manifest["created_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest["manifest_hash"] = manifest_hash(manifest)
    return manifest


def write_freeze(root: Path, manifest: dict) -> Path:
    """Write the manifest once, refusing to replace an existing freeze; the file is made read-only."""
    path = Path(root) / FREEZE_NAME
    if path.exists():
        raise FreezeError(f"{path} already exists; a frozen dataset is never overwritten")
    with open(path, "x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    os.chmod(path, stat.S_IREAD)
    return path


def verify_freeze(root: Path, config: dict, repo: Path, **kwargs) -> dict:
    """Recompute the manifest from the current data and code and compare with the stored one."""
    path = Path(root) / FREEZE_NAME
    if not path.is_file():
        raise FreezeError("no freeze file to verify")
    stored = json.loads(path.read_text(encoding="utf-8"))
    now = build_manifest(root, config, repo, **kwargs)
    changed = sorted(k for k in set(stored) | set(now)
                     if k not in UNHASHED and stored.get(k) != now.get(k))
    return {"identical": stored["manifest_hash"] == now["manifest_hash"] and not changed,
            "stored_hash": stored["manifest_hash"], "current_hash": now["manifest_hash"], "changed_sections": changed}
