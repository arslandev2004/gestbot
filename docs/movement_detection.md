# Movement detection (Task 05 preparation, corrected 2026-12-18)

**State:** the component, the analysis pipeline and their tests are written and corrected after the Task 05 review. The full-dataset analysis has **not been run**: the DHG extraction was still running. Every number below comes from the **54-video pilot** (42 train, 12 validation videos, no sealed-test participant, 1 to 2 videos per class) and only shows that the code works. Nothing is connected to the command engine, E8 or the application. No model was trained.

## 1. What it measures, and what it does not

The detector measures **hand movement**: whether the followed wrist moves. It does **not** detect gestures. A raised or lowered hand moves too, and many gestures barely move the wrist. The annotated gesture window of a video is only a reference to compare the movement against. **Wrist speed alone does not identify intentional gestures**; on the pilot the speed of annotated-gesture frames exceeded that of quiet frames with probability 0.58 (AUC; 0.5 is chance). Gesture identity is the job of the dynamic classifier (Task 06).

Every frame is exactly one of three observations, reported separately and never mixed:

| Observation | Meaning |
|---|---|
| `no_hand` | no usable hand in the frame, **whatever state the detector is holding through a short gap** |
| `stationary` | a hand was found and is not moving |
| `moving` | a hand was found and the detector says moving or candidate |

States of the detector (`detector.py`): `no_gesture` (no hand for longer than `max_gap_ms`), `stationary`, `moving` (speed reached `speed_on`), `candidate` (movement lasted `candidate_ms`). "Candidate" means "movement long enough to be worth classifying", not "a gesture".

## 2. Method

* Wrist position and palm size of the hand dyn-v1 follows. Speed = displacement / palm size / seconds, so it does not depend on camera distance or frame rate (tested).
* Speed is the mean of the raw speed over the last 100 ms (an exponential average left a 250 ms tail after a two-frame twitch and was rejected). Hysteresis: start at `speed_on`, end after `settle_ms` below `speed_off` (half of `speed_on`). A hand missing up to `max_gap_ms` keeps the state; longer ends the track.
* **Non-finite input** (a NaN or infinite wrist, palm size or timestamp) is treated as a missing hand and can no longer corrupt the speed or the palm-size reference (fixed; tested).
* Defaults in `configs/movement.json` are untuned starting values.

## 3. Metrics (all corrected)

Regions per video: `inside` (annotated gesture), `margin` (300 ms around it) and `quiet` (the rest). Videos with fewer than 3 hand frames inside are **left out and counted** (`videos_without_enough_hand_inside`), never counted as "no movement".

| Metric | Meaning |
|---|---|
| `movement_detected_rate` | share of usable videos with a movement candidate on a frame **that had a hand** inside the window. Gap frames that only hold a state do not count |
| `onset_inside_rate` | the candidate **began** inside the window (this replaces the old "hit", which counted a candidate that was already running when the window started) |
| `carry_over_rate` | the candidate was already running at the window start (the hand was being moved into place) |
| `coverage_mean` | share of hand frames in the window that were `moving` |
| `latency_ms_median` | window start to candidate onset, onset videos only |
| `quiet_candidate_rate`, `quiet_onsets_per_minute`, `quiet_moving_share` | movement in quiet frames. **Upper bounds on false movement**: the dataset has no rest annotation, so a hand entering or leaving counts here |
| `inside_no_hand_share` and the region x observation counts (`inside_moving`, `quiet_no_hand`, ...) | the three observations side by side |
| `speed_auc_inside_vs_quiet` | how well speed alone separates annotated-gesture frames from quiet frames |
| `switches_per_video` | changes between stationary and moving, over frames with a hand only |

Threshold choice (`thresholds`): a 56-setting grid is scored on **train participants only** with `selection_score` = mean of `movement_detected_rate` and (1 - `quiet_candidate_rate`). This is a heuristic for ranking, **not an accuracy**: because quiet movement is partly real, it favours stricter settings by construction. The grid is reported whole with a `pareto` flag for settings no other setting beats on both measures. **Validation participants are measured once, for the chosen setting only**; the grid file carries no validation numbers. The grid range and defaults were set after looking at the pilot, which included validation participants, so the validation figures are not fully independent of those choices (stated in the report file).

Also corrected: `selection_score` refuses to run when nothing is usable (it used to fail with a type error); path length ignores jumps across missing frames; the old denominator counted frames without a hand as non-moving.

## 4. Pilot observations (code check only, chosen setting `speed_on` 3.0, `candidate_ms` 250)

| | Train (42) | Validation (12) |
|---|---|---|
| Movement candidate in the window | 0.69 | 0.67 |
| Candidate began inside the window | 0.64 | 0.50 |
| Candidate already running at the start | 0.05 | 0.17 |
| Mean wrist-movement coverage of the window | 0.47 | 0.59 |
| Median onset latency | 433 ms | 250 ms |
| Quiet-frame videos with a candidate (upper bound) | 0.36 | 0.25 |
| Speed AUC, gesture vs quiet frames | 0.58 | 0.57 |

* The earlier "hit rate 0.91 / 0.83" came from the inflated metric and at a looser setting; it should not be quoted.
* In 11 of 27 pilot classes the wrist moved on less than 30% of the annotated frames: those gestures are mostly finger or pose changes that a wrist-movement gate cannot see. With 1 to 2 videos per class this is a pointer, not a finding.
* **Consequence:** wrist movement is a gate that holds back static commands while the hand moves; it is not evidence that a gesture happened. A moving-hand gate will also miss gestures whose wrist is still.

## 5. STOP

STOP remains instant (decision recorded in [stop_safety_policy.md](stop_safety_policy.md)). `static_allowed(state, label)` always allows an instant-stop label.

## 6. Files

`src/gesturecontrol/movement/{detector,signals,pipeline}.py`, `configs/movement.json`, `scripts/analyze_dynamic.py`, `tests/test_movement.py`, `tests/test_movement_corrections.py`.
