"""Live test of the DHG dynamic SVM alone, from the webcam. No robot commands; nothing is recorded.

    python scripts/live_dynamic.py [--max-seconds N] [--camera N]

Reuses the camera, the sandboxed hand detector, the sequence buffer and recognition router, and the
verified dyn-v1 SVM loader (`shadow_model.py`). E8 is not run, so the router sees no static results:
a segment is classified when a moving hand comes to rest. Shows class number (`class_NN`, no verified
names), confidence, state and latency. The sealed test is never opened.
"""

from __future__ import annotations

import argparse
import sys
import time

from gesturecontrol.realtime.router import Frame, RecognitionRouter, Route, load_config
from gesturecontrol.realtime.shadow_model import ModelRejected, load_dynamic_model
from gesturecontrol.vision.camera import Camera, CameraError, load_camera_settings
from gesturecontrol.vision.drawing import draw_hands
from gesturecontrol.vision.hand_landmarker import HandLandmarkerError
from gesturecontrol.vision.isolated_client import IsolatedVideoLandmarker
from gesturecontrol.vision.isolation import IsolationError
from gesturecontrol.vision.pipeline import HandPipeline, load_preview_settings
from gesturecontrol.vision.preview import PreviewError, draw_overlay, make_display_frame, run_preview

HOLD_S = 4.0


class DynamicView(HandPipeline):
    def __init__(self, landmarker, model, settings, mirror, camera_index):
        super().__init__(landmarker, settings, mirror, camera_index)
        cfg = load_config()
        self.model = model
        self.router = RecognitionRouter(model.classifier, cfg["movement"], cfg["sequence"], cfg["router"], mapping={})
        self.last, self.last_at, self.classified, self.accepted = None, 0.0, 0, 0
        self.latencies, self.predict_ms = [], []

    def __call__(self, frame, fps):
        start = time.perf_counter()
        hands, inference_ms = self.process(frame)
        height, width = frame.shape[:2]
        t0 = time.perf_counter()
        routing = self.router.process(Frame(start * 1000.0, hands, width, height))
        router_ms = (time.perf_counter() - t0) * 1000
        if routing.dynamic is not None:
            self.classified += 1
            self.accepted += routing.dynamic.accepted
            self.last, self.last_at = routing.dynamic, time.perf_counter()
            self.predict_ms.append(router_ms)
        held = self.last is not None and time.perf_counter() - self.last_at < HOLD_S
        if routing.route is Route.DYNAMIC and routing.reason == "collecting":
            status, shown, confidence = "collecting (hand moving)", "-", "-"
        elif held:
            p = self.last
            status = p.status.value + (f" ({p.reason})" if p.reason else "")
            shown = f"class_{p.label:02d}" if p.label else "-"
            confidence = f"{p.confidence:.2f}" if p.confidence is not None else "-"
        else:
            status, shown, confidence = f"idle ({routing.reason})", "-", "-"
        display = make_display_frame(frame, self.mirror)
        draw_hands(display, self.hands, self.mirror, self.settings.show_landmark_numbers)
        total = (time.perf_counter() - start) * 1000
        self.latencies.append(total)
        draw_overlay(display, [
            "Gestro DHG dynamic SVM (shadow test) - no robot commands",
            f"FPS {fps:.1f}   MediaPipe {inference_ms:.1f} ms   router {router_ms:.2f} ms   total {total:.1f} ms",
            f"Class: {shown}   Confidence: {confidence}   (accepted from {self.model.threshold:.3f})",
            f"State: {status}   movement: {routing.state.value}",
            "Move the hand, then hold still: the gesture is classified. Q/Esc quits"])
        return display


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--camera", type=int, dest="camera_index")
    parser.add_argument("--max-seconds", type=float)
    args = vars(parser.parse_args())
    max_seconds = args.pop("max_seconds")
    try:
        started = time.perf_counter()
        model = load_dynamic_model()
        print(f"dyn-v1 SVM verified and loaded in {time.perf_counter() - started:.2f} s "
              f"(sha256 {model.sha256[:12]}..., threshold {model.threshold}).", flush=True)
        settings = load_camera_settings(**args)
        with IsolatedVideoLandmarker() as landmarker, Camera(settings) as camera:
            view = DynamicView(landmarker, model, load_preview_settings(), settings.mirror_preview, settings.camera_index)
            result = run_preview(camera, max_seconds, render=view)
        lat = sorted(view.latencies[10:]) or [0.0]
        pm = sorted(view.predict_ms) or [0.0]
        print(f"frames {len(view.latencies)}; per-frame total ms median {lat[len(lat) // 2]:.1f} p95 "
              f"{lat[int(len(lat) * 0.95)]:.1f}; segments classified {view.classified}, accepted {view.accepted}; "
              f"classification frame ms median {pm[len(pm) // 2]:.1f}; exit {result['exit_reason']}")
    except (ModelRejected, CameraError, PreviewError, HandLandmarkerError, IsolationError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
