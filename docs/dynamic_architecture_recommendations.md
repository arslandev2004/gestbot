# Dynamic recognition architecture: review and recommendations (Task 10)

**Status:** a review and a proposal. **Nothing was integrated or modified**: the application, E8, the command engine, the movement detector and the router are unchanged. Evidence is from training participants, classes 1–17, 663 finished videos, extraction incomplete (see `dynamic_feature_quality_review.md`). Labels: **[Measured]**, **[Hypothesis]**, **[Proposal]**.

## 1. What exists

| Part | Behaviour (code) |
|---|---|
| Movement detector (`movement/detector.py`) | Wrist speed in palm sizes/s (100 ms mean), hysteresis (`speed_on` 1.0, `speed_off` 0.5 in the default configuration), a `candidate` after 250 ms of movement, `settle_ms` 200. Uses the wrist and palm size only. |
| Router (`realtime/router.py`) | STOP first. Hand still, so static (E8 results go to the command engine unchanged). Hand `moving` or `candidate`, so dynamic: collect frames, **mask static results** (`mask_static`: recognised and no-gesture become uncertain, stop passes), classify once when the movement ends. |
| Sequence buffer (`realtime/sequence.py`) | Collects the followed hand during movement, builds dyn-v1 (32 × 104) over the time the movement lasted. |
| Classifier interface | `UnavailableClassifier` only; nothing trained. |

So **the router's decision "is this dynamic?" is entirely the wrist-speed state.** A gesture the wrist does not drive is never collected, and its static results are not masked.

## 2. Could wrist-speed gating mishandle finger-dominated gestures? Yes. [Measured]

Using the existing detector, default configuration, run unchanged on the annotated segments (no threshold was tuned):

| Class group (types from `class_typology.csv`) | Share of annotated hand frames the detector calls moving |
|---|---|
| Wrist: 01, 02, 03, 10, 12, 16, 17 | 0.90–0.99 |
| Mixed and finger: 05, 06, 07, 11 | 0.89–0.93 |
| Finger with smaller wrist motion: 08, 09 | 0.76, 0.72 |
| Wrist (boundary): 04 | 0.79 |
| **Slow, 3 s, low wrist speed: 13, 14, 15** | **0.22, 0.20, 0.19** |

Two failure modes follow, and they differ from "suppression":

1. **The dynamic path sees only a fragment.** For classes 13–15 about 80% of the gesture frames count as stationary. The router would collect only the moving part (a fraction of a 3 s gesture), or only the hand's entry, and classify that. The classifier would be asked about a sequence unlike the one it was trained on (the full annotated gesture). [Measured coverage; consequence is a Hypothesis]
2. **E8 stays active during the gesture.** While the hand is "stationary", static results are not masked, so E8 can read a momentary pose of the dynamic gesture as a static command. That is the opposite of suppression and is a safety-relevant false-activation risk. [Hypothesis; Task 04 measured 16 of 54 pilot videos with a command during the gesture]
3. Where the wrist does move (classes 1–12, 16, 17) the mask also covers all other static commands during the movement. That is intended.

[Measured] "Does speed separate gesture frames from other frames?" (AUC of inside against outside the annotation, 0.5 = chance, per-video median in brackets):

| Signal | All classes pooled | Notes |
|---|---|---|
| Wrist speed | 0.51 (0.59) | the current signal |
| Finger-articulation speed (wrist-relative landmark change) | 0.50 (0.55) | not better pooled; better for classes 07 and 09, worse for 16 and 17 |
| Total landmark speed | 0.51 (0.58) | no gain |

No simple speed separates the annotated gesture from the rest on this dataset. Caveats: the "outside" frames are not rest frames (they contain the hand entering and leaving); classes 12–15 have almost no outside frames (9–77 steps) and cannot be assessed; class and participant effects are large (per-class AUC 0.45–0.76 for wrist speed, classes 12–15 excluded). So the failure is not only the wrist-only signal: **what is missing is a definition of "gesture happening" that does not depend on one speed.**

## 3. Findings that shape the design

1. [Measured] Classes differ in kind: translation (01–03, 16, 17), repetition (10, 12), articulation (07–09, 11), slow (13–15). One speed threshold cannot suit all.
2. [Measured] Gesture **duration** explains 89% of between-class variance (eta squared) and the shortest classes last about 0.5 s while 13–15 last 3 s. Segmentation drives the input: the sequence the live buffer cuts will differ from the annotation, and dyn-v1 stores duration separately. [Measured]; the mismatch effect is a [Hypothesis].
3. [Measured] There is **no rest, idle or entering/leaving label** in DHG. A live system needs a "not a gesture" outcome, yet 54% of the frames outside the annotations contain a hand in motion or at rest and 46% contain no hand.
4. [Measured] Rotation and orientation change shape coordinates (classes 04, 10, 17); finger articulation proper is visible in the rotation-invariant angles.

## 4. Proposal: activity-based wake-up with a windowed classifier and a background class

Not implemented. Keep the two-path idea but change what decides it.

### 4.1 Signals (per frame, all from the landmarks the pipeline already has)

