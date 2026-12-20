"""Why does live recognition differ from offline? One factor at a time, on TRAINING participants only.

Every variant starts from the stored landmarks of a training clip (data/processed/dynamic/all/landmarks/development,
rows with subset == train) and changes ONE thing a live camera changes, then classifies the annotated segment with the
frozen dyn-v1 SVM. The model was fitted on these clips, so absolute numbers are optimistic: only the DROP from the
unchanged baseline matters. Nothing is trained, no threshold is changed, the sealed test folder is never opened.

    python scripts/diagnose_live_gap.py OUTPUT.json [CLIPS_PER_CLASS]
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
from gesturecontrol.dynamic import features as dyn  # noqa: E402
from gesturecontrol.realtime.dynamic_classifier import DynamicInput  # noqa: E402
from gesturecontrol.realtime.shadow_model import load_dynamic_model  # noqa: E402

TABLE = ROOT / "data" / "processed" / "dynamic" / "all" / "videos.csv"
FOLDER = ROOT / "data" / "processed" / "dynamic" / "all" / "landmarks" / "development"  # never sealed_test


def subsample(a: dict, keep: np.ndarray) -> dict:
    out = dict(a)
    for k in ("timestamp_ms", "failed", "present", "handedness", "handedness_score", "landmarks", "world"):
        out[k] = a[k][keep]
    return out


def classify(model, a: dict, lo_ms: float, hi_ms: float) -> tuple[int | None, float, int]:
    """(accepted class or None, top-1 class, top probability) for the span lo_ms..hi_ms of the clip's own clock."""
    t = a["timestamp_ms"]
    idx = np.where((t >= lo_ms) & (t <= hi_ms))[0]
    if len(idx) < 3:
        return None, 0, 0.0
    vectors, extra = dyn.segment_features(a, int(idx[0]), int(idx[-1]))
    item = DynamicInput(vectors, "dyn-v1", extra["detected_share"], extra["duration_s"], float(t[idx[0]]), float(t[idx[-1]]),
                        t[idx].astype(float), ~a["failed"][idx] & a["present"][idx].any(axis=1), 1)
    prob = np.asarray(model.classifier.scorer(item.sequence), float)
    top = int(model.classes[int(prob.argmax())])
    prediction = model.classifier.predict(item)
    return (prediction.label if prediction.accepted else None), top, float(prob.max())


import os  # noqa: E402

LIVE_LENGTHS = tuple(float(x) for x in os.environ.get("LIVE_LENGTHS", "1000,1400,2000").split(","))
LIVE_STRIDE, LIVE_RECENT, LIVE_SPAN, EVAL_EVERY, MIN_SHARE, MIN_FRAMES = float(os.environ.get("LIVE_STRIDE", 200)), 500.0, 2500.0, 400.0, 0.6, 6


def live_listener(model, a: dict) -> list[tuple[float, int]]:
    """Replay the application's live listener on stored landmarks: every 0.4 s look at the last 2.5 s, try windows of
    1.0/1.4/2.0 s that end within the last 0.5 s, keep the most confident, accept a class seen twice in a row.
    Returns [(time_ms, class)] of the detections (same rules as dynamic_shadow._live_eval, minus the 2 s lockout)."""
    t = a["timestamp_ms"]
    hand = a["present"].any(axis=1) & ~a["failed"]
    events, streak, lockout = [], (None, 0), -1e9
    for now in np.arange(t[0] + 1000.0, t[-1] + 1.0, EVAL_EVERY):
        upto = np.where(t <= now)[0]
        if len(upto) < 20 or hand[upto[-20:]].sum() < 12 or now < lockout:
            continue
        lo_seq = now - LIVE_SPAN
        best = None
        for length in LIVE_LENGTHS:
            lo = max(lo_seq, t[upto[0]])
            while lo + length <= now + 1.0:
                hi, here = lo + length, lo
                lo += LIVE_STRIDE
                if hi < now - LIVE_RECENT:
                    continue
                idx = np.where((t >= here) & (t <= hi))[0]
                if len(idx) < MIN_FRAMES or hand[idx].sum() < MIN_FRAMES:
                    continue
                vectors, extra = dyn.segment_features(a, int(idx[0]), int(idx[-1]))
                if extra["detected_share"] < MIN_SHARE:
                    continue
                item = DynamicInput(vectors, "dyn-v1", extra["detected_share"], extra["duration_s"], float(t[idx[0]]), float(t[idx[-1]]),
                                    t[idx].astype(float), hand[idx], 1)
                prediction = model.classifier.predict(item)
                if prediction.confidence is not None and (best is None or prediction.confidence > best.confidence):
                    best = prediction
        if best is None or not best.accepted:
            streak = (None, 0)
            continue
        count = streak[1] + 1 if streak[0] == best.label else 1
        streak = (best.label, count)
        if count >= 2:
            events.append((float(now), int(best.label)))
            streak, lockout = (None, 0), now + 2000.0
    return events


def mirrored(a: dict) -> dict:
    out = dict(a)
    lm = a["landmarks"].copy()
    lm[..., 0] = 1.0 - lm[..., 0]
    out["landmarks"] = lm
    out["handedness"] = np.where(a["handedness"] < 0, a["handedness"], 1 - a["handedness"]).astype(np.int8)
    return out


