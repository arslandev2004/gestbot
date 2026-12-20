"""Contact sheets for the dynamic gesture catalogue: five TRAINING participants per class, annotated interval only.

    python scripts/catalogue_contact_sheets.py FIRST-LAST OUTPUT_DIR

Reads the DHG archive (data/raw/dhg) member by member into a scratch folder, takes frames spread over the annotated
gesture interval and writes OUTPUT_DIR/class_NN.jpg (rows = participants, columns = time). Only participants of the
training split are used (never validation or the sealed test). Output stays on this computer: the images show people.
"""

from __future__ import annotations

import csv
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data" / "raw" / "dhg" / "hand_gesture_dataset_videos.zip"
TABLE = ROOT / "data" / "processed" / "dynamic" / "all" / "videos.csv"
COLUMNS, W, H, PER_CLASS = 7, 214, 120, 5


def main() -> int:
    first, last = (int(x) for x in sys.argv[1].split("-"))
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rows = [r for r in csv.DictReader(TABLE.open(encoding="utf-8")) if r["subset"] == "train"]  # training participants only
    archive = zipfile.ZipFile(ARCHIVE)
    for gesture in range(first, last + 1):
        mine = [r for r in rows if int(r["gesture"]) == gesture]
        participants = sorted({int(r["participant"]) for r in mine})
        chosen = participants[:: max(1, len(participants) // PER_CLASS)][:PER_CLASS]
        strips = []
        for index, participant in enumerate(chosen):
            take = 1 + index % 3  # vary the take across participants
            row = next((r for r in mine if int(r["participant"]) == participant and int(r["take"]) == take), None)
            if row is None:
                continue
            member = f"hand_gesture_dataset_videos/class_{gesture:02d}/User{participant}_/User{participant}_{take}.avi"
            scratch = out / f"_tmp_{gesture:02d}.avi"
            scratch.write_bytes(archive.read(member))
            capture = cv2.VideoCapture(str(scratch))
            a, b = int(row["segment_first"]), int(row["segment_last"])
            tiles = []
            for frame_index in np.linspace(a, b, COLUMNS).astype(int):
                capture.set(cv2.CAP_PROP_POS_FRAMES, int(frame_index))
                ok, frame = capture.read()
                tile = cv2.resize(frame, (W, H)) if ok else np.zeros((H, W, 3), np.uint8)
                tiles.append(tile)
            capture.release()
            scratch.unlink()
            strip = np.hstack(tiles)
            cv2.putText(strip, f"u{participant:02d} t{take} ({b - a + 1}f)", (6, 18), 0, 0.55, (0, 255, 255), 2)
            strips.append(strip)
        cv2.imwrite(str(out / f"class_{gesture:02d}.jpg"), np.vstack(strips), [cv2.IMWRITE_JPEG_QUALITY, 80])
        print("class", gesture, [int(r) for r in chosen], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
