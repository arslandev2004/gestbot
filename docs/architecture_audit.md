# Final architecture audit (Task 08, 2026-12-18)

Source of truth: the repository as inspected on this date. **Status words** are used strictly:

| Status | Meaning |
|---|---|
| **Integrated** | Part of the running application path (backend + frontend) and covered by application tests. |
| **Isolated** | Written and unit-tested, but nothing in the application calls it. |
| **Pending** | Not written, or written but with no data/model to run. |
| **Running** | A batch job that is executing now (DHG extraction). |

No component below was exercised with a real webcam in this audit. No sandbox worker was started (the DHG extraction is running).

## 1. Pipeline diagram

```mermaid
flowchart LR
  CAM[Webcam<br/>FrameGrabber thread<br/>INTEGRATED] --> MP[MediaPipe HandLandmarker<br/>sandboxed worker, VIDEO mode<br/>INTEGRATED]
  MP --> LF[Landmark features<br/>63 normalised + 33 geometry = 96<br/>INTEGRATED]
  LF --> E8[E8 static classifier<br/>Random Forest, threshold 0.80<br/>INTEGRATED]
  MP -. hands + capture time .-> MOV[Movement detection<br/>wrist speed, 4 states<br/>ISOLATED]
  MOV --> ROU[Recognition router<br/>STOP first, static/dynamic<br/>ISOLATED]
  E8 -. static results .-> ROU
  ROU -. moving hand .-> SEQ[Sequence buffer<br/>dyn-v1 32 x 104<br/>ISOLATED]
  SEQ --> DYN[Dynamic classifier<br/>interface + UnavailableClassifier<br/>ISOLATED; no model: PENDING]
  E8 ==> CE[Command engine<br/>CommandService<br/>INTEGRATED]
  ROU -. masked static results .-> CE
  DYN -. accepted + mapped .-> AD[Dynamic command adapter<br/>PENDING, not written]
  AD -.-> ROB
  CE ==> ROB[Virtual robot<br/>RobotStateService + web simulator<br/>INTEGRATED]
  DIAG[Runtime diagnostics<br/>independent monitor<br/>ISOLATED] -. observes only .- CAM
  DIAG -. observes only .- ROB
```

Solid/thick arrows exist in the running application today. **Dotted arrows do not exist in code**: they are the proposed integration (see [integration_readiness.md](integration_readiness.md)). The only live path is:

`Webcam -> MediaPipe -> landmark features -> E8 -> command engine -> virtual robot`

ASCII form of the same picture:

```
 LIVE TODAY
 webcam -> grabber -> MediaPipe (sandbox) -> features(96) -> E8 -> CommandService -> RobotStateService -> UI
                                                                   (stop instant)      (refuses all but stop when stopped)

 WRITTEN, NOT CONNECTED                                   DATA JOB RUNNING
 MovementDetector -> RecognitionRouter -> SequenceBuffer   DHG videos -> MediaPipe -> dyn-v1 features
        -> DynamicClassifier (Unavailable)                 (scripts/extract_dynamic.py, ~880 of 1,701 videos)
 Diagnostics (monitor, nobody feeds it)
```

## 2. Component register

