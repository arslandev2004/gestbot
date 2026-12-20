"""Live check of the shadow-mode pipeline against the real backend, camera and sandbox.

    python scripts/live_shadow_test.py [seconds]

Starts the backend on 127.0.0.1, connects as a browser would, starts the camera session,
records every event for the given time, presses the REST stop button once while running
(measuring the round trip) and writes `artifacts/results/live_shadow/live_shadow.json`.
It sends no gesture itself: what it sees depends on what is in front of the camera.
Nothing leaves this computer and no frame is stored.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[1]
BASE, ORIGIN = "http://127.0.0.1:8000", "http://127.0.0.1:8000"
OUT = ROOT / "artifacts" / "results" / "live_shadow"


def call(method: str, path: str, timeout: float = 20.0) -> tuple[dict, float]:
    request = urllib.request.Request(BASE + path, method=method, headers={"Origin": ORIGIN}, data=b"" if method == "POST" else None)
    start = time.perf_counter()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read() or b"{}")
    return body, (time.perf_counter() - start) * 1000


async def main(seconds: float) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    server = subprocess.Popen([sys.executable, str(ROOT / "backend" / "run.py")], cwd=ROOT,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(60):
            try:
                call("GET", "/api/v1/health" if False else "/api/v1/system/status")
                break
            except Exception:
                await asyncio.sleep(0.5)
        else:
            raise RuntimeError("the backend did not start")
        events = []
        async with websockets.connect("ws://127.0.0.1:8000/ws/events", origin=ORIGIN, max_size=2 ** 20) as ws:
            _, start_ms = call("POST", "/api/v1/session/start")
            began = time.perf_counter()
            stop_ms = None

            async def reader():
                async for raw in ws:
                    message = json.loads(raw)
                    events.append((time.perf_counter() - began, message))

            task = asyncio.create_task(reader())
            await asyncio.sleep(seconds / 2)
            body, stop_ms = await asyncio.to_thread(call, "POST", "/api/v1/robot/stop")
            stop_state = body.get("state")
            await asyncio.sleep(seconds / 2)
            status, _ = call("GET", "/api/v1/dynamic/status")
            call("POST", "/api/v1/session/stop")
            await asyncio.sleep(1)
            task.cancel()
        types = Counter(m["type"] for _, m in events)
        metrics = [m["payload"] for _, m in events if m["type"] == "performance.metrics"]
        dynamic = [m["payload"] for _, m in events if m["type"] == "recognition.dynamic"]
        commands = [m["payload"] for _, m in events if m["type"] == "robot.command"]
        errors = [m["payload"] for _, m in events if m["type"] == "application.error"]
        static = [p for _, m in events if m["type"] == "recognition.prediction" for p in m["payload"]["predictions"]]
        return {
            "seconds": seconds, "events": dict(types), "session_start_request_ms": start_ms,
            "rest_stop_round_trip_ms": stop_ms, "robot_state_after_stop": stop_state,
            "metrics_samples": len(metrics),
            "fps_values": [m["fps"] for m in metrics], "camera_fps_values": [m.get("camera_fps") for m in metrics], "dropped_percent_values": [m.get("dropped_percent") for m in metrics], "latency_ms_values": [m["latency_ms"] for m in metrics],
            "processing_ms_values": [m["processing_ms"] for m in metrics], "inference_ms_values": [m["inference_ms"] for m in metrics],
            "dynamic_events": len(dynamic),
            "dynamic_states": dict(Counter(p["state"] for p in dynamic)), "dynamic_routes": dict(Counter(p["route"] for p in dynamic)),
            "dynamic_labels": dict(Counter(p["label"] for p in dynamic if p["label"])),
            "dynamic_model": sorted({p["model"] for p in dynamic}),
            "dynamic_all_shadow_no_command": all(p["shadow"] and p["command_enabled"] is False for p in dynamic),
            "static_status_counts": dict(Counter(p["status"] for p in static)),
            "static_labels": dict(Counter(p["label"] for p in static if p["label"])),
            "robot_commands": commands, "errors": errors, "shadow_status": status,
        }
    finally:
        server.terminate()
        try:
            server.wait(10)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    result = asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 40.0))
    (OUT / "live_shadow.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("fps_values", "camera_fps_values", "dropped_percent_values", "latency_ms_values", "processing_ms_values", "inference_ms_values", "shadow_status")}, indent=1, default=str))
