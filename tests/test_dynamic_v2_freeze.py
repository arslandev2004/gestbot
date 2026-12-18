import csv
import json
import os
import sys

import pytest

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic_v2 import freeze as fz

CONFIG = ds.load_config()
SEALED_OPENS: list[str] = []
ACTIVE = {"on": False}


def _hook(event, args):
    if ACTIVE["on"] and event == "open" and "sealed_test" in str(args[0]).replace("\\", "/").lower():
        SEALED_OPENS.append(str(args[0]))


sys.addaudithook(_hook)


@pytest.fixture()
def tree(tmp_path):
    root = tmp_path / "all"
    split = ds.split_participants(CONFIG)
    owner = {p: s for s, ps in split.items() for p in ps}
    for kind in ("landmarks", "features"):
        for sub in ("development", "sealed_test"):
            (root / kind / sub).mkdir(parents=True)
    (root / "tmp").mkdir()
    (root / "datasets").mkdir()
    rows = []
    for g in range(1, 28):
        for p in range(1, 22):
            for t in range(1, 4):
                key = f"c{g:02d}_u{p:02d}_t{t}"
                sub = owner[p]
                folder = "sealed_test" if sub == "test" else "development"
                (root / "landmarks" / folder / f"{key}.npz").write_bytes(key.encode() + b"L")
                (root / "features" / folder / f"{key}.npz").write_bytes(key.encode() + b"FF")
                rows.append({"key": key, "gesture": g, "participant": p, "take": t, "subset": sub, "frames": 120,
                             "expected_frames": 120, "detector_errors": 0,
                             "landmark_bytes": len(key) + 1, "feature_bytes": len(key) + 2})
    with open(root / "videos.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (root / "run.json").write_text(json.dumps({"dataset": {"archive_md5": "abc", "archive_bytes": 1}}))
    for n in ("train.npz", "validation.npz", "train_manifest.csv", "validation_manifest.csv", "dataset.json"):
        (root / "datasets" / n).write_bytes(n.encode())
    return root


def build(root, repo=None):
    from pathlib import Path
    return fz.build_manifest(root, CONFIG, Path(repo or fz.__file__).parents[3] if repo is None else repo)


def test_manifest_records_split_schema_and_checksums(tree):
    ACTIVE["on"] = True
    try:
        m = build(tree)
    finally:
        ACTIVE["on"] = False
    assert m["split"]["videos"] == {"train": 1053, "validation": 324, "test": 324}
    assert m["split"]["participants"] == ds.split_participants(CONFIG)
    assert m["schema"]["dyn-v1"]["columns"] == 104 and m["schema"]["dyn-v2"]["columns"] == 144
    assert len(m["schema"]["dyn-v1"]["schema_hash"]) == 16 and len(m["schema"]["dyn-v2"]["schema_hash"]) == 16
    assert m["development_files"]["count"] == 2 * 1377
    assert m["sealed_test"]["landmarks"]["files"] == 324 and "sha256" not in m["sealed_test"]["landmarks"]
    assert m["manifest_hash"] == fz.manifest_hash(m)
    assert SEALED_OPENS == []                      # no sealed file was opened


def test_manifest_is_reproducible(tree):
    a, b = build(tree), build(tree)
    assert a["manifest_hash"] == b["manifest_hash"]
    from pathlib import Path
    c = fz.build_manifest(tree, CONFIG, Path(fz.__file__).parents[3], code_revision={"commit": "abc"})
    assert c["code_revision"]["commit"] == "abc" and c["manifest_hash"] == a["manifest_hash"]   # revision is recorded, not hashed
    (tree / "datasets" / "train.npz").write_bytes(b"changed")
    assert build(tree)["manifest_hash"] != a["manifest_hash"]


def test_changing_a_sealed_file_changes_only_its_listing(tree):
    a = build(tree)
    sealed = next(p for p in (tree / "features" / "sealed_test").iterdir())
    sealed.write_bytes(sealed.read_bytes() + b"x")      # a size change is visible without reading contents
    with pytest.raises(fz.FreezeError):                 # and breaks the ledger check
        build(tree)
    assert a["sealed_test"]["features"]["listing_sha256"]


@pytest.mark.parametrize("damage", ["missing", "partial", "tmp", "extra", "norun"])
def test_verification_refuses_damaged_trees(tree, damage):
    dev = tree / "features" / "development"
    if damage == "missing":
        next(iter(dev.iterdir())).unlink()
    elif damage == "partial":
        (dev / "c01_u01_t1.partial.npz").write_bytes(b"x")
    elif damage == "tmp":
        (tree / "tmp" / "leftover").write_bytes(b"x")
    elif damage == "extra":
        (dev / "c99_u01_t1.npz").write_bytes(b"x")
    else:
        (tree / "run.json").unlink()
    with pytest.raises(fz.FreezeError):
        build(tree)


def test_freeze_is_written_once_and_read_only(tree):
    path = fz.write_freeze(tree, build(tree))
    assert path.name == "dataset_freeze.json" and not os.access(path, os.W_OK)
    with pytest.raises(fz.FreezeError):
        fz.write_freeze(tree, build(tree))
    assert json.loads(path.read_text())["manifest_hash"]


def test_verify_detects_change_after_freeze(tree):
    from pathlib import Path
    repo = Path(fz.__file__).parents[3]
    fz.write_freeze(tree, build(tree))
    assert fz.verify_freeze(tree, CONFIG, repo)["identical"]
    f = next((tree / "features" / "development").iterdir())
    f.write_bytes(b"A" * f.stat().st_size)               # same size, different content
    r = fz.verify_freeze(tree, CONFIG, repo)
    assert not r["identical"] and "development_files" in r["changed_sections"]


def test_sealed_paths_are_refused_by_the_hash_helper(tree):
    with pytest.raises(fz.FreezeError):
        fz.sha256_file(tree / "features" / "sealed_test" / "c01_u07_t1.npz")