| # | Component | Files | Status | Evidence |
|---|---|---|---|---|
| 1 | Webcam capture | `src/gesturecontrol/vision/camera.py`, `backend/app/services/camera_session.py` (`FrameGrabber`, line 48) | Integrated | grabber keeps the newest frame as `(number, frame, perf_counter)`; skipped frames are gaps in `number` |
| 2 | MediaPipe landmarks | `vision/hand_landmarker.py`, `vision/isolation.py`, `isolated_worker.py`, `isolated_client.py`, `configs/hand_landmarker.json` | Integrated | model `hand_landmarker.task` float16, 2 hands, CPU, thresholds 0.5; runs in a network-blocked sandbox; VIDEO mode live, IMAGE mode for the static dataset |
| 3 | Landmark features | `features/normalization.py` (`wrist-palm-v1`), `features/geometry_features.py` (`geom-v1`), `models/experiments.py` | Integrated | E8 input fingerprint `9043d3b02c2acffc` in `configs/live_recognition.json` |
| 4 | Static recognition (E8) | `models/recognizer.py`, `backend/app/adapters/recognizer_adapter.py`, `configs/live_recognition.json` | Integrated | model SHA-256 checked at load; threshold 0.80 |
| 5 | Other static models | `models/random_forest.py`, `mlp.py`, `svm_knn.py` | Isolated (experiments) | MLP, SVM and KNN compared offline; only E8 is deployed |
| 6 | Command engine | `backend/app/services/command_service.py`, `core/behaviour.py`, `configs/gesture_commands.json` | Integrated | unchanged in Tasks 04 to 08 |
| 7 | Virtual robot | `backend/app/services/robot_state_service.py`, `schemas/robot.py`, `frontend/src/components/robot/`, `features/robot/` | Integrated | refuses every command except stop while stopped or disconnected |
| 8 | Backend API and events | `backend/app/main.py`, `api/routes/*`, `api/websocket/*`, `schemas/events.py` | Integrated | events: `recognition.prediction`, `robot.state`, `robot.command`, `performance.metrics`, `system.status`, `model.status`, `application.error` |
| 9 | Frontend | `frontend/src/` (studio, robot, lab, performance, guide, settings, overview) | Integrated | typecheck, lint and 58 unit tests pass |
| 10 | Testing lab | `backend/app/services/lab_service.py`, `lab_metrics.py`, `frontend/src/features/lab/` | Integrated | guided and dataset tests for the static model |
| 11 | DHG dynamic extraction | `scripts/extract_dynamic.py`, `src/gesturecontrol/dynamic/*` | **Running** | ledger `data/processed/dynamic/all/videos.csv`, 878 rows at the time of writing (of 1,701 videos); not touched by this audit |
| 12 | Dynamic features (dyn-v1) | `dynamic/features.py` | Isolated | 32 steps x 104 features |
| 13 | Movement detector | `movement/detector.py`, `signals.py`, `pipeline.py`, `configs/movement.json` | Isolated | thresholds untuned; full-dataset analysis not run |
| 14 | Sequence buffer | `realtime/sequence.py` | Isolated | live features equal the offline dyn-v1 features (tested) |
| 15 | Recognition router | `realtime/router.py`, `configs/realtime_dynamic.json` | Isolated | pure logic, no backend import (tested) |
| 16 | Dynamic classifier interface | `realtime/dynamic_classifier.py`, `configs/dynamic_commands.json` | Isolated | `UnavailableClassifier` is the only implementation; mapping is empty |
| 17 | **Dynamic classifier (model)** | none | **Pending** | blocked on extraction, dataset freeze and Task 05 thresholds |
| 18 | **Dynamic command adapter** | none | **Pending** | by instruction not written; needs approval (`realtime_architecture.md` section 6) |
| 19 | Runtime diagnostics | `diagnostics/monitor.py` | Isolated | thread-safe, standard library only; nobody calls it |
| 20 | Existing metrics | `camera_session._publish_metrics`, `utils/fps.py`, `frontend/src/features/studio/Live.tsx` | Integrated | fps, inference/processing/latency medians, frames processed and skipped, one-second window |

## 3. Observations from the audit

1. **The dynamic stack is a complete, tested design with no data path in either direction.** Nothing feeds it (no hook in `camera_session.py`) and nothing consumes its output (no adapter, no model). Claiming dynamic recognition as operational would be false.
2. **Static and dynamic share one source of truth for features.** `dynamic/features.py` calls the same `normalization` and `geometry_features` modules as E8, so the dynamic input cannot silently drift from the static one.
3. **`diagnostics` overlaps the existing METRICS event.** The existing one gives medians over a one-second window; the new one adds mean, P95, max, drop percentage, hand-detection percentage, mode and robot state over a session. They can be cross-checked: the existing `frames_skipped` equals `frames_dropped`.
4. **E8 depends on predicted handedness**, so MediaPipe must receive the unflipped frame (`docs/model.md`). The router design keeps this: it only reads E8 results.
5. **Frame times are irregular live** (newest-frame policy, VIDEO-mode timestamps taken after pickup). The sequence buffer uses given times, so the integration must pass `captured`, not the processing time.
6. **Two coupling hazards must be respected during integration:**
   - `isolation.launch()` calls `provision()`, which re-copies `src/gesturecontrol`, `configs` and `assets/mediapipe` into the sandbox folder. Any new module under `src/gesturecontrol` is copied too, so it must import without the backend or web libraries (this is why `realtime` and `diagnostics` import nothing from `app`).
   - The server package `app` lives in `backend/` on purpose, outside what the sandbox copies.
7. **Documentation debt:** the `README.md` still says "It recognises 18 gestures plus no gesture" and describes only the static path; it does not mention the dynamic work. Not changed in this task.

## 4. Test status (as reported, 2026-12-18)

| Suite | Result |
|---|---|
| `pytest backend/tests tests` | 644 passed, 4 skipped (the 4 need the sandbox: `scripts/run_tests_isolated.py`) |
| `npm test` (vitest) | 58 passed |
| `npm run typecheck`, `npm run lint` | passed |

Not covered by any test: the integrated behaviour of router + E8 + engine with a webcam, because the router is not connected.
