"""Task 05 analysis of the extracted dynamic dataset. Run only after extraction has finished.

  verify      are all 1,701 outputs there, consistent, correctly distributed?
  build       train/validation datasets: 27 gestures + no_gesture windows
  thresholds  choose movement thresholds on train, report validation
  all         verify, then build, then thresholds

  --root pilot   the same steps on the 54-video pilot (use with --allow-partial)
  --overwrite-reports   replace earlier threshold/class reports (verification snapshots are
                        always refreshed; extraction outputs are never written)

Exit codes: 0 ok, 2 refused (incomplete outputs, existing files, ...).
Sealed-test files are never opened. Nothing is trained.
"""

from __future__ import annotations

import argparse
import sys

from gesturecontrol.dataset import splits
from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.movement import pipeline as pl
from gesturecontrol.vision.config import REPOSITORY


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("verify", "build", "thresholds", "all"))
    parser.add_argument("--root", default="all", choices=("all", "pilot"))
    parser.add_argument("--deep", action="store_true", help="also open every development file")
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--overwrite-reports", action="store_true")
    args = parser.parse_args()
    splits.block_sealed_test()
    config, movement = ds.load_config(), pl.load_config()
    root = REPOSITORY / config["output"] / args.root
    results = REPOSITORY / movement["results"] / args.root
    try:
        report = pl.verify(root, config, deep=args.deep or args.step in ("build", "all"))
        pl.write_json(results / "verification.json", report)
        pl.write_csv(results / "distribution.csv", report["distribution"])
        pl.write_json(results / "detection_stats.json", report["detection"])
        print(f"outputs {report['present']}/{report['expected']}  "
              f"train {report['per_subset']['train']} validation {report['per_subset']['validation']} "
              f"test {report['per_subset']['test']} (names only)  problems {len(report['problems'])}")
        if args.step == "verify":
            return 0 if report["complete"] else 2
        if not report["complete"] and not args.allow_partial:
            raise pl.AnalysisError("The extraction is not complete or has problems; see verification.json")
        if args.step in ("build", "all"):
            meta = pl.build(root, config, movement, REPOSITORY / movement["datasets"] / args.root / "datasets",
                            args.allow_partial)
            for name, part in meta["summary"].items():
                print(f"{name}: {part['rows']} rows ({part['gestures']} gestures, {part['no_gesture']} no_gesture)")
        if args.step in ("thresholds", "all"):
            tracks = pl.load_tracks(root, config)
            chosen = pl.thresholds(root, config, movement, tracks)
            rows = chosen.pop("grid")
            keep = args.overwrite_reports
            pl.write_csv(results / "threshold_grid.csv", rows, overwrite=keep)
            pl.write_json(results / "threshold_selection.json", chosen, overwrite=keep)
            pl.write_csv(results / "class_speed.csv",
                         pl.velocity_analysis(tracks, pl.detector_config(movement), movement["evaluation"]),
                         overwrite=keep)
            pl.write_csv(results / "class_movement.csv", chosen["per_class"], overwrite=keep)
            print(pl.SCOPE)
            def fmt(value):
                return "n/a" if value is None else f"{value:.3f}"
            for name, summary in chosen["metrics"].items():
                print(f"{name}: movement detected {fmt(summary['movement_detected_rate'])}  "
                      f"onset inside {fmt(summary['onset_inside_rate'])}  "
                      f"quiet candidate (upper bound) {fmt(summary['quiet_candidate_rate'])}  "
                      f"speed AUC {fmt(summary['speed_auc_inside_vs_quiet'])}")
            print("chosen", chosen["chosen"])
    except (pl.AnalysisError, ds.DatasetError) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
