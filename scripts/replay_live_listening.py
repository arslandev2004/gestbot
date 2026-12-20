"""Replay stored TRAINING/VALIDATION landmark recordings through the live-listening path (no camera, no sealed test).
Reports, per video, what live listening said and when, relative to the annotated gesture, and the per-evaluation cost."""
import sys, time, csv, collections
import numpy as np
sys.path[:0] = ["backend", "src"]
from app.api.websocket.manager import EventManager
from app.services import dynamic_shadow as ds
from gesturecontrol.vision.config import REPOSITORY
from gesturecontrol.vision.hand_landmarker import DetectedHand

rows = list(csv.DictReader(open(REPOSITORY / "data/processed/dynamic/all/videos.csv")))
SEALED = {"7", "11", "15", "20"}
classes = [int(c) for c in sys.argv[1].split(",")]
parts = sys.argv[2].split(",")  # participants to replay
t = [0.0]
svc = ds.DynamicShadowService(EventManager(8, 4, 1.0), clock=lambda: t[0])
svc._load(); assert svc.model_status == "loaded", svc.model_detail
svc.router = None
out = []; COST = []
for r in rows:
    g = int(r["gesture"]); p = r["participant"].lstrip("0")
    if g not in classes or p not in parts or p in SEALED or r["subset"] == "sealed_test" or r["take"] != "1":
        continue
    d = np.load(REPOSITORY / f"data/processed/dynamic/all/landmarks/development/{r['key']}.npz", allow_pickle=True)
    ts, present, lm, hd = d["timestamp_ms"], d["present"], d["landmarks"], d["handedness"]
    first, last = int(d["segment"][0]), int(d["segment"][1])
    svc._live.clear(); svc._live_streak = (None, 0); svc._live_lock_until = 0.0; svc._last = None; svc.live_ms.clear()
    events = []
    for i in range(len(ts)):
        t[0] = ts[i] / 1000.0
        hands = [DetectedHand("Right", 0.9, lm[i, k], None) for k in range(2) if present[i, k]]
        svc._live.append((float(ts[i]), hands, 640, 480))
        if i % 12 == 11 and len(svc._live) >= 20 and sum(1 for f in list(svc._live)[-20:] if f[1]) >= 12 and t[0] >= svc._live_lock_until:
            before = svc._last
            _t = time.perf_counter(); svc._live_eval(list(svc._live)); COST.append((time.perf_counter() - _t) * 1000)
            if svc._last is not before and svc._last is not None:
                events.append((i, svc._last.class_id, round(svc._last.confidence, 2)))
    ms = sorted(svc.live_ms)
    out.append((r["key"], g, (first, last), len(ts), events, round(ms[len(ms)//2]) if ms else None))
    print(r["key"], "annotated", (first, last), "of", len(ts), "events", events, "eval_ms_median", out[-1][5], flush=True)
ok = sum(1 for o in out if any(e[1] == o[1] for e in o[4]))
wrong = sum(1 for o in out for e in o[4] if e[1] != o[1])
print(f"videos {len(out)}; correct class reported {ok}; wrong-class reports {wrong}; videos with no report {sum(1 for o in out if not o[4])}")
c=sorted(COST); print("real eval ms: median %.0f p95 %.0f max %.0f over %d evaluations" % (c[len(c)//2], c[int(len(c)*.95)], c[-1], len(c)))
