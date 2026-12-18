# dyn-v2: design, schema, activity signals and compatibility risks (experimental, not integrated)

**Status.** Implemented as a separate package, `src/gesturecontrol/dynamic_v2/`, with automated tests. It is **not connected** to the router, the sequence buffer, the command engine, E8 or the application. dyn-v1 (`src/gesturecontrol/dynamic/`) is unchanged. Nothing has been trained. Scope approved: all 27 classes (`class_01..class_27`, names unverified) plus an explicit background class (`no_gesture` = 0).

## 1. What changes from dyn-v1, and why

| Problem measured on 663 training videos (Task 10) | dyn-v2 response |
|---|---|
| 61% of segments have fewer than 32 frames; 21.6% of steps repeat the previous frame; every non-initial zero velocity is such a repeat | **Linear interpolation** of positions and shape between the two real frames that bracket each step time; no repeat |
| 69 velocities above 20 palm/s, all in short segments, inflated 1.03 to 3.10 times (median 1.82) by dividing by the step interval | **Real-time velocity**: difference between adjacent valid steps divided by the real elapsed time of the two source positions |
| First step has velocity 0, indistinguishable from "not moving" | `velocity_valid` flag (0 only where no real velocity exists); value still 0 |
| Missing hand in a step is zero-filled | Gaps of at most `max_bracket_ms` (100 ms) between two real detections are interpolated and flagged `gap_filled`; larger gaps stay missing (`detected` = 0) |
| Shape coordinates mix rotation with articulation | Rotation-invariant geometry kept; **derivatives** of the geometry and per-finger speeds added; orientation angle (sin, cos) and its rate are explicit |
| Duration explains 89% of class variance | `duration_s` stays an explicit per-sequence scalar (not a column), so it can be included or ablated |
| Velocity columns heavy-tailed | `RobustClipper` (median/IQR, clip) fitted on training folds only |

## 2. Schema (`dynamic_v2/schema.py`, hashed by `schema_hash()`)

144 columns per step, 32 steps: posture 93 (60 shape + 33 geometry), finger 38 (33 geometry derivatives + 5 finger speeds), orientation 3, kinematics 6 (position, palm log ratio, velocities), masks 4 (`detected`, `gap_filled`, `velocity_valid`, `right_hand`). Per-sequence scalars: duration, detected share, gap-filled share, source frame counts, frame and step intervals, start/end times.

Experiment arms (column selections, `ARMS`): `v2p_posture`, `v2k_kinematics`, `v2f_finger` (posture + finger + orientation + masks, no wrist position or velocity), `v2c_combined` (adds kinematics). `V1I_NAMES` (105) is dyn-v1's 104 columns plus `velocity_valid`; `build_v1_compatible` switches each change on or off, and with `resampling="nearest"`, `velocity="step_interval"` reproduces dyn-v1 exactly (tested on clips with and without gaps, and on short clips). This resolves a mismatch in the earlier plan: arm A2 is **105** columns, not "the same 104".

## 3. Activity (`dynamic_v2/activity.py`) uses wrist and fingers

Five signals per frame, each averaged over 100 ms: wrist speed, palm-size rate, finger-joint speed (relative to the wrist), rate of change of the rotation-invariant geometry, orientation rate. Task 10 found wrist speed alone inside-vs-outside AUC about 0.5 pooled and a default wrist detector marking only 19 to 22% of classes 13 to 15 as moving, so wrist speed must not be the only evidence.

Policy (`static_mask`, tested): the answer is **no mask** unless there is sufficient evidence.
1. Instant STOP is never masked.
2. No hand: no mask.
3. Accepted dynamic prediction: mask.
4. Wrist motion sustained at least `wrist_min_ms` (250): mask.
5. Finger, geometry, rotation or palm-size activity only: **watch** (open a collection window), never mask. E8 keeps running.

Thresholds in `configs/dynamic_v2.json` are **placeholders**, untuned and unvalidated. They must be chosen on training participants only.

## 4. Evaluation tools (`dynamic_v2/evaluation.py`, `scaling.py`; no model)

Leave-one-participant-out generator over the 13 training participants with leakage assertions; paired participant-level bootstrap for arm differences; background false-activation rate (overall, per subtype, per participant, per minute), participant-cluster bootstrap and threshold sweep.

## 5. Smoke check (`artifacts/results/dynamic_v2_smoke/`, finished training files only, no training)

801 videos, 0 failed (extraction was still running; sealed-test, validation, partial files, ledger and run.json were not opened; guarded). In the 462 segments shorter than 32 frames: zero-velocity steps 36.4% in dyn-v1 (including the first step) against 0% of valid steps in dyn-v2; videos with a velocity above 20 palm/s: 9 in dyn-v1 (max 46.3), 1 in dyn-v2 (max 26.1). 258 background candidates in 251 videos. The comparison of peak activity inside vs outside the annotation (medians 16.9 vs 28.9) says only that the **placeholder thresholds and a max statistic are dominated by hands entering and leaving the frame and by transitions**; it is not evidence for or against any signal and nothing was concluded from it. The activity signals are to be judged by the participant-separated analysis, not by this check.

## 6. Compatibility risks

1. **Coupling to dyn-v1 code.** `dynamic_v2/features.py` imports `primary_hand` from `gesturecontrol.dynamic.features`; a future change to dyn-v1 would change dyn-v2. A test pins dyn-v1's 104 names.
2. **Sandbox provisioning.** `isolation.provision()` copies `src/gesturecontrol` into the worker folder, so this package is copied too. It imports only numpy and `gesturecontrol.*` (no web or training libraries). The already provisioned extraction worker was not touched; no worker or webcam was started.
3. **Column count.** 144 (v2) / 105 (v1-compatible) against dyn-v1's 104. The sequence buffer and router build dyn-v1 only; any model is bound to a schema hash. A dyn-v2 model needs a dyn-v2 buffer, which does not exist.
4. **Duration and boundaries.** Training windows are annotation-based; live windows will come from the movement detector. `shift_boundaries` exists to test this, but the effect is unmeasured.
5. **Interpolation can invent motion.** Linear interpolation across a gap of up to 100 ms creates positions that were not observed; they are flagged and capped.
6. **Finger speed includes rotation.** The per-finger speeds are wrist-relative but not rotation-removed; orientation rate is provided so a model can separate them.
7. **Geometry recomputed from interpolated shape** differs numerically from interpolating the geometry; both are linear but not identical.
8. **MediaPipe z noise** enters the shape and geometry columns.
9. **Background examples are not guaranteed true negatives** (see `docs/dynamic_background_data.md`).
10. **28 classes** (27 plus `no_gesture` 0) must match the Task 06 checklist, which already assumes this.
11. **Activity thresholds are placeholders**; enabling any activity decision before tuning could mask E8 wrongly. That is why masking requires sustained wrist motion or an accepted dynamic prediction, and why `static_mask` is not called by anything.
