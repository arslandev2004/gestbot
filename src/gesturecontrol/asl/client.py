"""The parent's side of the ASL worker. It never imports MediaPipe or the model; any failure raises, no fallback."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time

import numpy as np

from gesturecontrol.vision import isolation
from gesturecontrol.vision.isolated_client import _pipe


class AslWorker:
    def __init__(self, timeout_s: float = 20.0):
        self._timeout = timeout_s
        self._closed = False
        self.extract_ms: list[float] = []
        self.round_trip_ms: list[float] = []
        child_in, to_child = _pipe()
        from_child, child_out = _pipe()
        self._log = tempfile.TemporaryFile()
        try:
            self._process, self.pid = isolation.launch(
                ["-m", "gesturecontrol.asl.worker"], child_in, child_out, self._log.fileno(), profile="asl")
        except BaseException:
            os.close(to_child)
            os.close(from_child)
            self._log.close()
            raise
        finally:
            os.close(child_in)
            os.close(child_out)
        try:  # same best-effort priority as the hand worker: landmarks are the slowest step of every frame
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(int(self._process)), 0x8000)  # above normal
        except Exception:
            pass
        self._send = os.fdopen(to_child, "wb")
        self._receive = os.fdopen(from_child, "rb")
        ready = self._exchange(None, timeout_s=120)
        if not ready.get("network_blocked"):
            self._fail(f"the ASL worker did not prove isolation: {ready}")

    def _exchange(self, message: bytes | None, timeout_s: float | None = None) -> dict:
        watchdog = threading.Timer(timeout_s or self._timeout, lambda: isolation.terminate(self.pid))
        watchdog.start()
        try:
            if message is not None:
                self._send.write(message)
                self._send.flush()
            while line := self._receive.readline():
                if line.startswith(b"{"):
                    return json.loads(line)
        except (OSError, ValueError) as error:
            self._fail(f"lost contact with the worker: {error}")
        finally:
            watchdog.cancel()
        self._fail("the worker stopped")

    def _fail(self, reason: str):
        self._log.seek(0)
        log = self._log.read().decode(errors="replace")[-1500:]
        self.close()
        raise isolation.IsolationError(f"ASL worker failed: {reason}\n{log}")

    def frame(self, image_bgr: np.ndarray, ts: float = 0.0) -> dict:
        """Landmarks of one frame stay inside the worker. Returns {"ms", "hands", "usable"}."""
        height, width = image_bgr.shape[:2]
        start = time.perf_counter()
        reply = self._exchange(json.dumps({"width": width, "height": height, "ts": ts}).encode() + b"\n" + image_bgr.tobytes())
        if "error" in reply:
            raise RuntimeError(reply["error"])
        self.round_trip_ms.append((time.perf_counter() - start) * 1000)
        self.extract_ms.append(reply["ms"])
        return reply

    def predict(self, frames: int, dump: bool = False) -> dict:
        reply = self._exchange(json.dumps({"predict": int(frames), "dump": dump}).encode() + b"\n", timeout_s=60)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def verify_network_blocked(self) -> bool:
        return self._exchange(b'{"probe": true}\n').get("network_blocked") is True

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._send.close()
        except OSError:
            pass
        isolation.wait(self._process, 15)
        self._receive.close()
        self._log.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
