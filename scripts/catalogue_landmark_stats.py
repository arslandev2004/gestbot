"""Per-class movement statistics from the stored landmarks of the TRAINING participants (annotated interval only).

    python scripts/catalogue_landmark_stats.py

Reads data/processed/dynamic/all/landmarks/development/*.npz for rows of videos.csv whose subset is "train".
Never opens validation or sealed-test landmark files. Writes docs/dynamic_gesture_evidence.csv.
Units: hand size = wrist to middle-finger base. Image axes as recorded (x right, y down, not mirrored).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "data" / "processed" / "dynamic" / "all" / "videos.csv"
LANDMARKS = ROOT / "data" / "processed" / "dynamic" / "all" / "landmarks" / "development"
OUT = ROOT / "docs" / "dynamic_gesture_evidence.csv"
TIPS, MCPS = {"thumb": (4, 2), "index": (8, 5), "middle": (12, 9), "ring": (16, 13), "pinky": (20, 17)}, None


def ext(points: np.ndarray, finger: str) -> float:
    """Extension of a finger: tip distance from the wrist over base distance from the wrist (about 1 curled, 2 straight)."""
    tip, base = TIPS[finger]
    return float(np.linalg.norm(points[tip, :2] - points[0, :2]) / max(np.linalg.norm(points[base, :2] - points[0, :2]), 1e-6))


def hand_size(points: np.ndarray) -> float:
    return float(max(np.linalg.norm(points[9, :2] - points[0, :2]), 1e-6))


def angle(v: np.ndarray) -> float:
    return float(np.degrees(np.arctan2(v[1], v[0])))


def wrap(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


def video_stats(path: Path, a: int, b: int) -> dict | None:
    f = np.load(path)
    idx = [i for i in range(a, min(b, len(f["timestamp_ms"]) - 1) + 1) if f["present"][i, 0]]
    if len(idx) < 8:
        return None
    pts = np.array([f["landmarks"][i, 0] for i in idx])
    t = np.array([f["timestamp_ms"][i] for i in idx])
    k = max(2, len(idx) // 6)
    s, e = np.median(pts[:k], axis=0), np.median(pts[-k:], axis=0)
    size = np.array([hand_size(p) for p in pts])
    wrist = pts[:, 0, :2]
    unit = float(np.median(size))
    disp = (wrist[-k:].mean(0) - wrist[:k].mean(0)) / unit
    path_len = float(np.linalg.norm(np.diff(wrist, axis=0), axis=1).sum() / unit)
    axis = np.array([angle(p[9, :2] - p[0, :2]) for p in pts])
    roll = np.array([angle(p[17, :2] - p[5, :2]) for p in pts])
    out = {
        "frames": len(idx), "duration_ms": float(t[-1] - t[0]), "right_hand": float(np.mean(f["handedness"][idx, 0] == 1)),
        "dx": float(disp[0]), "dy": float(disp[1]), "path": path_len,
        "palm_axis_turn_deg": wrap(float(np.median(axis[-k:]) - np.median(axis[:k]))),
        "palm_width_turn_deg": wrap(float(np.median(roll[-k:]) - np.median(roll[:k]))),
        "size_change": float(np.median(size[-k:]) / np.median(size[:k])),
        "pinch_start": float(np.linalg.norm(s[4, :2] - s[8, :2]) / hand_size(s)),
        "pinch_end": float(np.linalg.norm(e[4, :2] - e[8, :2]) / hand_size(e)),
    }
    for finger in TIPS:
        series = np.array([ext(p, finger) for p in pts])
        out[f"{finger}_start"], out[f"{finger}_end"] = ext(s, finger), ext(e, finger)
        out[f"{finger}_range"] = float(series.max() - series.min())
    return out


def q(values, p):
    return float(np.percentile(values, p)) if len(values) else float("nan")


def main() -> int:
    rows = [r for r in csv.DictReader(TABLE.open(encoding="utf-8")) if r["subset"] == "train"]
    assert all(int(r["participant"]) not in {7, 11, 15, 20} for r in rows)
    table = []
    for gesture in range(1, 28):
        stats = []
        for r in rows:
            if int(r["gesture"]) != gesture:
                continue
            path = LANDMARKS / f"{r['key']}.npz"
            if path.exists():
                s = video_stats(path, int(r["segment_first"]), int(r["segment_last"]))
                if s:
                    stats.append(s)
        row = {"class": f"class_{gesture:02d}", "videos_used": len(stats)}
        for key in stats[0]:
            v = [s[key] for s in stats]
            row[f"{key}_median"], row[f"{key}_p25"], row[f"{key}_p75"] = round(q(v, 50), 3), round(q(v, 25), 3), round(q(v, 75), 3)
        row["share_dx_pos"] = round(float(np.mean([s["dx"] > 0.3 for s in stats])), 2)
        row["share_dx_neg"] = round(float(np.mean([s["dx"] < -0.3 for s in stats])), 2)
        row["share_dy_pos_down"] = round(float(np.mean([s["dy"] > 0.3 for s in stats])), 2)
        row["share_dy_neg_up"] = round(float(np.mean([s["dy"] < -0.3 for s in stats])), 2)
        row["share_turn_cw"] = round(float(np.mean([s["palm_axis_turn_deg"] > 25 for s in stats])), 2)
        row["share_turn_ccw"] = round(float(np.mean([s["palm_axis_turn_deg"] < -25 for s in stats])), 2)
        table.append(row)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    print(f"{len(table)} classes, training participants only -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
