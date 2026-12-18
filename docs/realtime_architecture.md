# Real-time static and dynamic recognition: architecture (Task 06 preparation)

**State (2026-12-18):** the sequence buffer, the router and the classifier interface are written and tested. **Nothing is connected** to the camera session, E8 or the command engine, no dynamic classifier exists, and no model was trained. Every timing below is a **provisional starting value** or a synthetic-test measurement, not a validated result. The robot is the 2-D virtual robot of the web app; there is no VR component.

## 1. What exists today (inspected, unchanged)

| Part | Where | Fact that matters |
|---|---|---|
| Capture and detection | `backend/app/services/camera_session.py`, `src/gesturecontrol/vision/hand_landmarker.py` | A grabber thread keeps only the newest frame (older frames are skipped). The sandboxed landmarker runs in **VIDEO mode** with timestamps from `perf_counter` taken **after** the frame is picked up, not at capture. Each frame yields `list[DetectedHand]` (`[]` no hand, `None` detector failed). |
| Static recognition | `RecognitionService.process_hands` -> `ModelService.adapter().recognize` | E8 per frame and per hand; status recognized / uncertain (below 0.80) / no_gesture / error. A failure stops an engaged robot. |
| Command engine | `backend/app/services/command_service.py` | Stop on one accepted frame; other commands need 3 frames and 350 ms, run once, wait for a release (5 frames, 500 ms of no hand or no command gesture; **uncertain never releases**), 1,200 ms cooldown; after Resume a release is needed first. |
| Robot | `backend/app/services/robot_state_service.py` | `perform(command, source, gesture)`. When stopped or disconnected **every command except stop is refused**; only the Resume button releases. 18 commands plus stop. |
| Dynamic data | `src/gesturecontrol/dynamic/` (Task 04) | dyn-v1: 32 steps x 104 features from a segment, hand followed by size then nearest wrist. |
| Movement | `src/gesturecontrol/movement/` (Task 05) | still / moving / candidate states from wrist speed in palm sizes per second. |

The live loop therefore gives irregular frame times. The buffer uses the times it is given and never assumes a frame rate; the integration should pass the **capture** time (`captured`, already available in `process_hands`) and not the processing time.

## 2. New components (`src/gesturecontrol/realtime/`)

| File | Role |
|---|---|
| `sequence.py` | `SequenceBuffer`: rolling buffer of the followed hand; `Sequence` snapshots that convert to the arrays `dynamic.features.segment_features` already reads, so live features **are** dyn-v1 (tested for exact equality). |
| `dynamic_classifier.py` | `DynamicInput`, `DynamicPrediction`, `DynamicStatus`, the `DynamicClassifier` protocol, `UnavailableClassifier` (the placeholder), `decide()` (the single confidence rule), `ScoringClassifier` (wraps any future probability model), `load_mapping`. |
| `router.py` | `RecognitionRouter`, `Routing`, `mask_static`. Pure logic: no camera, no E8, no robot, no backend import (a test checks the imports). |
| `configs/realtime_dynamic.json`, `configs/dynamic_commands.json` | provisional limits; the class-to-command mapping, **empty** on purpose. |
| `tests/test_realtime_sequence.py`, `tests/test_realtime_router.py` | 52 tests. |

## 3. Integration diagram

```
 webcam --> grabber (newest frame) --> sandboxed MediaPipe (VIDEO mode)
                                              | hands: list | [] | None, capture time
                                              v
   +------------------ RecognitionService (existing) -----------------+
   |  E8 per hand -> Prediction (recognized / uncertain / ...)         |
   +-------------------------------+-----------------------------------+
                                   | hands + E8 results            (NEW, proposed hook)
                                   v
        +------------------ RecognitionRouter (new) -------------------+
        |  1. STOP? (recognized label in instant_stop) ------------> route STOP
        |  2. SequenceBuffer.push  (order, gaps, jumps, size)           |
        |  3. MovementDetector.update (wrist speed in palm sizes/s)     |
        |     stationary --------------------------------> route STATIC |
        |     moving / candidate -> collect, mask static -> route DYNAMIC (collecting)
        |     movement ends or hand leaves -> classify ONCE, reset buffer
        |         DynamicClassifier.predict(dyn-v1 sequence)            |
        |         accepted + mapped -> command ; otherwise no command   |
        |     no hand / bad timestamp / too long -> route NONE + reason |
        +--------+--------------------------------+---------+----------+
                 | mask_static(...)               | command | STOP
                 v                                v         v
   CommandService.process (existing,       dynamic command adapter     CommandService.handle
   unchanged): sees E8 results,            (new, later): cooldown,     (existing instant stop)
   moving hand = "uncertain" so it         then robot.perform(...)
   can neither start nor release                     |
                 +---------------------------------> RobotStateService (existing, unchanged)
                                                      refuses everything except stop while stopped
```

## 4. Routing rules (implemented, tests in `test_realtime_router.py`)

| Situation | Route | Static results go to the engine | Command |
|---|---|---|---|
| Recognised label in `instant_stop` (read from `configs/gesture_commands.json`; `stop` must be there) | `stop` | yes, unchanged | the existing instant stop. Wins over everything, also with a bad timestamp or no hand in the frame; cancels a dynamic segment in progress |
| Hand still, a recognised or no-gesture E8 result | `static` | yes, unchanged | the engine decides, as today |
| Hand still, only uncertain or no E8 result | `none` (`low_confidence`) | yes | none |
| Hand moving | `dynamic` (`collecting`) | masked (below) | none yet |
| Movement ended, or the hand stayed away longer than `max_gap_ms` | `dynamic` once, with the prediction | masked this frame | only if the prediction is **accepted and mapped** |
| Candidate never reached, or under `min_gesture_ms` | `none` (`movement_too_brief` / `_short`) | masked this frame | none |
| Movement longer than `max_gesture_ms` | `none` (`movement_too_long`), then `waiting_for_stillness` | masked | none |
| Timestamp not rising | `none` (`out_of_order`), frame ignored | masked | none |
| No hand | `none` (`no_hand`) | yes (the engine counts these as release) | none |