def main() -> int:
    out_path, per_class = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 4
    model = load_dynamic_model()
    rows = [r for r in csv.DictReader(TABLE.open(encoding="utf-8")) if r["subset"] == "train" and r["segment_first"]]
    rng = np.random.default_rng(0)
    clips = []
    for g in range(1, 28):
        mine = sorted((r for r in rows if int(r["gesture"]) == g), key=lambda r: (int(r["participant"]), int(r["take"])))
        clips += [(g, r["key"], int(r["segment_first"]), int(r["segment_last"])) for r in mine[:: max(1, len(mine) // per_class)][:per_class]]
    variants = {
        "baseline (as trained: 30 fps, exact segment)": lambda a, lo, hi: (a, lo, hi),
        "15 fps (every 2nd frame)": lambda a, lo, hi: (subsample(a, np.arange(0, len(a["timestamp_ms"]), 2)), lo, hi),
        "10 fps (every 3rd frame)": lambda a, lo, hi: (subsample(a, np.arange(0, len(a["timestamp_ms"]), 3)), lo, hi),
        "7.5 fps (every 4th frame)": lambda a, lo, hi: (subsample(a, np.arange(0, len(a["timestamp_ms"]), 4)), lo, hi),
        "irregular ~15 fps (random frames dropped)": lambda a, lo, hi: (subsample(a, np.sort(rng.choice(len(a["timestamp_ms"]), len(a["timestamp_ms"]) // 2, replace=False))), lo, hi),
        "window starts 300 ms late": lambda a, lo, hi: (a, lo + 300, hi),
        "window ends 300 ms early": lambda a, lo, hi: (a, lo, hi - 300),
        "window starts 300 ms early": lambda a, lo, hi: (a, lo - 300, hi),
        "window ends 300 ms late": lambda a, lo, hi: (a, lo, hi + 300),
        "window 1.3x too long": lambda a, lo, hi: (a, lo - 0.15 * (hi - lo), hi + 0.15 * (hi - lo)),
        "image mirrored (x flipped, hands swapped)": lambda a, lo, hi: (mirrored(a), lo, hi),
    }
    if os.environ.get("LIVE_ONLY"):
        variants = {k: v for k, v in variants.items() if k.startswith("baseline")}
    results = {name: {"n": 0, "accepted": 0, "accepted_right": 0, "top1_right": 0, "conf": []} for name in variants}
    per_class_base = {}
    for g, key, first, last in clips:
        a = dict(np.load(FOLDER / f"{key}.npz"))
        lo, hi = float(a["timestamp_ms"][first]), float(a["timestamp_ms"][min(last, len(a["timestamp_ms"]) - 1)])
        for name, make in variants.items():
            b, l2, h2 = make(a, lo, hi)
            accepted, top, conf = classify(model, b, l2, h2)
            r = results[name]
            r["n"] += 1
            r["accepted"] += accepted is not None
            r["accepted_right"] += accepted == g
            r["top1_right"] += top == g
            r["conf"].append(conf)
            if name.startswith("baseline"):
                per_class_base.setdefault(g, []).append(accepted == g)
    live = {}
    for label, step in (("30 fps", 1), ("15 fps", 2)):
        right = wrong = silent = extra_events = 0
        for g, key, first, last in clips:
            a = dict(np.load(FOLDER / f"{key}.npz"))
            if step > 1:
                a = subsample(a, np.arange(0, len(a["timestamp_ms"]), step))
            events = live_listener(model, a)
            if not events:
                silent += 1
            elif events[0][1] == g:
                right += 1
            else:
                wrong += 1
            extra_events += max(0, len(events) - 1)
        n = len(clips)
        live[label] = {"detected_right_%": round(100 * right / n, 1), "detected_wrong_%": round(100 * wrong / n, 1),
                       "no_detection_%": round(100 * silent / n, 1), "extra_events": extra_events}
        print(f"LIVE LISTENER at {label}: {live[label]}")
    summary = {name: {"clips": r["n"], "accepted_%": round(100 * r["accepted"] / r["n"], 1),
                      "accepted_and_right_%": round(100 * r["accepted_right"] / r["n"], 1),
                      "top1_right_%": round(100 * r["top1_right"] / r["n"], 1),
                      "median_confidence": round(float(np.median(r["conf"])), 3)} for name, r in results.items()}
    summary["live_listener_replay"] = live
    summary["threshold"] = model.threshold
    summary["baseline_by_class_right_%"] = {f"class_{g:02d}": round(100 * float(np.mean(v)), 0) for g, v in sorted(per_class_base.items())}
    out_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    for name, v in summary.items():
        if isinstance(v, dict) and "clips" in v:
            print(f"{name:48s} accepted {v['accepted_%']:5.1f}%  accepted+right {v['accepted_and_right_%']:5.1f}%  top1 {v['top1_right_%']:5.1f}%  conf {v['median_confidence']}")
    print("threshold", model.threshold)
    print("baseline by class:", summary["baseline_by_class_right_%"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
