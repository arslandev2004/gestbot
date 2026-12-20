"""Measures the running backend's own pipeline numbers, no person needed (hands out of view still costs frames).

    .\\.venv\\Scripts\\python.exe scripts/measure_pipeline.py --seconds 20

For each engine (hand detector, then ASL Holistic) it starts the camera session, reads the backend's once-a-second
performance.metrics events and prints medians: processing fps, camera fps, share of camera frames not analysed,
landmark time, end-to-end latency, and the largest gap between consecutive frames. Writes results/pipeline_<time>.json.
"""
from __future__ import annotations

import argparse
import json
import statistics
import threading
import time
from pathlib import Path

from guided_live_test import ORIGIN, Collector, call, wait_for


def median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 1) if values else None


def measure(collector: Collector, seconds: float) -> dict:
    start = time.perf_counter()
    time.sleep(seconds)
    events = collector.between(start, time.perf_counter(), ("performance.metrics",))
    pick = lambda key: [e["payload"].get(key) for e in events]
    return {"seconds": seconds, "metric_events": len(events), "fps": median(pick("fps")), "camera_fps": median(pick("camera_fps")),
            "dropped_percent": median(pick("dropped_percent")), "landmark_ms": median(pick("inference_ms")),
            "processing_ms": median(pick("processing_ms")), "latency_ms": median(pick("latency_ms"))}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=20)
    args = parser.parse_args()
    collector = Collector()
    collector.start()
    call("POST", "/session/start")
    wait_for(lambda: call("GET", "/session").get("state") == "running", 120, "the camera session")
    result = {"hand_detector": measure(collector, args.seconds)}
    call("POST", "/asl/activate")
    wait_for(lambda: call("GET", "/asl/status")["runtime"]["state"] in ("ready", "error"), 900, "the ASL worker")
    time.sleep(2)
    call("POST", "/asl/activate")  # resets the counters so start-up is not counted
    metrics = measure(collector, args.seconds)
    runtime = call("GET", "/asl/status")["runtime"]
    result["asl_holistic"] = {"seconds": args.seconds, "processing_fps": runtime["processing_fps"], "landmark_ms": runtime["extract_ms"],
                              "model_ms": runtime["inference_ms"], "max_frame_gap_ms": runtime["max_frame_gap_ms"],
                              "camera_fps": metrics["camera_fps"], "dropped_percent": metrics["dropped_percent"],
                              "segments": runtime["segments"], "accepted": runtime["accepted"],
                              "rejected_low_confidence": runtime["rejected_low_confidence"], "rejected_too_short": runtime["rejected_too_short"]}
    call("POST", "/asl/deactivate")
    time.sleep(1)
    call("POST", "/session/stop")
    collector.stopped.set()
    out = Path(__file__).resolve().parents[1] / "results" / f"pipeline_{time.strftime('%Y%m%d_%H%M%S')}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2), "\nSaved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
