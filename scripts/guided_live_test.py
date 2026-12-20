"""Guided webcam test of all three recognisers through the running backend (the same path the web page uses).

    1. .\\.venv\\Scripts\\python.exe backend/run.py            (another PowerShell window)
    2. .\\.venv\\Scripts\\python.exe scripts/guided_live_test.py --phase all --reps 3

You perform each gesture; the script records what the backend actually reported. Nothing is simulated: with no
person in front of the camera every attempt is simply "rejected". Close the web page's camera first (only one session
can hold the camera). Results go to results/live_test/<time>/ (attempts.csv, summary.json, summary.md).

Outcome per attempt (only attempts you confirm you performed properly count towards accuracy):
  correct   the target was the reported result
  wrong     the recogniser reported a DIFFERENT gesture/word (an incorrect recognition)
  rejected  it reported nothing it was sure of (uncertain, no hand, below threshold, too short)
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import threading
import time
import urllib.request
from collections import Counter
from pathlib import Path

ORIGIN = "http://127.0.0.1:8000"
HERE = Path(__file__).resolve().parents[1]

STATIC = {
    "fist": ("Fist", "Close all fingers into a fist, back of the hand to the side, held still."),
    "palm": ("Palm", "Open hand, fingers together, palm facing the camera, held still."),
    "like": ("Like", "Fist with the thumb pointing up."),
    "peace": ("Peace", "Index and middle fingers up in a V, palm facing the camera."),
    "ok": ("OK", "Touch thumb and index fingertips to make a circle, other three fingers up."),
}
DYNAMIC = {  # best cross-validated recall classes that look different from each other (docs/dynamic_class_reliability_cv.csv)
    "class_03": ("Palm lift", "Open palm facing the camera: lift the whole hand straight up once, then hold still."),
    "class_04": ("Palm fold down", "Open palm facing the camera: fold the fingers forward and down once, then hold still."),
    "class_11": ("Fist opens wide", "Start with a closed fist, open it wide to a spread hand once, then hold still."),
    "class_12": ("Hand wave", "Open hand, wave side to side about three times, then hold still."),
    "class_16": ("Palm-up rise", "Palm facing UP, sweep it upward once, then hold still."),
}
LIFEPRINT = "https://www.lifeprint.com/asl101/pages-signs/{0}/{1}.htm"
ASL = {  # words in priority order; text is ONLY what the Lifeprint page itself says (read 2026-12-19)
    "hello": ("Hello", "Lifeprint text: 'wave hello with a side to side movement'. No handshape text: watch the video.", ("h", "hello")),
    "bye": ("Bye", "Lifeprint text (goodbye page): 'Wave good bye with a bending of the large knuckles or at the wrist.'", ("b", "bye")),
    "thankyou": ("Thank you", "Flat hand, fingers near the lips, move the hand forward and a bit down toward the person. Smile.", ("t", "thankyou")),
    "please": ("Please", "Flat dominant hand on the centre of the chest, circling a few times (left, down, right, up).", ("p", "please")),
    "yes": ("Yes", "S hand (fist) raised and lowered at the wrist like a head nodding.", ("y", "yes")),
    "no": ("No", "Lifeprint gives no handshape text: watch the video (a firm single motion, or a double motion).", ("n", "no")),
    "water": ("Water", "W hand (three fingers up, thumb holds the little finger); touch the index finger to the mouth twice.", ("w", "water")),
    "food": ("Food", "Lifeprint has no written description: watch the video.", ("f", "food")),
    "wait": ("Wait", "Hands held up and a bit off to the side, wiggle the fingers (two hands).", ("w", "wait")),
    "happy": ("Happy", "Flat hands, palms toward you, circling forward, down, back, up against the chest, repeated. Smile.", ("h", "happy")),
}
WINDOW = {"static": 4.0, "dynamic": 6.0, "asl": 9.0}


# ---------- pure evaluation (unit-tested without a camera) ----------
def judge_static(events: list[dict], target: str) -> dict:
    seen: Counter = Counter()
    best = 0.0
    rejected = 0
    for event in events:
        predictions = event["payload"].get("predictions", [])
        labels = {p["label"] for p in predictions if p.get("status") == "recognized" and p.get("label")
                  and p["label"] != "no_gesture"}
        if not labels:
            rejected += 1
        for label in labels:
            seen[label] += 1
            if label == target:
                best = max(best, max(p.get("score") or 0 for p in predictions if p.get("label") == target))
    return _outcome(seen, target, best, rejected)


def judge_dynamic(events: list[dict], target: str) -> dict:
    seen: Counter = Counter()
    best = 0.0
    rejected = 0
    last_seq = None
    for event in events:
        payload = event["payload"]
        seq = payload.get("result_seq")
        if seq is None or seq == last_seq:
            continue
        last_seq = seq
        if payload.get("state") == "accepted" and payload.get("label"):
            seen[payload["label"]] += 1
            if payload["label"] == target:
                best = max(best, payload.get("confidence") or 0)
        else:
            rejected += 1
    return _outcome(seen, target, best, rejected)


def judge_asl(events: list[dict], target: str) -> dict:
    seen: Counter = Counter()
    best = 0.0
    rejected = 0
    latency = None
    last_segments = None
    for event in events:
        runtime = event["payload"]
        if runtime.get("segments") == last_segments or not runtime.get("last"):
            continue
        last_segments = runtime["segments"]
        last = runtime["last"]
        if last["status"] == "accepted":
            seen[last["id"]] += 1
            if last["id"] == target:
                best, latency = max(best, last["confidence"]), last.get("latency_ms")
        else:
            rejected += 1
    result = _outcome(seen, target, best, rejected)
    result["result_latency_ms"] = latency
    return result


def _outcome(seen: Counter, target: str, best: float, rejected: int) -> dict:
    wrong = {label: n for label, n in seen.items() if label != target}
    if seen.get(target):
        outcome = "correct"
    elif wrong:
        outcome = "wrong"
    else:
        outcome = "rejected"
    reported = max(seen, key=seen.get) if seen else None
    return {"outcome": outcome, "reported": reported, "confidence": round(best, 3) if best else None,
            "wrong_labels": ";".join(f"{k}x{v}" for k, v in wrong.items()), "rejected_events": rejected}


def window_metrics(events: list[dict]) -> dict:
    def median(key):
        values = [e["payload"][key] for e in events if e["payload"].get(key) is not None]
        return round(statistics.median(values), 1) if values else None
    return {"fps": median("fps"), "camera_fps": median("camera_fps"), "dropped_percent": median("dropped_percent"),
            "latency_ms": median("latency_ms"), "inference_ms": median("inference_ms")}


def summarise(rows: list[dict]) -> dict:
    out: dict = {}
    for phase in ("static", "dynamic", "asl"):
        valid = [r for r in rows if r["phase"] == phase and r["performed_ok"] == "yes"]
        if not valid:
            continue
        count = Counter(r["outcome"] for r in valid)
        out[phase] = {"attempts_counted": len(valid), "correct": count["correct"], "wrong": count["wrong"],
                      "rejected": count["rejected"], "accuracy": round(count["correct"] / len(valid), 3),
                      "wrong_rate": round(count["wrong"] / len(valid), 3),
                      "excluded_bad_performance": sum(1 for r in rows if r["phase"] == phase and r["performed_ok"] != "yes")}
    return out


# ---------- talking to the backend ----------
def call(method: str, path: str) -> dict:
    request = urllib.request.Request(ORIGIN + "/api/v1" + path, method=method, headers={"Origin": ORIGIN})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read() or b"{}")


class Collector(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.events: list[dict] = []
        self.lock = threading.Lock()
        self.stopped = threading.Event()

    def run(self) -> None:
        from websockets.sync.client import connect
        with connect(ORIGIN.replace("http", "ws") + "/ws/events", additional_headers={"Origin": ORIGIN}) as socket:
            socket.recv_timeout = 1
            while not self.stopped.is_set():
                try:
                    event = json.loads(socket.recv(timeout=1))
                except TimeoutError:
                    continue
                event["t"] = time.perf_counter()
                with self.lock:
                    self.events.append(event)
                    del self.events[:-4000]

    def between(self, start: float, end: float, types: tuple[str, ...]) -> list[dict]:
        with self.lock:
            return [e for e in self.events if start <= e["t"] <= end and e["type"] in types]


def wait_for(predicate, seconds: float, what: str) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        if predicate():
            return
        time.sleep(0.5)
    raise SystemExit(f"Timed out waiting for {what}.")


def ask(prompt: str) -> str:
    return input(prompt).strip().lower()


def run_attempt(collector: Collector, phase: str, target: str, label: str, how: str, rep: int, reps: int) -> dict | None:
    print(f"\n--- {phase.upper()}  {label}  (try {rep}/{reps}) ---\n{how}")
    answer = ask("Press Enter when you are ready (s = skip this word, q = finish): ")
    if answer == "q":
        raise KeyboardInterrupt
    if answer == "s":
        return None
    for n in (3, 2, 1):
        print(f"  {n}...", end="", flush=True)
        time.sleep(1)
    print(" GO")
    start = time.perf_counter()
    time.sleep(WINDOW[phase])
    end = time.perf_counter()
    print("  stop, relax your hands.")
    types = {"static": ("recognition.prediction",), "dynamic": ("recognition.dynamic",), "asl": ("recognition.asl",)}[phase]
    judge = {"static": judge_static, "dynamic": judge_dynamic, "asl": judge_asl}[phase]
    result = judge(collector.between(start, end, types), target)
    metrics = window_metrics(collector.between(start, end, ("performance.metrics",)))
    ok = ask(f"  Backend said: {result['outcome']} (reported {result['reported']}, confidence {result['confidence']}). "
             "Did you perform it properly? [Enter = yes, n = no, I messed up]: ")
    return {"phase": phase, "target": target, "rep": rep, "performed_ok": "no" if ok == "n" else "yes", **result, **metrics}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--phase", choices=["static", "dynamic", "asl", "all"], default="all")
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--words", help="comma-separated subset of the ASL words or classes to test")
    args = parser.parse_args()
    try:
        call("GET", "/session")
    except OSError:
        raise SystemExit("The backend is not answering on port 8000. Start it first: .\\.venv\\Scripts\\python.exe backend/run.py")
    out = HERE / "results" / "live_test" / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True)
    collector = Collector()
    collector.start()
    rows: list[dict] = []
    started_session = False
    try:
        if call("GET", "/session").get("state") != "running":
            call("POST", "/session/start")
            started_session = True
        wait_for(lambda: call("GET", "/session").get("state") == "running", 120, "the camera session")
        print("Camera session running. Sit so your hand and (for ASL) face and shoulders are in view, with good light.")
        plans = {"static": STATIC, "dynamic": DYNAMIC, "asl": ASL}
        for phase in (["static", "dynamic", "asl"] if args.phase == "all" else [args.phase]):
            if phase == "asl":
                print("\nSwitching the ASL context on (the first start can take a few minutes; the hand detector pauses)...")
                call("POST", "/asl/activate")
                wait_for(lambda: call("GET", "/asl/status")["runtime"]["state"] in ("ready", "error"), 900, "the ASL worker")
                if call("GET", "/asl/status")["runtime"]["state"] == "error":
                    print("ASL did not start:", call("GET", "/asl/status")["runtime"]["error"])
                    continue
            for target, spec in plans[phase].items():
                if args.words and target not in args.words.split(","):
                    continue
                label, how = spec[0], spec[1]
                if phase == "asl":
                    letter, slug = spec[2]
                    how += f"\n  Reference: {LIFEPRINT.format(letter, slug)}"
                for rep in range(1, args.reps + 1):
                    row = run_attempt(collector, phase, target, label, how, rep, args.reps)
                    if row is None:
                        break
                    rows.append(row)
            if phase == "asl":
                call("POST", "/asl/deactivate")
    except KeyboardInterrupt:
        print("\nFinishing early.")
    finally:
        collector.stopped.set()
        try:
            call("POST", "/asl/deactivate")
            if started_session:
                call("POST", "/session/stop")
        except OSError:
            pass
        if rows:
            with open(out / "attempts.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}))
                writer.writeheader()
                writer.writerows(rows)
            summary = summarise(rows)
            (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            lines = ["# Guided live test", ""] + [f"- **{p}**: {s['correct']}/{s['attempts_counted']} correct, {s['wrong']} wrong, "
                     f"{s['rejected']} rejected ({s['excluded_bad_performance']} excluded: you said you performed badly)" for p, s in summary.items()]
            (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
            print("\n" + "\n".join(lines) + f"\n\nSaved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