* **Masking** (`mask_static`): while the hand moves, recognised and no-gesture results become `uncertain`. By the engine's own rule that neither starts a command nor counts as a release, so the engine needs **no change**. `stop` and empty frames pass unchanged. This answers the Task 05 review point about not hiding release signals.
* **Confidence**: a dynamic prediction below the classifier's threshold carries no label and no command (`decide`). A failing or invalid classifier gives `error`, never a command.
* **Missing hands**: gaps up to `max_gap_ms` (150 ms, provisional) stay in the sequence as missing frames (zeros, `detected` = 0 in dyn-v1); a longer gap closes it. A segment with less than `min_detected_share` (0.6) of its steps seen is `insufficient_data` and is not classified.
* **No mixing**: a sequence is also closed on a wrist jump over `max_jump_palms` (another hand), a frame-size change, a stop and every `reset()`. After a verdict the buffer is cleared and the next movement is a new sequence with a new id.
* **Measured on a synthetic 30 fps scene (not a real latency):** the verdict comes about 11 frames (363 ms) after the hand stops, because of the 100 ms speed average and the 200 ms settle time. Classifier time and real-camera behaviour are **unmeasured**.

## 5. Classifier interface

Input `DynamicInput`: `sequence` (32, 104) float32, `schema` = `dyn-v1`, `detected_share`, `duration_s`, `start_ms`, `end_ms`, `frame_timestamps_ms` (rising), `hand_found` per frame, `sequence_id`; `validate()` rejects anything else. Output `DynamicPrediction`: `status` (accepted, no_gesture, low_confidence, insufficient_data, unavailable, error), `label` (dataset class 1 to 27, 0 for no gesture, **None when rejected**), `confidence`, `reason`. Classes are the dataset's numbers; **no gesture names are invented**. `UnavailableClassifier` is installed by default and answers `unavailable` with no label and no confidence. A trained model plugs in by returning class probabilities to `ScoringClassifier(scorer, classes, threshold, name)`; the threshold is mandatory and must be chosen on validation data.

## 6. Virtual robot: mapping commands to actions (design)

* The static mapping in `configs/gesture_commands.json` already uses 18 of the robot's commands. The only robot command with **no static gesture** is `start`; every other command is reachable by an E8 gesture. Whether a dynamic gesture should duplicate one of them or add a new robot action is a product decision, not a technical one.
* Dynamic mapping lives in `configs/dynamic_commands.json` (class number -> command), **empty now** because the classes are unnamed and no classifier exists. `load_mapping` refuses unknown classes, unknown commands and `stop`: a stop must come only from the static Stop gesture, so a misclassified movement can never stop or release anything.
* A dynamic command should reach the robot through `RobotStateService.perform(command, "gesture", f"dynamic_{label:02d}")`. The robot already refuses it while stopped or disconnected and while paused (except continue), so the stop latch cannot be bypassed.
* The existing `CommandService` works per frame (hold 3 frames and 350 ms, latch, release). A dynamic verdict is **one event**, so feeding it through the engine would need an engine change. Proposed instead: a small adapter that applies the same cooldown (`cooldown_ms`) and refuses while a release after Resume is pending, then calls `perform`. This needs approval because it touches the command layer's boundary; nothing of it exists yet.
* The front end shows the last action and events from the existing `robot_command` event with `gesture` as a string, so a dynamic label such as `dynamic_07` would display; a proper "dynamic gesture" panel is later work.

## 7. Integration risks (carried from the Task 05 review)

1. **A false stop is still instant** while the hand moves (Task 04: 4 of 54 pilot videos). **Decided: STOP stays instant** (see [stop_safety_policy.md](stop_safety_policy.md)); the false halts are accepted.
2. **Fail-open on stalls:** a hand missing longer than 150 ms ends the movement and static results flow again. A camera stall mid-gesture could let a false static command through; consider holding masking for a short time after a lost hand.
3. **Repositioning:** a user moving a hand into a static pose at 1 palm size per second or faster has the static command masked until the settle time ends. Thresholds must be re-checked live.
4. **Thresholds come from 30 fps, 640x360 video**; live frames are irregular and may be skipped.
5. **Offline hand choice differs slightly:** the live buffer stores only the followed hand, the offline extraction stores both and recomputes the choice. Verify on recorded live sequences.
6. **Task 05 review items are fixed** (see [movement_detection.md](movement_detection.md)), but wrist movement is a gate, not gesture evidence: gestures with a still wrist are not gated, and the live thresholds are untested.

## 8. Remaining work after the DHG extraction

1. Finish extraction, run `analyze_dynamic.py verify`, fix the Task 05 review items, run build and thresholds (see [task05_commands.md](task05_commands.md)).
2. Task 06: train the dynamic classifier on train participants, choose its confidence threshold on validation, open the sealed test once. Name the 27 classes from the authors' paper.
3. Re-tune the movement and router limits on validation data; measure the real pipeline latency and the false-trigger rate with a webcam.
4. Approve and write the backend hook, the dynamic command adapter, the event schema and the front-end display.
5. Update the report: the architecture figure above, with measured numbers only.

## 9. Commands

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m pytest tests\test_realtime_sequence.py tests\test_realtime_router.py -q
.venv\Scripts\python.exe -m pytest tests\test_movement.py tests\test_dynamic.py -q          # the earlier dynamic work
.venv\Scripts\python.exe -m pytest backend\tests tests -q                                   # everything (about 2 minutes)
```
