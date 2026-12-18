"""Build comparison tables and plots from a finished experiment run. Invents nothing.

Usage: python scripts/report_dyn_comparison.py RUN_FOLDER OUTPUT_FOLDER [--metric macro_f1]
RUN_FOLDER holds run.json (plan_hash) and fold_metrics.csv (columns in docs/report_templates).
Refuses a run whose plan hash is not the current plan, and never overwrites outputs.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gesturecontrol.dynamic_v2 import reporting as rp  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    run, out = Path(argv[0]), Path(argv[1])
    metric = argv[argv.index("--metric") + 1] if "--metric" in argv else "macro_f1"
    try:
        folds = rp.load_folds(run)
        out.mkdir(parents=True, exist_ok=True)
        summary, paired = rp.summary_table(folds, metric), rp.paired_table(folds, metric)
        rp.write_csv(out / f"summary_{metric}.csv", summary)
        rp.write_csv(out / f"paired_{metric}.csv", [p for p in paired if p.get("participants")] or paired)
        (out / f"tables_{metric}.md").open("x", encoding="utf-8").write(
            f"## {metric} by condition and model\n\n{rp.markdown(summary)}\n## Paired differences\n\n{rp.markdown(paired)}")
        rp.plot_summary(folds, out / f"summary_{metric}.png", metric)
        if any(p.get("participants") for p in paired):
            rp.plot_differences(paired, out / f"differences_{metric}.png")
    except (rp.ResultsError, FileExistsError) as e:
        print(f"REFUSED: {e}")
        return 2
    print(f"written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
