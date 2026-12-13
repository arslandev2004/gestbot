"""Real inference on chosen training or validation images.

Detection and matching are the extraction code (IMAGE mode, in the no-network
sandbox) and the classifier is the loaded E8, so nothing is reimplemented. The
split loader refuses the test set. Results carry no image or participant IDs and
no photographs: only the detected hand points, which stay on this computer.
"""

from __future__ import annotations

import csv
import json
import logging
import random
import threading
from collections.abc import Callable

from app.core.exceptions import SessionActive
from app.core.logging import log
from app.schemas.common import utcnow
from app.schemas.lab import DatasetRun
from app.services.lab_metrics import percentile
from app.services.lab_service import ROOT

COLUMNS = ("data_type", "sample", "expected", "predicted", "score", "handedness", "outcome",
           "detection_ms")
MANIFEST_NUMBERS = ("bbox_x", "bbox_y", "bbox_w", "bbox_h", "image_width", "image_height")


def load_samples(request: DatasetRun) -> list[tuple[str, str, object]]:
    """(expected label, instance_id, all annotated rows of its image)."""
    import pandas as pd

    from gesturecontrol.dataset import splits

    processed = ROOT / "data" / "processed"
    table = splits.load_accounting(request.partition, processed / "splits")
    labels = request.gestures or sorted(set(table["label"]) - {"no_gesture"})
    chooser = random.Random(request.seed)
    picked = []
    for label in labels:
        ids = sorted(table.loc[table["label"] == label, "instance_id"])
        picked += [(label, instance) for instance in
                   chooser.sample(ids, min(request.per_gesture, len(ids)))]
    images = set(table.loc[table["instance_id"].isin([i for _, i in picked]), "image_id"])
    with (processed / "hand_manifest.csv").open(newline="", encoding="utf-8") as file:
        rows = pd.DataFrame([row for row in csv.DictReader(file) if row["image_id"] in images])
    for name in MANIFEST_NUMBERS:
        rows[name] = pd.to_numeric(rows[name], errors="coerce")
    by_instance = dict(zip(rows["instance_id"], rows["image_id"]))
    groups = {image: group for image, group in rows.groupby("image_id")}
    return [(label, instance, groups[by_instance[instance]]) for label, instance in picked]


def open_image_landmarker():
    from gesturecontrol.vision.isolated_client import IsolatedImageLandmarker

    return IsolatedImageLandmarker()  # raises if the network cannot be blocked


def process_sample(detector, instance: str, rows) -> dict:
    """The extraction record of the wanted hand."""
    from gesturecontrol.dataset import landmarks

    rules = json.loads((ROOT / "configs" / "detection_benchmark.json").read_text(encoding="utf-8"))
    folder = ROOT / "data" / "raw" / "hagrid" / "hagrid-sample-30k-384p"
    image, records = landmarks.process_image(detector, folder, rows, rules)
    record = next(r for r in records if r["instance_id"] == instance)
    return {**record, "inference_ms": image["inference_ms"],
            "width": int(rows.iloc[0]["image_width"]),
            "height": int(rows.iloc[0]["image_height"])}


class DatasetService:
    def __init__(self, model, loader: Callable = load_samples,
                 detector_factory: Callable = open_image_landmarker,
                 processor: Callable = process_sample):
        self.model = model
        self.loader, self.detector_factory, self.processor = loader, detector_factory, processor
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._state = self._blank()

    @staticmethod
    def _blank(**fields) -> dict:
        return {"status": "idle", "done": 0, "total": 0, "partition": None, "rows": [],
                "summary": None, "error": None, "finished_at": None, **fields}

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def state(self) -> dict:
        with self._lock:
            return {**self._state, "rows": list(self._state["rows"])}

    def start(self, request: DatasetRun) -> dict:
        self.model.adapter()  # refuses before anything starts
        with self._lock:
            if self.running:
                raise SessionActive("A dataset test is already running.")
            self._stop = threading.Event()
            self._state = self._blank(status="running", partition=request.partition)
            self._thread = threading.Thread(target=self._run, args=(request,), daemon=True,
                                            name="gestro-dataset")
            self._thread.start()
        return self.state()

    def stop(self, timeout: float = 30.0) -> dict:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
        return self.state()

    def _update(self, **fields) -> None:
        with self._lock:
            self._state = {**self._state, **fields}

    def _run(self, request: DatasetRun) -> None:
        try:
            samples = self.loader(request)
            adapter = self.model.adapter()
            self._update(total=len(samples))
            rows = []
            with self.detector_factory() as detector:
                for number, (expected, instance, annotated) in enumerate(samples, 1):
                    if self._stop.is_set():
                        break
                    record = self.processor(detector, instance, annotated)
                    rows.append(self._row(adapter, number, expected, record, request.partition))
                    self._update(done=number, rows=list(rows), summary=summarize(rows))
            self._update(status="stopped" if self._stop.is_set() else "done",
                         finished_at=utcnow().isoformat())
        except Exception as error:
            log("dataset_failed", logging.ERROR, exc_info=True)
            isolation = type(error).__name__ == "IsolationError"
            self._update(status="error", error="The secure sandbox could not run." if isolation
                         else "The dataset test failed. Is the dataset prepared on this computer?")

    def _row(self, adapter, number: int, expected: str, record: dict, partition: str) -> dict:
        row = {"data_type": f"dataset_{partition}", "sample": number, "expected": expected,
               "predicted": None, "score": None, "handedness": None, "outcome": "missed",
               "detection_ms": None, "points": None}
        if record["inference_ms"] is not None:
            row["detection_ms"] = round(record["inference_ms"], 1)
        if record["status"] != "ok":
            row["outcome"] = "error" if record["status"] in ("error", "invalid") else "missed"
            return row
        import numpy as np

        from gesturecontrol.vision.hand_landmarker import DetectedHand

        landmarks = np.frombuffer(record["landmarks"], np.float32).reshape(21, 3)
        hand = DetectedHand(record["handedness"], record["handedness_score"], landmarks, None)
        result = adapter.recognize([hand], record["width"], record["height"])[0]
        if result.status == "invalid":
            row["outcome"] = "error"
            return row
        row.update(
            predicted=result.label, score=round(result.score, 3), handedness=result.handedness,
            outcome="rejected" if result.status == "uncertain"
            else ("correct" if result.label == expected else "incorrect"),
            points=[[round(float(x) * record["width"], 1), round(float(y) * record["height"], 1)]
                    for x, y, _ in landmarks])
        return row


def summarize(rows: list[dict]) -> dict:
    outcomes = {name: sum(r["outcome"] == name for r in rows)
                for name in ("correct", "incorrect", "rejected", "missed", "error")}
    detected = outcomes["correct"] + outcomes["incorrect"] + outcomes["rejected"]
    times = [r["detection_ms"] for r in rows if r["detection_ms"] is not None]
    return {
        "samples": len(rows), **outcomes,
        "accuracy": round(outcomes["correct"] / len(rows), 4) if rows else None,
        "accuracy_when_detected": round(outcomes["correct"] / detected, 4) if detected else None,
        "detection_ms": {"median": percentile(times, 0.5), "p95": percentile(times, 0.95)},
    }
