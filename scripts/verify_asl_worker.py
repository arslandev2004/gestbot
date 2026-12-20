"""Plumbing check of the sandboxed ASL worker with NO person: network blocked, frames in, answers out.

    .\\.venv\\Scripts\\python.exe scripts/verify_asl_worker.py

Blank frames contain no hand, so no sign is predicted; this proves isolation and speed, not accuracy.
"""
from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gesturecontrol.asl.client import AslWorker  # noqa: E402

start = time.perf_counter()
with AslWorker() as worker:
    print(f"worker ready in {time.perf_counter() - start:.1f} s")
    print("network blocked (re-probed):", worker.verify_network_blocked())
    frame = np.zeros((480, 640, 3), np.uint8)
    for _ in range(60):
        worker.frame(frame)
    print(f"60 blank frames: extract median {statistics.median(worker.extract_ms):.1f} ms, "
          f"round trip median {statistics.median(worker.round_trip_ms):.1f} ms")
    print("predict on blank frames:", worker.predict(60))
