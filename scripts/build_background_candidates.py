"""Provenance records for the existing DHG no_gesture windows. Labels NOTHING as genuine background.

Reads only the train and validation dataset manifests and the extraction ledger (no sealed-test
file, no feature contents). Every one of the 544 windows becomes a `NegativeExample` with
confirmation `rule_only` (an unverified candidate), the rule and its parameters, the measured
wrist speed, its distance from the annotated gesture and the standing limitation. A seeded
review sample sheet is written with blank decision columns. Output (never overwritten):
artifacts/results/dynamic_background/{dhg_candidates_manifest.csv, review_sheet.csv, summary.json}
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gesturecontrol.dynamic import dataset as ds  # noqa: E402
from gesturecontrol.dynamic_v2 import background as bg  # noqa: E402

OUT = ROOT / "artifacts" / "results" / "dynamic_background"
FPS = 30.0
SAMPLE_PER_SUBSET = 60
SEED = 42


def main() -> int:
    if OUT.exists():
        print("REFUSED: output folder exists; outputs are never overwritten")
        return 2
    config = ds.load_config()
    all_dir = ROOT / config["output"] / "all"
    info = json.loads((all_dir / "datasets" / "dataset.json").read_text())
    rule = info["no_gesture"]
    ledger = {r["key"]: r for r in csv.DictReader(open(all_dir / "videos.csv", newline="", encoding="utf-8"))}
    examples, rows_of = [], {}
    for subset in ("train", "validation"):
        rows = list(csv.DictReader(open(all_dir / "datasets" / f"{subset}_manifest.csv", newline="")))
        for index, r in enumerate(rows):
            if r["kind"] != "no_gesture":
                continue
            led = ledger[r["key"]]
            s0, s1 = int(led["segment_first"]), int(led["segment_last"])
            a, b = int(r["first"]), int(r["last"])
            side = "before" if b < s0 else "after"
            gap_ms = ((s0 - b) if side == "before" else (a - s1)) * 1000 / FPS
            example_id = f"{r['key']}_f{a}-{b}"
            examples.append(bg.NegativeExample(
                example_id=example_id, source="dhg_outside_annotation", participant=str(int(r["participant"])),
                subset=subset, subtype="outside_annotation_unclassified",
                start_ms=a * 1000 / FPS, end_ms=(b + 1) * 1000 / FPS, video_key=r["key"],
                how_identified=("analyze_dynamic build, no_gesture rule " + json.dumps(rule, sort_keys=True)
                                + f"; frames {a}-{b} of {led['frames']} at a nominal {FPS:.0f} fps; "
                                  f"dataset row {subset}[{index}]"),
                evidence=(f"{side} the annotated gesture (frames {s0}-{s1}) by {gap_ms:.0f} ms; "
                          f"detected_share={r['detected_share']}; wrist speed p50={float(r['speed_p50']):.3f} "
                          f"p90={float(r['speed_p90']):.3f} max={float(r['speed_max']):.3f} palm/s"),
                confirmation="rule_only",
                limitations=bg.BASE_LIMITATIONS["dhg_outside_annotation"]
                            + " Not reviewed by a person; wrist speed shows it is not necessarily still."))
            rows_of[example_id] = (subset, index)
    problems = bg.validate_manifest(examples)
    if problems:
        print("INVALID:", problems[:5])
        return 1
    OUT.mkdir(parents=True)
    bg.write_manifest(OUT / "dhg_candidates_manifest.csv", examples)
    rng = random.Random(SEED)
    sheet = []
    for subset in ("train", "validation"):
        pool = sorted(e.example_id for e in examples if e.subset == subset)
        sheet += rng.sample(pool, min(SAMPLE_PER_SUBSET, len(pool)))
    with open(OUT / "review_sheet.csv", "x", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["example_id", "decision (reviewed|rejected)", "reviewer", "what_the_hand_does", "note"])
        w.writerows([[i, "", "", "", ""] for i in sheet])
    speeds = [float(e.evidence.split("p50=")[1].split()[0]) for e in examples]
    summary = {"candidates": len(examples), "by_subset": dict(Counter(e.subset for e in examples)),
               "by_confirmation": dict(Counter(e.confirmation for e in examples)),
               "participants": len({e.participant for e in examples}),
               "review_sample": len(sheet), "sample_seed": SEED,
               "share_speed_p50_above_1_palm_per_s": sum(s > 1 for s in speeds) / len(speeds),
               "status": "ALL unverified candidates; none is labelled genuine background"}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
