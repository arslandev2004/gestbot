"""Build the ONE shared demonstration-media library for the 27 dynamic gesture classes.

    python scripts/build_media_library.py            # all 27 classes
    python scripts/build_media_library.py 5-9        # a range

Reads the already extracted recordings in data/raw/dhg/videos (the 23 GB archive is NOT needed) and writes, per class,
into assets/media/gestures/:
    class_NN.mp4         H.264 (main profile), 854x480, 30 fps, no audio, faststart; the annotated movement plus 12
                         frames before and after, one source frame per output frame (timing is exact)
    class_NN.jpg         filmstrip of 6 numbered frames across the movement (the Guide's "frames" view)
    class_NN_poster.jpg  one clean still from the middle (thumbnail)
    manifest.json        for every class: source recording, participant, subset, frames, size, checksum, attribution
Every page (Gesture Library, Gesture Guide, Guided Practice) is served from these same files by the backend.

Only DEVELOPMENT recordings (train or validation, participants 1-6, 8-10, 12-14, 16-19, 21): the sealed-test participants
7, 11, 15, 20 and the sealed subset are never opened. Needs `pip install imageio-ffmpeg` (a bundled ffmpeg with libx264).
Source: DHG dataset, Fronteddu, Porcu, Floris, Atzori (University of Cagliari), CC BY 4.0.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VIDEOS = ROOT / "data" / "raw" / "dhg" / "videos"
TABLE = ROOT / "data" / "processed" / "dynamic" / "all" / "videos.csv"
OUT = ROOT / "assets" / "media" / "gestures"
SEALED = {7, 11, 15, 20}  # sealed-test participants: never used here
SIZE, MARGIN, STRIP, TILE = (854, 480), 12, 6, (240, 135)
SOURCE = "DHG dataset, Fronteddu, Porcu, Floris, Atzori, University of Cagliari, CC BY 4.0; training or validation recordings only"


def encoder() -> str:
    import imageio_ffmpeg  # local: only building the library needs it

    return imageio_ffmpeg.get_ffmpeg_exe()


def choose() -> dict[int, dict]:
    pick: dict[int, dict] = {}
    for row in csv.DictReader(TABLE.open(encoding="utf-8")):
        gesture, participant = int(row["gesture"]), int(row["participant"])
        if participant in SEALED or row["subset"] not in ("train", "validation"):
            continue  # a sealed recording is never even looked for on disk
        if (VIDEOS / f"{row['key']}.avi").exists():
            pick.setdefault(gesture, row)
    return pick


def build(gesture: int, row: dict, ffmpeg: str) -> dict:
    assert int(row["participant"]) not in SEALED and row["subset"] in ("train", "validation")
    first, last = int(row["segment_first"]), int(row["segment_last"])
    capture = cv2.VideoCapture(str(VIDEOS / f"{row['key']}.avi"))
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    start, end = max(first - MARGIN, 0), min(last + MARGIN, total - 1)
    capture.set(cv2.CAP_PROP_POS_FRAMES, start)
    strip_at = set(int(i) for i in np.linspace(first, last, STRIP).astype(int))
    tiles: list[np.ndarray] = []
    frames: list[np.ndarray] = []
    for index in range(start, end + 1):
        ok, frame = capture.read()
        if not ok:
            break
        small = cv2.resize(frame, SIZE, interpolation=cv2.INTER_AREA)
        frames.append(small)
        if index in strip_at:
            tile = cv2.resize(frame, TILE, interpolation=cv2.INTER_AREA)
            cv2.putText(tile, str(len(tiles) + 1), (6, 22), 0, 0.7, (255, 255, 255), 2)
            tiles.append(tile)
    capture.release()
    if not frames:
        raise RuntimeError(f"no frames read for class {gesture}")
    while len(tiles) < STRIP:
        tiles.append(np.zeros((TILE[1], TILE[0], 3), np.uint8))
    name = f"class_{gesture:02d}"
    cv2.imwrite(str(OUT / f"{name}.jpg"), np.hstack(tiles[:STRIP]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    cv2.imwrite(str(OUT / f"{name}_poster.jpg"), frames[int(len(frames) * 0.45)], [cv2.IMWRITE_JPEG_QUALITY, 88])
    target = OUT / f"{name}.mp4"
    process = subprocess.Popen(
        [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{SIZE[0]}x{SIZE[1]}", "-r", f"{fps:g}",
         "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-profile:v", "main", "-pix_fmt", "yuv420p",
         "-g", "15", "-movflags", "+faststart", str(target)],
        stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for class {gesture}")
    return {"class": gesture, "file": target.name, "poster": f"{name}_poster.jpg", "filmstrip": f"{name}.jpg",
            "source_recording": row["key"], "participant": int(row["participant"]), "subset": row["subset"],
            "source_frames": [start, end], "movement_frames": [first, last], "frames": len(frames), "fps": fps,
            "seconds": round(len(frames) / fps, 2), "size": list(SIZE), "bytes": target.stat().st_size,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}


def main() -> int:
    low, high = (int(x) for x in (sys.argv[1].split("-") if len(sys.argv) > 1 else ("1", "27")))
    OUT.mkdir(parents=True, exist_ok=True)
    ffmpeg, pick = encoder(), choose()
    manifest_path = OUT / "manifest.json"
    entries = {e["class"]: e for e in json.loads(manifest_path.read_text("utf-8"))["classes"]} if manifest_path.is_file() else {}
    for gesture, row in sorted(pick.items()):
        if low <= gesture <= high:
            entries[gesture] = build(gesture, row, ffmpeg)
            print(f"class {gesture:02d}: {entries[gesture]['frames']} frames, {entries[gesture]['bytes'] // 1024} KiB", flush=True)
    manifest = {"source": SOURCE, "license": "CC BY 4.0", "format": "H.264 main, yuv420p, 854x480, 30 fps, faststart",
                "classes": [entries[k] for k in sorted(entries)]}
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    total = sum(f.stat().st_size for f in OUT.iterdir())
    print(f"{len(entries)} classes; library {total / 1e6:.1f} MB in {OUT}")
    return 0 if len(entries) == 27 else 1


if __name__ == "__main__":
    sys.exit(main())