| Signal | Definition | Purpose |
|---|---|---|
| Wrist/palm motion | wrist speed and palm-size change (already exists) | translation, approach and retreat |
| Finger-joint displacement | mean change of the 20 wrist-relative landmarks per second | finger motion, includes some rotation |
| Landmark-geometry change | rate of change of the rotation-invariant geometry vector (the 33 geom-v1 values, angles and straightness above all) | articulation without translation or rotation |
| Hand orientation change | rate of change of the wrist-to-middle-knuckle direction | rotation, to separate it from articulation |
| Temporal variation | short-window standard deviation of the above | repetition and slow gestures |
| Static stability | E8 label unchanged for N frames with low activity in all signals | when the hand is really still |

### 4.2 Decision structure

1. **STOP first, unchanged and instant.** Nothing below may delay it (`docs/stop_safety_policy.md`).
2. **Activity = the maximum of the normalised signals**, not the wrist alone. A low-threshold *wake-up* opens a collection window; it does not decide the class.
3. **Collect and classify a sliding window** (or a variable window closed by the activity ending or a maximum duration), including a **background (no-gesture) class** trained on outside-annotation windows and, later, recorded idle segments. This is the `no_gesture` class that the Task 06 checklist already plans (gate item G5: no-gesture windows built by `analyze_dynamic.py build`); whether those windows suffice is checked at the freeze. The dynamic classifier decides whether a gesture happened; the gate does not.
4. **Mask static results only when evidence supports it:** wrist motion above a threshold, or an accepted dynamic prediction in progress. Finger-only activity that is *not* accepted does not mask static commands, so a held static pose is not blocked; the dynamic classifier must then reject (background) or accept. A statically stable hand with low activity in every signal goes to E8 as now.
5. **When unsure, no command.** Below-threshold dynamic confidence, an incomplete window or a window shorter than the minimum is rejected, as in `decide()` today. A dynamic command still goes through `RobotStateService.perform`, which refuses everything except stop while stopped, and never produces `stop`.
6. **Window consistency:** train with boundary jitter and with the same window rule the live buffer uses (section 5).

### 4.3 What would change in the code (when approved; none done)

| Place | Change |
|---|---|
| `movement/detector.py` or a new `activity` module | additional signals; state machine on the combined activity; the wrist-only detector stays as one input |
| `realtime/router.py` | route on combined activity and classifier state; mask rule from 4.2(4); background outcome |
| `realtime/sequence.py` | optional windowing modes; duration kept as an input |
| `dynamic/` new version (`dyn-v2`) | new feature module beside dyn-v1; never overwrite dyn-v1 |
| Command engine, E8 | **no change** |

### 4.4 Why this design [Hypotheses, to be tested]

* It makes slow or finger-dominated gestures (13–15, 07–09, 11) visible to the pipeline without lowering one speed threshold until everything triggers.
* It moves the decision "is this a gesture" from a hand-set gate to a validated classifier outcome, which can be evaluated (false activations) instead of tuned by eye.
* Keeping the wrist signal as one of several preserves what works for classes 01–03, 16, 17.

### 4.5 Risks

| Risk | Mitigation |
|---|---|
| More activity means more false dynamic activations | background class, a confidence threshold chosen on training folds, false-activation-rate metric in the plan |
| Hand orientation and rotation look like articulation | rotation-invariant signals and an explicit orientation signal |
| Background data is not rest | build it from outside-annotation windows and add recordings of idle, entering and leaving once live testing is allowed |
| Duration mismatch between annotation and live segmentation | boundary-jitter training and the detector-segmented test in the plan |
| Latency | window features and a small classifier are cheap; the existing 363 ms verdict delay would change and must be measured |
| STOP regression | the STOP tests in `tests/test_realtime_router.py` must pass unchanged |

## 5. Interim recommendations that need no model

1. **Do not enable the current router in the application** until the above is decided: classes 13–15 style gestures would be fragmented and E8 would stay active during them. (It is not enabled today.)
2. Keep the wrist detector as a diagnostic signal only; do not lower thresholds to catch slow classes.
3. When recording live data, include idle, entering and leaving segments and slow-gesture examples.
4. After the extraction: re-run the class analysis on all 27 classes and re-check this review.
5. Cross-check with runtime diagnostics: the movement state and recognition mode fields exist (`diagnostics/monitor.py`) and can log which signal opened a window once integrated.

## 6. Decisions needed from you

1. Approve building `dyn-v2` features and the activity signals as new modules (proposal only today).
2. Decide whether a background class is acceptable (needs training data selection rules).
3. Decide whether the 27 classes are all in scope or only those that map to robot commands.

## Decisions approved and implemented as code (experimental)

The three decisions (dyn-v2 as a separate pipeline, an explicit background class, all 27 classes) were approved. dyn-v2 features, activity signals, background provenance rules and evaluation helpers now exist in `src/gesturecontrol/dynamic_v2/` with tests; see `docs/dyn_v2_design.md` and `docs/dynamic_background_data.md`. Nothing is integrated, trained or tuned.

