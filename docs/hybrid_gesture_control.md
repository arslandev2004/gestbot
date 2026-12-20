# Hybrid gesture control of the delivery mission (Task 19.3)

Nothing was retrained. The frozen dataset, E8, dyn-v1, the command engine's rules and the sealed test are untouched.
Everything below is **off by default** (Live Studio → Gesture control).

## Final mapping

| Command | Static gesture (E8) | Dynamic gesture (dyn-v1, EXPERIMENTAL) | Evidence | Default |
|---|---|---|---|---|
| Stop | Open flat hand (`stop`) | never | static F1 0.950 (baseline_v1 validation) | **on, always instant** |
| Start | none (the robot accepts commands from idle; Start button) | none | | button only |
| Forward | `one` (index up) | class_03 palm lift | static F1 0.943; dyn CV recall 1.00, accepted 72 %, accepted-wrong 0 | static on; dynamic opt-in |
| Backward | `peace_inverted` | class_04 palm fold down | static F1 0.949; dyn recall 0.97, accepted 77 %, wrong 0 | static on; dynamic opt-in |
| Rotate right (the robot's "right") | `two_up` | class_02 sweep to the user's right | static F1 0.927; dyn recall 0.80, accepted 56 %, **3 wrong** | static on; dynamic opt-in |
| Rotate left | `two_up_inverted` | class_01 sweep to the user's left | static F1 0.937; dyn recall 0.97, accepted 49 %, wrong 0 | static on; dynamic opt-in |
| Pick up | `fist` (mission profile) | none | F1 0.983 (precision 0.970, recall 0.996) | opt-in profile |
| Deliver | `ok` (mission profile) | none | F1 0.979 (precision 0.987, recall 0.971) | opt-in profile |

* The robot cannot slide sideways, so "left/right movement" is turning (as everywhere else).
* Mission profile = a **mapping overlay** (`configs/mission_gestures.json`); model labels are unchanged. It displaces Fist = pause and OK = continue (the Pause and Continue buttons still work). Standard profile: unchanged.
* Only 4 of 27 dynamic classes are mapped; the other 23 keep no command. Dynamic mappings need *both* the mission profile and the "Dynamic commands" box, and switch off when the camera stops.
* Direction space: dyn-v1 features are **not mirrored** and use the raw camera image, as the dataset does. A sweep to the user's right appears as image-left (class_02). Only the preview is mirrored. If a real test shows reversed turns, tick "Swap directions" (flips right/left and forward/backward) - not yet verified with a webcam.
* Static evidence is the baseline_v1 validation report (the file on disk); E8 is the live model and has not been worse overall (accuracy 0.9747), but no per-class E8 table was used here.

## Routing (backend)
Static: `CommandService` (stable 3 frames / 350 ms, release required, 1.2 s cooldown) → `RobotStateService.perform`.
Dynamic: live listener (2 confirmations, SVM threshold 0.6477, 2 s lockout) → `HybridController.on_dynamic_result` → the same `perform`.
Rules in `app/services/hybrid_control.py`:
1. STOP: handled before anything else; never blocked by mode, motion hold or source selection; a dynamic class can never stop.
2. While the movement detector says the hand is moving (static masked), static non-stop commands wait ("held"); for 1.5 s after a static command acted, dynamic commands are rejected.
3. Dynamic result: needs opt-in, accepted ≥ threshold, mapped class, a robot that is not stopped and not busy (a gesture is dropped, never queued), a new result sequence number (no duplicates), and an evaluation that began after the last STOP / reset / disconnect (`epoch`; stale results are discarded).
4. Collisions, edges, mission rules (pickup zone, delivery cell, no double pickup) are enforced by the robot service, so every source gets the same answer.
5. Explicit "Gestures used": static+dynamic (arbitrated), static only, dynamic only.
Stop / reset / disconnect: `epoch` bump, command engine reset, movement in progress cancelled and the robot put back (Task 19.2), nothing replays on Resume.

## Limits (honest)
* Automatic static/dynamic arbitration is rule based. It is **not proven on live data**; the wrist-movement gate alone cannot see finger gestures, so it is combined with the other rules, and the explicit source switch is the fallback.
* Dynamic commands are experimental: 49-77 % acceptance in cross-validation means many real attempts will be "not recognised". Class_02 had 3 wrongly accepted samples.
* Dynamic gestures need an observation window (about 1-2 s) plus 2 confirmations, so there is inherent delay; nothing here is zero latency.
* Left/right wording of classes 01/02 comes from the descriptive catalogue, not human-verified names.
* Not measured (no webcam in this session): camera FPS, hand-detection time, live recognition latency, live dynamic latency, live accuracy. The existing Live Studio panel shows these when a camera runs.
* Automated tests replay labelled predictions; they prove routing, not recognition accuracy. No approved development video replay was run.

## Measured here
* Static routing of one frame (steady state): median 0.006 ms; dynamic result → `perform`: median 0.07 ms, p95 0.12 ms (single machine, no camera).
* Accepted command → first animated frame in the browser (headless Edge, real backend, HTTP): 63-68 ms (6 runs).
* Stage rendering: rAF median 16.6 ms, p95 18.2 ms during a move and turn (Task 19.2).

## Launch
```
.\.venv\Scripts\python.exe backend\run.py        # then open http://127.0.0.1:8000/studio (not localhost, not :5173)
cd frontend; npm.cmd run build                   # only after frontend changes
```

## Manual webcam test (about 10 minutes)
1. Open Live Studio → **Connect** → **Start camera**; wait for "Listening".
2. Tick **Delivery mission gestures**. Leave Dynamic commands off. Gestures used: Static + dynamic.
3. Reset mission. Show **Two fingers up** (hold ~0.5 s): robot turns right; lower your hand; **Index up**: forward. Watch "Command accepted: …" and the guide.
4. Drive to the teal zone (guide switches to "Ready to collect"); show a **Fist**: package goes on the tray. Showing a Fist elsewhere must say "Command rejected: Too far…".
5. Drive round the crates (a blocked move says "obstacle"); at the orange cell show **OK**: delivery summary appears.
6. Show the **open flat hand (Stop)** mid-move: the robot returns to where the move started, stays stopped; **Resume robot**: nothing replays.
7. Optional: tick **Dynamic commands (experimental)**; perform a palm lift (class 03 = forward). Try sweeps; if left/right are reversed tick **Swap directions**. Note successes and failures; do not treat them as verification.
8. Untick everything / **Back to standard gestures** when done.
