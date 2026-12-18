"""Hand landmarks and dyn-v1 features for the dynamic gesture videos.

  --subset pilot   54 videos, non-test participants only (configs/dynamic_gestures.json)
  --subset all     every video; needs the verified full archive
  --fetch          download the selected videos one by one (kept in data/raw/dhg/videos)
                   instead of reading the archive

Resumable: a video with an existing output is skipped, nothing is overwritten and
originals are never deleted. MediaPipe runs in the no-network sandbox. Test
participants are written under sealed_test. Exit codes: 0 done, 2 refused.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features, remote
from gesturecontrol.dynamic.extraction import Tracker
from gesturecontrol.utils import resources
from gesturecontrol.vision.config import REPOSITORY
from gesturecontrol.vision.isolated_client import IsolatedVideoLandmarker

URL = "https://zenodo.org/api/records/16040322/files/hand_gesture_dataset_videos.zip/content"
FIELDS = ("key", "gesture", "participant", "take", "subset", "frames", "expected_frames",
          "frames_with_hand", "frames_two_hands", "detector_errors", "segment_first",
          "segment_last", "segment_detected_share", "video_bytes", "landmark_bytes",
          "feature_bytes", "copy_s", "decode_s", "detect_s", "total_s", "main_mb", "worker_mb")


def fetch(videos: list, folder: Path, config: dict, workers: int = 4) -> None:
    """Each missing video, CRC-checked, saved whole or not at all."""
    spec = config["dataset"]
    folder.mkdir(parents=True, exist_ok=True)
    missing = [v for v in videos if not (folder / f"{v.key}.avi").exists()]
    if not missing:
        return

    def work(group):
        with zipfile.ZipFile(remote.RemoteFile(URL, spec["archive_bytes"])) as z:
            for video in group:
                with ds.temporary_video(z, video, folder / "incoming") as path:
                    path.replace(folder / f"{video.key}.avi")
                print("fetched", video.key, flush=True)

    with cf.ThreadPoolExecutor(workers) as pool:
        list(pool.map(work, [missing[i::workers] for i in range(workers)]))


def remote_listing(config: dict) -> list:
    spec = config["dataset"]
    with zipfile.ZipFile(remote.RemoteFile(URL, spec["archive_bytes"])) as z:
        return sorted((ds.parse_name(n) for n in z.namelist() if n.endswith(".avi")),
                      key=lambda v: (v.gesture, v.participant, v.take))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subset", choices=("pilot", "all"), required=True)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    config = ds.load_config()
    archive_path = REPOSITORY / config["dataset"]["archive"]
    videos_folder = archive_path.parent / "videos"
    root = REPOSITORY / config["output"] / args.subset
    timing = ds.load_timing(REPOSITORY / config["dataset"]["timing"])
    try:
        if args.fetch:
            if args.subset != "pilot":
                raise ds.DatasetError("--fetch is for the pilot; use download_dynamic.py")
            videos = ds.pilot_selection(remote_listing(config), config)
            started = time.perf_counter()
            fetch(videos, videos_folder, config)
            print(f"videos ready after {time.perf_counter() - started:.0f} s", flush=True)
            archive = None
        else:
            if not archive_path.exists():
                raise ds.DatasetError("The verified archive is not there; download it or --fetch")
            videos = ds.list_videos(archive_path, config)
            if args.subset == "pilot":
                videos = ds.pilot_selection(videos, config)
            archive = zipfile.ZipFile(archive_path)

        frame = config["frame"]
        root.mkdir(parents=True, exist_ok=True)
        ledger = root / "videos.csv"
        new = not ledger.exists()
        with IsolatedVideoLandmarker() as landmarker, open(ledger, "a", newline="") as handle:
            if not landmarker.verify_network_blocked():
                raise ds.DatasetError("The landmarker is not isolated")
            tracker = Tracker(landmarker, frame["width"], frame["height"], frame["reset_frames"])
            writer = csv.DictWriter(handle, FIELDS)
            if new:
                writer.writeheader()
            for number, video in enumerate(videos, 1):
                target = ds.output_path(root, video, config)
                if target.exists():
                    continue
                t0 = time.perf_counter()
                if archive is None:
                    path = videos_folder / f"{video.key}.avi"
                    arrays, spent = tracker.process(path)
                    copied, size = 0.0, path.stat().st_size
                else:
                    with ds.temporary_video(archive, video, root / "tmp") as path:
                        copied, size = time.perf_counter() - t0, path.stat().st_size
                        arrays, spent = tracker.process(path)
                first, last = timing[video.gesture, video.participant, video.take]
                sequence, extra = features.segment_features(
                    arrays, first, last, config["features"]["steps"])
                identity = {"gesture": np.int32(video.gesture),
                            "participant": np.int32(video.participant),
                            "take": np.int32(video.take),
                            "segment": np.array([first, last], np.int32)}
                feature_path = target.parent.parent.parent / "features" / target.parent.name \
                    / target.name
                save(feature_path, sequence=sequence, **identity,
                     **{k: np.float32(v) for k, v in extra.items()})
                save(target, **arrays, **identity)  # written last: marks the video as done
                hands = arrays["present"].sum(axis=1)
                writer.writerow({
                    "key": video.key, "gesture": video.gesture, "participant": video.participant,
                    "take": video.take, "subset": ds.subset_of(video.participant, config),
                    "frames": spent["frames"], "expected_frames": int(arrays["expected_frames"]),
                    "frames_with_hand": int((hands > 0).sum()),
                    "frames_two_hands": int((hands > 1).sum()),
                    "detector_errors": int(arrays["failed"].sum()),
                    "segment_first": first, "segment_last": last,
                    "segment_detected_share": round(extra["detected_share"], 3),
                    "video_bytes": size, "landmark_bytes": target.stat().st_size,
                    "feature_bytes": feature_path.stat().st_size, "copy_s": round(copied, 3),
                    "decode_s": round(spent["decode_s"], 3),
                    "detect_s": round(spent["detect_s"], 3),
                    "total_s": round(time.perf_counter() - t0, 3),
                    "main_mb": resources.memory_mb()["current"],
                    "worker_mb": resources.process_usage(landmarker.pid)["memory_mb"]})
                handle.flush()
                print(f"{number}/{len(videos)} {video.key} hands {int((hands > 0).sum())}"
                      f"/{spent['frames']} {time.perf_counter() - t0:.1f} s", flush=True)
        (root / "run.json").write_text(json.dumps(
            {"dataset": config["dataset"], "frame": frame,
             "features": features.schema(config["features"]["steps"]),
             "split": ds.split_participants(config)}, indent=2), encoding="utf-8")
    except (ds.DatasetError, zipfile.BadZipFile) as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2
    return 0


def save(path: Path, **arrays) -> None:
    """Whole or not at all."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.stem + ".partial.npz")
    np.savez_compressed(partial, **arrays)
    partial.replace(path)


if __name__ == "__main__":
    sys.exit(main())
