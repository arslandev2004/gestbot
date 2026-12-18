# Integration readiness (Task 08, 2026-12-18)

Scope: exact places where the isolated components would connect. **Nothing here is implemented**; the dynamic command adapter is explicitly not written. Line numbers are from `backend/app/services/camera_session.py` and `recognition_service.py` as inspected and will drift.

## 1. Where the pieces join

| Component to connect | Hook (exact place) | What it receives | What it must not do |
|---|---|---|---|
| **Runtime diagnostics** | `camera_session._process`: after `done = time.perf_counter()` (about line 276, next to `window["latency"].append(...)`) | `number`, `captured` (both already local variables), `done`, `len(hands)` or `hands is None`, and `failed` | Run on the capture thread; the call is a lock plus a few list operations. It must never raise into `_process` (wrap the call). |
| Diagnostics, recognition fields | `RecognitionService.process_hands` after `self.decision = ...` (line 65/67), or in `_process` after line 261 | last recognised label and score from `predictions` | Read E8 internals. |
| Diagnostics, robot | `build_services` (`dependencies.py` line 35): `robot.subscribe(...)` already exists for events; a second listener can call `set_robot(connected, state)` | `RobotStatus.state` and `state != "disconnected"` | Change robot behaviour. |
| Diagnostics, publishing | `_publish_metrics` (line 285) or a new `EventType` in `schemas/events.py`; add to `LATEST_ONLY` | `snapshot().as_dict()` | Break the existing `Metrics` contract in `frontend/src/types/api.ts` (add a new event or optional fields). |
| **Sequence buffer + movement + router** | `_process`, between `detect_for_video` (line 250) and `process_hands` (line 261): build `Frame(t_ms=captured*1000, hands, width, height, static=...)` | the same `hands` object, `captured` | Use `time.perf_counter()` after processing as the frame time. |
| Router static input | needs E8 results *before* the command engine acts. Today `process_hands` classifies and acts in one call. A split is needed: `_classify` -> router -> `mask_static` -> `commands.process` | `Prediction` mapped to `StaticObservation` | Reorder STOP: `commands.handle` for `instant_stop` labels must still run on the unmasked results (`mask_static` already leaves `stop` alone). |
| **Dynamic classifier** | `realtime.router.RecognitionRouter(classifier=...)` constructor; created in `build_services` | a `DynamicClassifier` (protocol in `realtime/dynamic_classifier.py`) | Be set to anything but `UnavailableClassifier` until a model exists with a validation-chosen threshold. |
| **Robot command adapter** (not written) | after the router returns an accepted, mapped dynamic verdict | one event: class number -> command through `load_mapping` | Call `perform("stop")`; touch `CommandService` internals; bypass `RobotStateService.perform`. |
| Frontend | new event type in `frontend/src/lib/realtime/applyEvent.ts` and a store in `lib/stores/stores.ts`; display in `features/studio/Live.tsx` / `features/performance/PerformancePage.tsx` | typed payload added to `types/api.ts` | Show `dynamic` as available while the classifier is unavailable; show unmeasured values as 0 (`Live.tsx` already prints "Not measured"). |

## 2. Required change that is not additive

`CommandService` is per-frame and latching; a dynamic verdict is a single event. Feeding it through the engine would change the engine (forbidden). The proposal in `docs/realtime_architecture.md` section 6 is a small adapter with the same `cooldown_ms` that refuses while a release after Resume is pending, then calls `RobotStateService.perform(command, "gesture", f"dynamic_{label:02d}")`. This needs approval first.

## 3. Blockers

| # | Blocker | Needed to clear it |
|---|---|---|
| B1 | No dynamic classifier model | Finish DHG extraction, `analyze_dynamic.py verify --deep`, freeze the temporal dataset, then Task 06 per `docs/task06_checklist.md` |
| B2 | Movement thresholds unvalidated | Run `analyze_dynamic.py build` and `thresholds` on the full dataset (train participants only) |
| B3 | Class names unknown | The 27 classes are `class_01`..`class_27`; names must come from the dataset authors' article (S1389128622000172, unread) |
| B4 | Empty `configs/dynamic_commands.json` | Product decision on which robot action each dynamic class triggers; `stop` is refused by `load_mapping` |
| B5 | `process_hands` classifies and acts in one call | Split into classify / route / act, without changing the command engine's own logic |
| B6 | Cannot test live while extraction runs | Any webcam session starts a sandbox worker; `isolation.launch()` re-provisions the folder the extraction worker uses. Wait for `run.json` |
| B7 | Live thresholds and false-trigger rate unmeasured | Webcam session after B6 |
| B8 | Approval needed for the adapter | The user's decision; STOP policy already fixed (`docs/stop_safety_policy.md`) |

## 4. Integration order (recommended, after B1 to B3)

1. Diagnostics hook (lowest risk; observation only). Verify with the existing backend tests plus a test that the call never raises.
2. Router in **shadow mode**: runs and logs its routing but its mask is not applied to the command engine. Compare with live behaviour.
3. Apply the static mask (`mask_static`) once shadow results are reviewed.
4. Dynamic classifier plus adapter, only with a trained and validated model.
5. Frontend display.

Each step needs a webcam run with the STOP check from `docs/stop_safety_policy.md` ("Not covered").
