"""Freeze the DHG dynamic dataset: verify all outputs and write dataset_freeze.json once.

  python scripts/freeze_dynamic_dataset.py --dry-run      verify and print a summary; writes nothing
  python scripts/freeze_dynamic_dataset.py --freeze       write data/processed/dynamic/all/dataset_freeze.json
  python scripts/freeze_dynamic_dataset.py --verify       recompute and compare with the stored freeze

Refuses to overwrite an existing freeze. Never opens a sealed_test file (audit hook plus
`assert_not_sealed`); sealed files are listed by name and size only. Changes no data.
Options: --movement-dir DIR, --background-manifest FILE.
"""
from __future__ import annotations

import ctypes
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _guard(event, args):
    if event == "open" and "sealed_test" in str(args[0]).replace("\\", "/").lower():
        raise PermissionError(f"must not open sealed-test content: {args[0]}")


sys.addaudithook(_guard)

from gesturecontrol.dynamic import dataset as ds  # noqa: E402
from gesturecontrol.dynamic_v2 import freeze as fz  # noqa: E402


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def revision() -> dict:
    """The local commit the code was frozen at, and any tracked-file or untracked source change since."""
    try:
        dirty = [line for line in git("status", "--porcelain", "--", "src", "scripts", "configs", "tests").splitlines()]
        return {"commit": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
                "dirty_paths": dirty, "clean": not dirty}
    except Exception as error:
        return {"commit": None, "note": f"git unavailable: {type(error).__name__}"}


def option(name: str):
    return Path(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else None


def main() -> int:
    try:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    modes = [m for m in ("--dry-run", "--freeze", "--verify") if m in sys.argv]
    if len(modes) != 1:
        print(__doc__)
        return 2
    config = ds.load_config()
    root = ROOT / config["output"] / "all"
    kwargs = {"movement_dir": option("--movement-dir") or ROOT / "artifacts" / "results" / "dynamic_movement" / "all",
              "background_manifest": option("--background-manifest"), "code_revision": revision()}
    try:
        if modes[0] == "--verify":
            print(json.dumps(fz.verify_freeze(root, config, ROOT, **kwargs), indent=1))
            return 0
        if modes[0] == "--freeze" and (root / fz.FREEZE_NAME).exists():
            raise fz.FreezeError(f"{root / fz.FREEZE_NAME} already exists; a frozen dataset is never overwritten")
        manifest = fz.build_manifest(root, config, ROOT, **kwargs)
        summary = {"manifest_hash": manifest["manifest_hash"], "split_videos": manifest["split"]["videos"],
                   "development_files": manifest["development_files"]["count"], "sealed": manifest["sealed_test"],
                   "v1": manifest["schema"]["dyn-v1"]["schema_hash"], "v2": manifest["schema"]["dyn-v2"]["schema_hash"],
                   "code_revision": manifest["code_revision"], "missing_code_files": [k for k, v in manifest["code_and_config_sha256"].items() if v is None]}
        if modes[0] == "--dry-run":
            print(json.dumps(summary, indent=1))
            print("dry run: nothing written")
            return 0
        path = fz.write_freeze(root, manifest)
        print(json.dumps(summary, indent=1))
        print(f"written (read-only): {path}")
        return 0
    except (fz.FreezeError, FileExistsError) as error:
        print(f"REFUSED: {error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
