"""Shared pieces: model wrapper, Holistic -> (543, 3) landmark rows, camera grabber.

Landmark layout and the frame filter are copied from the original solution notebook (reference/ISLR_1st_place.ipynb, cell 7-8):
rows 0..467 face, 468..488 left hand, 489..521 pose, 522..542 right hand; x, y, z as MediaPipe Holistic returns them
(x, y normalised to the image, z relative depth); a body part that is not detected is NaN. The model itself contains its
normalisation and padding. Frames in which none of the landmarks it uses were detected are dropped first, as in training.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).parent
ROWS = 543
LIP = [0, 61, 185, 40, 39, 37, 267, 269, 270, 409, 291, 146, 91, 181, 84, 17, 314, 405, 321, 375, 78, 191, 80, 81, 82, 13,
       312, 311, 310, 415, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
NOSE = [1, 2, 98, 327]
REYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 246, 161, 160, 159, 158, 157, 173]
LEYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 466, 388, 387, 386, 385, 384, 398]
LHAND = list(range(468, 489))
RHAND = list(range(522, 543))
USED = LIP + LHAND + RHAND + NOSE + REYE + LEYE


class SignModel:
    def __init__(self, folder: Path = HERE / "model"):
        from ai_edge_litert.interpreter import Interpreter
        self.interpreter = Interpreter(model_path=str(folder / "model.tflite"))
        self.runner = self.interpreter.get_signature_runner("serving_default")
        self.vocab = json.loads((folder / "sign_to_prediction_index_map.json").read_text())
        self.names = {v: k for k, v in self.vocab.items()}

    def predict(self, frames: np.ndarray) -> tuple[np.ndarray, float]:
        """(softmax over 250 signs, latency in ms) for an array (n, 543, 3) of real frames in order."""
        start = time.perf_counter()
        out = self.runner(inputs=frames.astype(np.float32))
        latency = (time.perf_counter() - start) * 1000
        logits = np.asarray(next(iter(out.values())), np.float64).reshape(-1)
        e = np.exp(logits - logits.max())
        return e / e.sum(), latency

    def top(self, probs: np.ndarray, k: int = 3) -> list[tuple[str, float]]:
        return [(self.names[int(i)], float(probs[i])) for i in np.argsort(probs)[::-1][:k]]


def usable(frames: list[np.ndarray]) -> np.ndarray | None:
    """Drop frames where every landmark the model uses is missing. None when too little is left."""
    kept = [f for f in frames if not np.isnan(f[USED]).all()]
    return np.stack(kept) if len(kept) >= 3 else None


class Extractor:
    """MediaPipe Holistic on one BGR frame -> ((543, 3) float32 with NaN for missing parts, holistic results)."""

    def __init__(self, complexity: int = 1):
        import mediapipe as mp
        self.mp = mp
        self.holistic = mp.solutions.holistic.Holistic(static_image_mode=False, model_complexity=complexity,
                                                       refine_face_landmarks=False, min_detection_confidence=0.5,
                                                       min_tracking_confidence=0.5)

    def __call__(self, frame_bgr: np.ndarray):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        r = self.holistic.process(rgb)
        out = np.full((ROWS, 3), np.nan, np.float32)
        for part, start, count in ((r.face_landmarks, 0, 468), (r.left_hand_landmarks, 468, 21),
                                   (r.pose_landmarks, 489, 33), (r.right_hand_landmarks, 522, 21)):
            if part is not None:
                out[start:start + count] = [(p.x, p.y, p.z) for p in part.landmark]
        return out, r

    def draw(self, frame, r) -> None:
        d, s = self.mp.solutions.drawing_utils, self.mp.solutions.holistic
        for hand in (r.left_hand_landmarks, r.right_hand_landmarks):
            if hand is not None:
                d.draw_landmarks(frame, hand, s.HAND_CONNECTIONS)


class Grabber(threading.Thread):
    """Reads the camera as fast as it delivers and keeps only the newest frame, so slow processing never queues frames."""

    def __init__(self, index: int = 0, width: int = 640, height: int = 480):
        super().__init__(daemon=True)
        self.capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.latest, self.count, self.stop_flag = None, 0, threading.Event()
        self.times: list[float] = []
        self.lock = threading.Lock()

    def run(self) -> None:
        while not self.stop_flag.is_set():
            ok, frame = self.capture.read()
            if not ok:
                time.sleep(0.01)
                continue
            now = time.perf_counter()
            with self.lock:
                self.latest, self.count = (frame, now), self.count + 1
                self.times = (self.times + [now])[-60:]

    def newest(self, after: int):
        with self.lock:
            return (self.latest, self.count) if self.count > after else (None, after)

    def fps(self) -> float:
        with self.lock:
            t = list(self.times)
        return (len(t) - 1) / (t[-1] - t[0]) if len(t) > 5 and t[-1] > t[0] else 0.0

    def close(self) -> None:
        self.stop_flag.set()
        self.join(timeout=2)
        self.capture.release()
