"""Runs INSIDE the AppContainer: MediaPipe Holistic and the pretrained sign model. Frames in, small answers out.

Protocol (JSON line, optionally followed by raw bytes):
  {"width": w, "height": h, "ts": ms}  + w*h*3 BGR bytes -> {"ms", "hands": 0..2, "usable": bool, "lh": 21x3|null, "rh": 21x3|null}
  {"predict": n, "dump": bool}                    -> {"top": [[word, probability], ...], "ms", "frames": k [, "landmarks": base64 npy, "ts": [...]]}
  {"probe": true}                                 -> {"network_blocked": bool}
Frames and landmarks stay in this process; only words and numbers leave. One extractor, no HandLandmarker.
"""

from __future__ import annotations

import base64
import io
import json
import socket
import sys
import time
from collections import deque
from pathlib import Path

HISTORY = 160  # frames kept (about 5 s at 30 fps)


def network_blocked() -> bool:
    try:
        socket.create_connection(("1.1.1.1", 443), 5).close()
    except OSError as error:
        return getattr(error, "winerror", None) == 10013
    return False


def model_folder() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here.parents[3] / "assets" / "asl", here.parents[3] / "experiments" / "asl_pretrained" / "model"):
        if (candidate / "model.tflite").exists():
            return candidate
    raise FileNotFoundError("model.tflite not found")


def main() -> int:
    if not network_blocked():
        print(json.dumps({"error": "network is not blocked; nothing was processed"}), flush=True)
        return 2
    import numpy as np
    import cv2
    import mediapipe as mp
    from ai_edge_litert.interpreter import Interpreter
    from gesturecontrol.asl import core

    folder = model_folder()
    interpreter = Interpreter(model_path=str(folder / "model.tflite"))
    runner = interpreter.get_signature_runner("serving_default")
    names = {v: k for k, v in json.loads((folder / "sign_to_prediction_index_map.json").read_text()).items()}
    holistic = mp.solutions.holistic.Holistic(static_image_mode=False, model_complexity=1, refine_face_landmarks=False,
                                              min_detection_confidence=0.5, min_tracking_confidence=0.5)
    history: deque = deque(maxlen=HISTORY)

    def send(reply: dict) -> None:
        print(json.dumps(reply), flush=True)

    # Warm up: the first frame and the first inference build their graphs (seconds); do that before "ready", not
    # inside the first real frame, so it is not counted as a camera gap.
    blank = np.zeros((480, 640, 3), np.uint8)
    holistic.process(cv2.cvtColor(blank, cv2.COLOR_BGR2RGB))
    runner(inputs=np.zeros((3, core.ROWS, 3), np.float32))
    send({"ready": True, "network_blocked": True, "model": folder.name})
    source = sys.stdin.buffer
    while line := source.readline():
        request = json.loads(line)
        try:
            if request.get("probe"):
                send({"network_blocked": network_blocked()})
            elif "predict" in request:
                recent = list(history)[-int(request["predict"]):]
                frames = core.usable([row for _, row in recent])
                if frames is None:
                    send({"top": [], "ms": 0.0, "frames": 0})
                    continue
                start = time.perf_counter()
                out = runner(inputs=frames.astype(np.float32))
                ms = (time.perf_counter() - start) * 1000
                probs = core.softmax(next(iter(out.values())))
                top = [[names[int(i)], float(probs[i])] for i in np.argsort(probs)[::-1][:3]]
                reply = {"top": top, "ms": ms, "frames": int(len(frames))}
                if request.get("dump"):  # numbers only, never an image: for offline diagnosis on this computer
                    buffer = io.BytesIO()
                    np.save(buffer, np.stack([row for _, row in recent]).astype(np.float16))
                    reply["landmarks"] = base64.b64encode(buffer.getvalue()).decode()
                    reply["ts"] = [t for t, _ in recent]
                send(reply)
            else:
                width, height = request["width"], request["height"]
                data = source.read(width * height * 3)
                if len(data) != width * height * 3:
                    return 0
                image = np.frombuffer(data, np.uint8).reshape(height, width, 3)
                start = time.perf_counter()
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                found = holistic.process(rgb)
                row = np.full((core.ROWS, 3), np.nan, np.float32)
                for part, first, count in ((found.face_landmarks, 0, 468), (found.left_hand_landmarks, 468, 21),
                                           (found.pose_landmarks, 489, 33), (found.right_hand_landmarks, 522, 21)):
                    if part is not None:
                        row[first:first + count] = [(p.x, p.y, p.z) for p in part.landmark]
                history.append((request.get("ts", 0.0), row))
                hand = lambda first: None if np.isnan(row[first]).any() else np.round(row[first:first + 21], 4).tolist()
                send({"ms": (time.perf_counter() - start) * 1000, "hands": core.hands_visible(row),
                      "usable": not bool(np.isnan(row[core.USED]).all()), "lh": hand(468), "rh": hand(522)})
        except Exception as error:  # reported per request; the worker keeps serving
            send({"error": f"{type(error).__name__}: {error}"})
    holistic.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
