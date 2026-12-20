"""Build one filmstrip AND one short WebM video per dynamic class from a TRAINING or VALIDATION recording (never the sealed test).

    python scripts/make_class_examples.py

Reads data/raw/dhg/videos (already on this computer) and writes
artifacts/results/live_shadow/class_examples/class_NN.jpg and class_NN.webm (git-ignored: the images show study
participants and stay on this computer). The backend serves them to the Gesture Guide.
Source: DHG dataset, Fronteddu, Porcu, Floris, Atzori (University of Cagliari), CC BY 4.0.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VIDEOS = ROOT / "data" / "raw" / "dhg" / "videos"
TABLE = ROOT / "data" / "processed" / "dynamic" / "all" / "videos.csv"
OUT = ROOT / "artifacts" / "results" / "live_shadow" / "class_examples"
SEALED = {7, 11, 15, 20}  # participants of the sealed test: never used here
FRAMES, W, H = 6, 240, 135
VIDEO_SIZE, MARGIN = (640, 360), 12  # the clip is the annotated movement plus a little before and after


def main() -> int:
    first_class, last_class = (int(x) for x in (sys.argv[1].split('-') if len(sys.argv) > 1 else ('1', '27')))
    OUT.mkdir(parents=True, exist_ok=True)
    pick: dict[int, dict] = {}
    for row in csv.DictReader(TABLE.open(encoding="utf-8")):
        gesture, participant = int(row["gesture"]), int(row["participant"])
        if participant in SEALED or row["subset"] not in ("train", "validation"):
            continue
        if (VIDEOS / f"{row['key']}.avi").exists():
            pick.setdefault(gesture, row)
    for gesture, row in sorted(pick.items()):
        if not first_class <= gesture <= last_class or (OUT / f"class_{gesture:02d}.webm").is_file() and len(sys.argv) > 2:
            continue
        first, last = int(row["segment_first"]), int(row["segment_last"])
        capture = cv2.VideoCapture(str(VIDEOS / f"{row['key']}.avi"))
        tiles = []
        for index in np.linspace(first, last, FRAMES).astype(int):
            capture.set(cv2.CAP_PROP_POS_FRAMES, int(index))
            ok, frame = capture.read()
            tile = cv2.resize(frame, (W, H)) if ok else np.zeros((H, W, 3), np.uint8)
            cv2.putText(tile, str(len(tiles) + 1), (6, 22), 0, 0.7, (255, 255, 255), 2)
            tiles.append(tile)
        cv2.imwrite(str(OUT / f"class_{gesture:02d}.jpg"), np.hstack(tiles))
        writer = cv2.VideoWriter(str(OUT / f"class_{gesture:02d}.webm"), cv2.VideoWriter_fourcc(*"VP90"), 30.0, VIDEO_SIZE)
        capture.set(cv2.CAP_PROP_POS_FRAMES, max(first - MARGIN, 0))
        for _ in range(last - max(first - MARGIN, 0) + MARGIN + 1):
            ok, frame = capture.read()
            if not ok:
                break
            writer.write(cv2.resize(frame, VIDEO_SIZE))
        writer.release()
        capture.release()
    print(f"{len(pick)} class strips written to {OUT}")
    return 0 if len(pick) == 27 else 1  # usage: make_class_examples.py [FIRST-LAST [skip]]  (a range can run in parallel)


if __name__ == "__main__":
    sys.exit(main())
