"""Run one guided trial per gesture with validation photographs as the camera.

    python scripts/replay_lab_check.py

The real camera session, sandboxed detector (VIDEO mode), E8, command engine and
lab recorder are used; only the camera is replaced. Each photograph is held still,
so this checks the wiring and measures speed. It is NOT live accuracy. Results go
to artifacts/results/lab_replay/, apart from real sessions.
"""

from __future__ import annotations

import json
import sys
import time

import cv2

from gesturecontrol.vision.config import REPOSITORY

sys.path.insert(0, str(REPOSITORY / "backend"))
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas.lab import DatasetRun, GuidedSetup  # noqa: E402
from app.services import camera_session, dataset_service, lab_metrics  # noqa: E402

OUTPUT = REPOSITORY / "artifacts" / "results" / "lab_replay"
DATASET = REPOSITORY / "data" / "raw" / "hagrid" / "hagrid-sample-30k-384p"


class ReplayCamera:
    image = None

    def __enter__(self):
        return self

    def __exit__(self, *details):
        pass

    def read(self):
        time.sleep(1 / 30)
        return self.image


def main() -> int:
    gestures = lab_metrics.command_gestures()
    samples = dataset_service.load_samples(
        DatasetRun(partition="validation", gestures=gestures, per_gesture=1, seed=0))
    images = {label: cv2.imread(str(DATASET / rows.iloc[0]["image_path"]))
              for label, _, rows in samples}
    camera = ReplayCamera()
    camera.image = images[gestures[0]]
    camera_session.NO_CLIENT_GRACE = 3600  # no browser is attached

    app = create_app(Settings(api_token="replay-check-" + "x" * 32), frontend_dist=None)
    services = app.state.services
    services.session.camera_factory = lambda: camera
    services.lab.folder = OUTPUT / "sessions"
    with TestClient(app):
        services.session.start()
        deadline = time.monotonic() + 120
        while services.session.status().state != "running":
            if time.monotonic() > deadline or services.session.status().state == "error":
                print("The camera session did not start:", services.session.status())
                return 1
            time.sleep(0.2)
        services.lab.create(GuidedSetup(participant="P00", purpose="development",
                                        hands="Right", shuffle=False))
        while services.lab.holds_gestures:
            label = services.lab.state()["trial"]["expected"][0]
            camera.image = images[label]
            time.sleep(0.5)
            services.lab.start_trial()
            while services.lab.state()["phase"] in ("countdown", "recording"):
                time.sleep(0.2)
            if services.lab.state()["phase"] != "confirm":
                print("Trial aborted:", services.lab.notice)
                return 1
            services.lab.confirm(True, None, "")
        session = services.lab.session
        services.session.stop()

    summary = lab_metrics.summarize([session])
    rows = [{"gesture": t["expected"][0], "predicted": t["predicted"], "verdict": t["verdict"],
             "commands": [c["command"] for c in t["commands"]],
             "command_latency_ms": t["command_latency_ms"], "fps": t["fps"]}
            for t in session["trials"]]
    report = {
        "what": "replayed validation photographs, one per gesture; not live accuracy",
        "trials": rows, "fps": summary["fps"], "processing_ms": summary["processing_ms"],
        "command_latency_ms": summary["command_latency_ms"],
        "most_commands_in_one_trial": max(len(r["commands"]) for r in rows),
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
