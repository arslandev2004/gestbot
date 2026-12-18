"""Pilot statistics and the E8 interference experiment (no training, nothing changed).

Reads the pilot landmarks, runs the application's E8 recognizer, prediction
conversion and command engine over every frame, and also compares the shared
VIDEO-mode landmarker with a fresh one per video. Output:
artifacts/results/dynamic_pilot/report.json. Exit codes: 0 done, 2 refused.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

from gesturecontrol.dataset import splits
from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import interference
from gesturecontrol.dynamic.extraction import Tracker
from gesturecontrol.vision.config import REPOSITORY
from gesturecontrol.vision.isolated_client import IsolatedVideoLandmarker

sys.path.insert(0, str(REPOSITORY / "backend"))
from app.adapters.recognizer_adapter import load_e8_adapter  # noqa: E402
from app.schemas.prediction import Prediction  # noqa: E402
from app.services.lab_metrics import ShadowEngine  # noqa: E402
from app.services.recognition_service import to_prediction  # noqa: E402

OUTPUT = REPOSITORY / "artifacts/results/dynamic_pilot"


def predict(hands, results) -> list[Prediction]:
    """As RecognitionService.process_hands does for one frame."""
    if hands is None:
        return [Prediction(status="not_detected", rejection_reason="detector_failed")]
    if not hands:
        return [Prediction(status="no_hand", rejection_reason="no_hand")]
    return [to_prediction(result, i) for i, result in enumerate(results)]


def engine():
    """A fresh real command engine for one video."""
    shadow = ShadowEngine([])

    def step(predictions, now: float):
        issued = shadow.frame(predictions, now)
        return issued["command"] if issued else None

    return step


def resource_summary(rows: list[dict]) -> dict:
    def column(name):
        return np.array([float(r[name]) for r in rows if r[name] not in ("", "None")])

    def spread(values):
        return {"median": float(np.median(values)), "min": float(values.min()),
                "max": float(values.max()), "total": float(values.sum())}

    frames = column("frames")
    return {
        "videos": len(rows), "frames": int(frames.sum()),
        "frames_missing": int((column("expected_frames") - frames).sum()),
        "hand_detection_rate": float(column("frames_with_hand").sum() / frames.sum()),
        "frames_two_hands": int(column("frames_two_hands").sum()),
        "detector_errors": int(column("detector_errors").sum()),
        "segment_detected_share": spread(column("segment_detected_share")),
        "seconds_per_video": spread(column("total_s")),
        "detect_ms_per_frame": float(column("detect_s").sum() / frames.sum() * 1000),
        "decode_ms_per_frame": float(column("decode_s").sum() / frames.sum() * 1000),
        "main_memory_mb_max": float(column("main_mb").max()),
        "worker_memory_mb_max": float(column("worker_mb").max()),
        "video_bytes": spread(column("video_bytes")),
        "landmark_bytes": spread(column("landmark_bytes")),
        "feature_bytes": spread(column("feature_bytes")),
    }


def reset_check(root: Path, videos: list, config: dict, count: int = 4) -> list[dict]:
    """Is one shared landmarker with black frames as good as a new one per video?"""
    frame, folder = config["frame"], REPOSITORY / "data/raw/dhg/videos"
    out = []
    for video in videos[:: max(1, len(videos) // count)][:count]:
        with IsolatedVideoLandmarker() as fresh:
            arrays, _ = Tracker(fresh, frame["width"], frame["height"], 0).process(
                folder / f"{video.key}.avi")
        with np.load(ds.output_path(root, video, config)) as stored:
            same = stored["present"] == arrays["present"]
            both = stored["present"] & arrays["present"]
            gap = np.abs(stored["landmarks"][..., :2] - arrays["landmarks"][..., :2])[both]
            out.append({"key": video.key, "frames": len(same),
                        "frames_with_different_hands": int((~same.all(axis=1)).sum()),
                        "landmark_gap_px_mean": float(gap.mean() * frame["width"])
                        if len(gap) else None})
    return out


def main() -> int:
    splits.block_sealed_test()  # nothing of a test participant can be opened here
    config = ds.load_config()
    root = REPOSITORY / config["output"] / "pilot"
    timing = ds.load_timing(REPOSITORY / config["dataset"]["timing"])
    ledger = root / "videos.csv"
    if not ledger.exists():
        print("REFUSED: run extract_dynamic.py --subset pilot first", file=sys.stderr)
        return 2
    with open(ledger, newline="") as handle:
        rows = list({r["key"]: r for r in csv.DictReader(handle)}.values())
    if any(r["subset"] == "test" for r in rows):
        print("REFUSED: the pilot ledger contains a test participant", file=sys.stderr)
        return 2
    adapter = load_e8_adapter()
    videos, hands_count = [], {"Left": 0, "Right": 0, "Unknown": 0}
    selected = []
    for row in rows:
        video = ds.Video("", int(row["gesture"]), int(row["participant"]), int(row["take"]))
        selected.append(video)
        with np.load(ds.output_path(root, video, config)) as stored:
            arrays = {k: stored[k] for k in stored.files}
        for hand in arrays["handedness"][arrays["present"]]:
            hands_count[{0: "Left", 1: "Right"}.get(int(hand), "Unknown")] += 1
        records = interference.run_video(
            arrays, timing[video.gesture, video.participant, video.take],
            adapter.recognize, predict, engine())
        videos.append({"key": video.key, "gesture": video.gesture, "records": records})
    report = {
        "participants": sorted({v.participant for v in selected}),
        "resources": resource_summary(rows), "handedness": hands_count,
        "model": {"name": adapter.details.name, "version": adapter.details.version,
                  "threshold": adapter.details.threshold},
        "score_bins": [0.0, 0.5, 0.8, 0.9, 1.0],
        "interference": interference.summarise(videos),
        "reset_check": reset_check(root, selected, config),
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
