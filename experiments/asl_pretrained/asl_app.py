"""Standalone webcam test of the pretrained ASL model. Does not touch Gestro.

    live   : camera + landmarks + prediction. SPACE starts/stops a manual capture; it is classified as one sign.
             L toggles a rolling window (last 2 s, only while a hand is visible) to see automatic behaviour.
    guided : pick an expected word, capture, see correct/incorrect, retry or continue. Attempts go to results/attempts.csv.
    idle   : counts false activations while NO sign is performed (hands resting in view, or out of view).
Keys: Q or ESC quits (camera is released). Predictions below --threshold are shown as UNCERTAIN, never forced.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import psutil

from asl_core import Extractor, Grabber, SignModel, usable

HERE = Path(__file__).parent
RESULTS = HERE / "results"
WORDS = ["hello", "bye", "thankyou", "please", "yes", "no", "wait", "go", "water", "food", "happy", "sad", "sleep", "open", "close"]
SHOW = {"thankyou": "Thank you"}
WINDOW_S, WINDOW_EVERY_S = 2.0, 0.5
PROCESS = psutil.Process()


def links(word: str) -> str:
    return (f"https://www.lifeprint.com/asl101/pages-signs/{word[0]}/{word}.htm  |  https://www.signingsavvy.com/search/{word}")



class Stats:
    def __init__(self):
        self.landmark_ms, self.model_ms, self.e2e_ms, self.rss = [], [], [], []
        self.times: list[float] = []

    def frame(self, ms: float) -> None:
        self.landmark_ms.append(ms)
        self.times = (self.times + [time.perf_counter()])[-60:]
        if len(self.landmark_ms) % 30 == 0:
            self.rss.append(PROCESS.memory_info().rss / 2**20)

    def fps(self) -> float:
        return (len(self.times) - 1) / (self.times[-1] - self.times[0]) if len(self.times) > 5 and self.times[-1] > self.times[0] else 0.0

    def summary(self, camera_fps: float) -> dict:
        med = lambda v: round(statistics.median(v), 1) if v else None  # noqa: E731
        return {"camera_fps_last": round(camera_fps, 1), "landmark_fps_last": round(self.fps(), 1),
                "landmark_ms_median": med(self.landmark_ms), "landmark_ms_p95": round(float(np.percentile(self.landmark_ms, 95)), 1) if self.landmark_ms else None,
                "model_ms_median": med(self.model_ms), "model_ms_max": round(max(self.model_ms), 1) if self.model_ms else None,
                "end_to_end_ms_median": med(self.e2e_ms), "rss_mb_median": med(self.rss), "rss_mb_max": round(max(self.rss), 1) if self.rss else None,
                "frames": len(self.landmark_ms)}


def text(img, lines, x=10, y=24, scale=0.6, color=(255, 255, 255)):
    for i, line in enumerate(lines):
        c = color
        if isinstance(line, tuple):
            line, c = line
        cv2.putText(img, line, (x, y + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(img, line, (x, y + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, scale, c, 1, cv2.LINE_AA)


def verdict(model: SignModel, probs: np.ndarray, threshold: float):
    top = model.top(probs)
    return top, top[0][1] >= threshold


def run(args) -> int:
    model, extractor, grabber, stats = SignModel(), Extractor(args.complexity), Grabber(args.camera), Stats()
    grabber.start()
    RESULTS.mkdir(exist_ok=True)
    guided = args.mode == "guided"
    word_i = WORDS.index(args.word) if args.word in WORDS else 0
    recording, capture_frames, capture_start = False, [], 0.0
    rolling, last_window = False, 0.0
    window: list[tuple[float, np.ndarray]] = []
    result = None   # (top3, accepted, info) of the latest classification
    seen, idle_events, idle_started, idle_checks, hand = 0, 0, time.perf_counter(), 0, False
    log_path = RESULTS / "attempts.csv"
    new_log = not log_path.exists()
    log = log_path.open("a", newline="", encoding="utf-8")
    writer = csv.writer(log)
    if new_log:
        writer.writerow(["time", "expected", "top1", "top1_prob", "top2", "top3", "accepted", "correct", "top3_hit", "frames_used",
                         "capture_s", "capture_fps", "model_ms", "end_to_end_ms", "mirror", "threshold"])
    shown_word = None
    print("Camera opening. SPACE = start/stop capture, Q = quit." + ("  N/P = next/previous word, R = retry." if guided else ""))
    try:
        while True:
            item, seen = grabber.newest(seen)
            key = cv2.waitKey(1) & 0xFF
            if item is None:
                time.sleep(0.002)
            else:
                frame, stamp = item
                frame = cv2.flip(frame, 1) if args.mirror else frame
                t0 = time.perf_counter()
                landmarks, r = extractor(frame)
                stats.frame((time.perf_counter() - t0) * 1000)
                hand = not np.isnan(landmarks[468:489]).all() or not np.isnan(landmarks[522:543]).all()
                if recording:
                    capture_frames.append((stamp, landmarks))
                window = [(t, l) for t, l in window + [(stamp, landmarks)] if stamp - t <= WINDOW_S]
                extractor.draw(frame, r)
                display = frame if args.mirror else cv2.flip(frame, 1)  # the person always sees a mirror view
                if rolling or args.mode == "idle":
                    now = time.perf_counter()
                    if now - last_window >= WINDOW_EVERY_S:
                        last_window = now
                        share = sum(1 for _, l in window if not np.isnan(l[468:489]).all() or not np.isnan(l[522:543]).all()) / max(1, len(window))
                        seq = usable([l for _, l in window]) if share >= 0.5 and len(window) >= 8 else None
                        if seq is not None:
                            probs, ms = model.predict(seq)
                            stats.model_ms.append(ms)
                            stats.e2e_ms.append((time.perf_counter() - window[-1][0]) * 1000)
                            top, ok = verdict(model, probs, args.threshold)
                            result = (top, ok, f"rolling window, {len(seq)} frames")
                            if args.mode == "idle":
                                idle_checks += 1
                                idle_events += int(ok)
                        else:
                            result = None if args.mode != "idle" else result
            if guided and shown_word != WORDS[word_i]:
                shown_word = WORDS[word_i]
                print(f"\nExpected sign: {SHOW.get(shown_word, shown_word).upper()}\n  Reference (open, do not rely on memory): {links(shown_word)}")
            camera_fps = grabber.fps()
            lines = [f"camera {camera_fps:.0f} fps | landmarks {stats.fps():.0f} fps ({statistics.median(stats.landmark_ms[-30:]) if stats.landmark_ms else 0:.0f} ms)"
                     f" | model {stats.model_ms[-1] if stats.model_ms else 0:.0f} ms | RAM {PROCESS.memory_info().rss / 2**20:.0f} MB"] if item is not None or stats.landmark_ms else ["starting…"]
            if guided:
                w = WORDS[word_i]
                lines += [(f"Expected: {SHOW.get(w, w).upper()}  ({word_i + 1}/{len(WORDS)})", (0, 255, 255)),
                          "SPACE start/stop capture   R retry   N next   P previous"]
            elif args.mode == "idle":
                lines += [(f"IDLE TEST: {args.condition}. Do NOT sign. checks {idle_checks}, false activations {idle_events}", (0, 255, 255))]
            else:
                lines += ["SPACE start/stop capture   L rolling window " + ("ON" if rolling else "OFF")]
            if recording:
                lines += [(f"RECORDING {time.perf_counter() - capture_start:.1f}s  {len(capture_frames)} frames (SPACE to stop)", (0, 0, 255))]
            elif item is not None and not hand and args.mode != "idle":
                lines += [("no hand in view", (200, 200, 200))]
            if result:
                top, ok, info = result
                lines += [(("RECOGNISED: " if ok else "UNCERTAIN (below threshold): ") + f"{top[0][0]}  {top[0][1]:.2f}", (0, 255, 0) if ok else (0, 165, 255)),
                          f"2) {top[1][0]} {top[1][1]:.2f}   3) {top[2][0]} {top[2][1]:.2f}", info]
            if item is not None:
                text(display, lines)
                cv2.imshow("ASL pretrained model test (Q quits)", display)

            if key in (ord("q"), 27):
                break
            if key == ord("l") and args.mode == "live":
                rolling, result = not rolling, None
            if guided and key in (ord("n"), ord("p")):
                word_i, result = (word_i + (1 if key == ord("n") else -1)) % len(WORDS), None
            if guided and key == ord("r"):
                result = None
            if key == ord(" ") and args.mode != "idle":
                if not recording:
                    recording, capture_frames, capture_start, result = True, [], time.perf_counter(), None
                else:
                    recording = False
                    ended = time.perf_counter()
                    seq = usable([l for _, l in capture_frames])
                    seconds = ended - capture_start
                    if seq is None:
                        result = ([("no valid sign", 0.0)] * 3, False, "too few frames with hands/face: nothing classified")
                    else:
                        probs, ms = model.predict(seq)
                        e2e = (time.perf_counter() - ended) * 1000
                        stats.model_ms.append(ms)
                        stats.e2e_ms.append(e2e)
                        top, ok = verdict(model, probs, args.threshold)
                        result = (top, ok, f"{len(seq)} of {len(capture_frames)} frames used, {seconds:.1f}s, model {ms:.0f} ms")
                        expected = WORDS[word_i] if guided else ""
                        writer.writerow([datetime.now().isoformat(timespec="seconds"), expected, top[0][0], f"{top[0][1]:.4f}", top[1][0], top[2][0],
                                         int(ok), int(ok and top[0][0] == expected) if guided else "", int(expected in [t[0] for t in top]) if guided else "",
                                         len(seq), f"{seconds:.2f}", f"{len(capture_frames) / seconds:.1f}", f"{ms:.0f}", f"{e2e:.0f}", int(args.mirror), args.threshold])
                        log.flush()
                        if guided:
                            hit = top[0][0] == expected
                            result = (top, ok, ("CORRECT" if hit and ok else "WRONG" if ok else "REJECTED (uncertain)") + f" | expected {expected} | " + result[2])
            if args.mode == "idle" and time.perf_counter() - idle_started >= args.seconds:
                break
    finally:
        summary = stats.summary(grabber.fps())
        grabber.close()
        cv2.destroyAllWindows()
        log.close()
        if args.mode == "idle":
            summary.update(condition=args.condition, seconds=args.seconds, window_checks=idle_checks, false_activations=idle_events, threshold=args.threshold)
        (RESULTS / f"perf_{args.mode}_{datetime.now():%H%M%S}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        print(json.dumps(summary, indent=1))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["live", "guided", "idle"])
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--threshold", type=float, default=0.5, help="softmax score below this is UNCERTAIN (not tuned; not accuracy)")
    p.add_argument("--complexity", type=int, default=1, choices=[0, 1, 2], help="MediaPipe Holistic model complexity")
    p.add_argument("--mirror", action="store_true", help="feed the model a horizontally flipped frame (test only)")
    p.add_argument("--word", default="hello")
    p.add_argument("--condition", default="hands_resting", choices=["hands_resting", "hands_out_of_view"])
    p.add_argument("--seconds", type=float, default=30)
    return run(p.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
