"""Checks on the schemas and on a table of videos (EXPERIMENTAL; metadata only, no model).

`schema_checks` verifies names, ordering, hashes and the arm/condition selections. The dataset
checks take plain rows (gesture, participant, duration_s, detected_share ...) so they run on
metadata and never need feature contents.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import numpy as np

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features as v1
from gesturecontrol.dynamic_v2 import experiment as ex
from gesturecontrol.dynamic_v2 import schema as sc


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str = ""


def schema_checks() -> list[Check]:
    out: list[Check] = []

    def add(name, ok, detail=""):
        out.append(Check(name, bool(ok), detail))

    add("v1 has 104 unique names", len(v1.NAMES) == 104 and len(set(v1.NAMES)) == 104)
    add("v1 published schema matches its names", v1.schema()["names"] == list(v1.NAMES) and v1.schema()["features"] == 104)
    add("v1 name order: 63 shape, 33 geometry, 6 motion, 2 flags",
        v1.NAMES[:63] == tuple(sc.V1_NAMES[:63]) and v1.NAMES[96:] == sc.V1_NAMES[96:])
    add("v2 has 144 unique names", len(sc.NAMES) == 144 and len(set(sc.NAMES)) == 144)
    add("v2 order equals its groups concatenated", sc.NAMES == tuple(n for g in sc.GROUPS.values() for n in g))
    add("v2 group sizes 93/38/3/6/4", [len(g) for g in sc.GROUPS.values()] == [93, 38, 3, 6, 4])
    add("v2 schema_hash stable and 16 hex", sc.schema_hash() == sc.schema_hash() and len(sc.schema_hash()) == 16)
    add("v2 hash depends on content", sc.schema_hash(16) != sc.schema_hash(32))
    add("v1 hash (computed outside v1) differs from v2", ex.v1_schema_hash() != sc.schema_hash())
    add("v1 hash depends on steps", ex.v1_schema_hash(16) != ex.v1_schema_hash(32))
    add("v1-compatible layout = v1 names + velocity_valid", sc.V1I_NAMES[:104] == tuple(v1.NAMES) and len(sc.V1I_NAMES) == 105)
    conds = ex.conditions()
    add("condition widths A/B/C/D = 104/144/106/141", [c.width for c in conds.values()] == [104, 144, 106, 141],
        str([c.width for c in conds.values()]))
    add("C is B minus the finger group", set(conds["B"].names) - set(conds["C"].names) == set(sc.GROUPS["finger"]))
    add("D is B minus the orientation group", set(conds["B"].names) - set(conds["D"].names) == set(sc.GROUPS["orientation"]))
    add("C and D keep the column order of B",
        all([n for n in conds["B"].names if n in set(c.names)] == list(c.names) for c in (conds["C"], conds["D"])))
    add("conditions use only names that exist", set(conds["C"].names) | set(conds["D"].names) <= set(sc.NAMES))
    add("condition contracts are distinct", len({c.contract()["names_hash"] for c in conds.values()}) == 4)
    add("plan hash stable", ex.plan()["plan_hash"] == ex.plan()["plan_hash"])
    meta = {k: conds["B"].contract()[k] for k in ("schema_version", "source_hash", "steps", "names_hash", "width", "labels")}
    for other in "ACD":
        try:
            ex.check_model_compatible(meta, conds[other])
            add(f"model trained on B is refused by {other}", False)
        except ex.IncompatibleError:
            add(f"model trained on B is refused by {other}", True)
    try:
        ex.check_model_compatible(meta, conds["B"])
        add("model trained on B accepted by B", True)
    except ex.IncompatibleError as e:
        add("model trained on B accepted by B", False, str(e))
    return out


# ------------------------------------------------------------------ dataset checks on metadata rows

def class_coverage(rows: list[dict], expected: int = 27) -> dict:
    seen = Counter(int(r["gesture"]) for r in rows)
    missing = [c for c in range(1, expected + 1) if c not in seen]
    return {"classes_present": sorted(seen), "classes_missing": missing, "complete": not missing,
            "videos_per_class": {c: seen[c] for c in sorted(seen)}}


def participant_separation(rows: list[dict], config: dict) -> dict:
    """Every participant is in exactly one subset and matches the frozen split."""
    split = ds.split_participants(config)
    owner = {p: s for s, people in split.items() for p in people}
    seen: dict[int, set] = {}
    wrong = []
    for r in rows:
        p = int(r["participant"])
        seen.setdefault(p, set()).add(r.get("subset"))
        if r.get("subset") is not None and owner.get(p) != r["subset"]:
            wrong.append((p, r["subset"], owner.get(p)))
    return {"split_sizes": {s: len(v) for s, v in split.items()},
            "participants_in_several_subsets": sorted(p for p, s in seen.items() if len(s) > 1),
            "rows_in_wrong_subset": wrong[:20], "ok": not wrong and all(len(s) == 1 for s in seen.values())}


def imbalance(labels: list[int]) -> dict:
    counts = Counter(int(x) for x in labels)
    if not counts:
        return {"classes": 0}
    big, small = max(counts.values()), min(counts.values())
    return {"classes": len(counts), "min": small, "max": big, "ratio_max_min": big / small,
            "counts": {c: counts[c] for c in sorted(counts)},
            "note": "background examples are counted as class 0 when present"}


def duration_summary(rows: list[dict]) -> dict:
    d = np.array([float(r["duration_s"]) for r in rows], float)
    if not len(d):
        return {"n": 0}
    return {"n": int(len(d)), "min_s": float(d.min()), "median_s": float(np.median(d)), "max_s": float(d.max()),
            "share_under_32_frames_1.03s": float((d < 31 / 30).mean())}


def missing_hand(rows: list[dict], min_share: float = 0.8) -> dict:
    s = np.array([float(r["detected_share"]) for r in rows], float)
    if not len(s):
        return {"n": 0}
    return {"n": int(len(s)), "mean_detected_share": float(s.mean()), "min": float(s.min()),
            "videos_below_min_share": int((s < min_share).sum()), "min_share": min_share,
            "videos_with_any_missing": int((s < 1).sum())}


def background_provenance(examples: list) -> dict:
    """Summary of a negative-example manifest; empty manifest is reported as such, never invented."""
    from gesturecontrol.dynamic_v2 import background as bg
    if not examples:
        return {"examples": 0, "status": "no negative examples exist yet"}
    problems = bg.validate_manifest(examples)
    return {"examples": len(examples), "problems": problems[:20], "valid": not problems,
            "by_source": dict(Counter(e.source for e in examples)),
            "by_subtype": dict(Counter(e.subtype for e in examples)),
            "by_confirmation": dict(Counter(e.confirmation for e in examples)),
            "by_subset": dict(Counter(e.subset for e in examples)),
            "participants": len({e.participant for e in examples}),
            "share_reviewed": float(np.mean([e.confirmation == "reviewed" for e in examples])),
            "test_examples": sum(e.subset == "test" for e in examples)}
