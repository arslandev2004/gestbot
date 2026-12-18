"""How the static classifier and the command engine react to moving hands.

The recognizer, the prediction conversion and the engine are passed in, so this
measures the application's own code without changing it.
"""

from __future__ import annotations

import numpy as np

from gesturecontrol.vision.hand_landmarker import DetectedHand

SCORE_BINS = (0.0, 0.5, 0.8, 0.9, 1.0 + 1e-9)


def hands_in(arrays: dict, i: int) -> list[DetectedHand]:
    sides = {0: "Left", 1: "Right", -1: "Unknown"}
    return [DetectedHand(sides[int(arrays["handedness"][i, j])],
                         float(arrays["handedness_score"][i, j]),
                         arrays["landmarks"][i, j], None)
            for j in np.flatnonzero(arrays["present"][i])]


def run_video(arrays: dict, segment: tuple[int, int], recognize, predict, engine) -> list[dict]:
    """One record per frame.

    recognize(hands, width, height) -> results; predict(hands, results) -> the
    application's predictions; engine(predictions, seconds) -> command or None.
    """
    width, height = int(arrays["width"]), int(arrays["height"])
    records = []
    for i, stamp in enumerate(arrays["timestamp_ms"]):
        failed = bool(arrays["failed"][i])
        hands = [] if failed else hands_in(arrays, i)
        results = recognize(hands, width, height) if hands else []
        command = engine(predict(None if failed else hands, results), float(stamp) / 1000)
        records.append({
            "frame": i, "moving": segment[0] <= i <= segment[1], "failed": failed,
            "hands": [(r.status, r.label, float(r.score)) for r in results],
            "command": command})
    return records


def summarise(videos: list[dict]) -> dict:
    """videos: [{key, gesture, records}] -> counts inside and outside the gesture."""
    out = {}
    for name, moving in (("during_gesture", True), ("outside_gesture", False)):
        frames = [r for v in videos for r in v["records"] if r["moving"] == moving]
        hands = [h for r in frames for h in r["hands"]]
        scores = np.array([h[2] for h in hands if h[0] != "invalid"])
        commands = [r["command"] for r in frames if r["command"]]
        labels: dict[str, int] = {}
        for status, label, _ in hands:
            if status == "gesture":
                labels[label] = labels.get(label, 0) + 1
        out[name] = {
            "frames": len(frames),
            "frames_without_a_hand": sum(not r["hands"] and not r["failed"] for r in frames),
            "detector_errors": sum(r["failed"] for r in frames),
            "hand_results": len(hands),
            "accepted_gesture": sum(h[0] == "gesture" for h in hands),
            "no_gesture": sum(h[0] == "no_gesture" for h in hands),
            "uncertain": sum(h[0] == "uncertain" for h in hands),
            "accepted_labels": dict(sorted(labels.items(), key=lambda kv: -kv[1])),
            "stop_frames": sum(any(h[0] == "gesture" and h[1] == "stop" for h in r["hands"])
                               for r in frames),
            "commands": len(commands),
            "stop_commands": sum(c == "stop" for c in commands),
            "score_median": float(np.median(scores)) if len(scores) else None,
            "score_histogram": np.histogram(scores, SCORE_BINS)[0].tolist(),
        }

    def any_video(test) -> int:
        return sum(any(test(r) for r in v["records"]) for v in videos)

    stop = lambda r: any(h[0] == "gesture" and h[1] == "stop" for h in r["hands"])  # noqa: E731
    out["videos"] = {
        "total": len(videos),
        "with_a_command_during_gesture": any_video(lambda r: r["moving"] and r["command"]),
        "with_any_command": any_video(lambda r: r["command"]),
        "with_stop_during_gesture": any_video(lambda r: r["moving"] and stop(r)),
        "with_any_stop": any_video(stop),
    }
    per_class = {}
    for gesture in sorted({v["gesture"] for v in videos}):
        group = [v for v in videos if v["gesture"] == gesture]
        hands = [h for v in group for r in v["records"] if r["moving"] for h in r["hands"]]
        per_class[gesture] = {
            "videos": len(group),
            "accepted_share": sum(h[0] == "gesture" for h in hands) / len(hands) if hands else None,
            "videos_with_stop": sum(any(stop(r) for r in v["records"]) for v in group),
            "commands": sorted({r["command"] for v in group for r in v["records"] if r["command"]}),
        }
    out["per_class"] = per_class
    return out
