# dyn-v1 feature quality review (Task 10)

**Status: preliminary and exploratory.** Training participants only (13), the first 17 of 27 classes, 663 finished videos (one more than Task 09's 662: class_17 gained a video). The extraction was still running. No model was trained, dyn-v1 and every extraction output were left untouched (read-only), and no sealed-test or validation file was opened.

Labels used throughout: **[Measured]** a number from the recorded landmarks and stored features; **[Hypothesis]** an explanation or expectation that was not tested; **[Proposal]** a change that has not been made.

Evidence: `artifacts/results/dynamic_quality/classes_1_17/` (CSV, `summary.json`, graphs `q1`–`q8`), produced by `artifacts/results/dynamic_quality/investigate_quality.py --max-class 17` and `classify_classes.py`. A first run over all 710 finished training videos (classes 1–19, 18–19 still partial) is kept in `artifacts/results/dynamic_quality/` and agrees with every conclusion below.

## 0. Answers in short

| Question | Answer |
|---|---|
| Why are short sequences repeated? | dyn-v1 picks the nearest *source frame* for each of 32 evenly spaced times. With fewer than 32 frames, several steps land on the same frame. [Measured] |
| Do repeats distort velocity? | Yes, in a fully traced way: every unexplained zero velocity is a repeat, and every extreme velocity sits in a short, repeated segment and is inflated by the short step interval (1.03–3.10×, median 1.82). [Measured] |
| Would interpolation help? | It removes the artefact without losing position information in the measured fit. Whether it helps classification is untested. [Measured / Hypothesis] |
| Are missing-hand masks right? | Mostly yes. Two weaknesses: the first step's velocity is an unflagged zero, and 49% of the few missing steps could be recovered from a neighbouring frame. [Measured] |
| Is finger articulation represented? | Only implicitly, as a sequence of postures. There are no finger-motion features, and the shape coordinates mix articulation with hand rotation. [Measured] |
| Is wrist movement overemphasised? | Not in information (both carry class information); in scale yes: the 3 velocity columns are heavy-tailed. [Measured] The effect on a classifier is [Hypothesis]. |

## 1. Feature quality

### 1.1 Why short sequences are repeated

Code: `dynamic/features.py`, `sample_indices` and `segment_features`.

* `sample_indices` takes `np.linspace(t_first, t_last, 32)` and, for each time, the frame whose timestamp is nearest. It never interpolates. If the segment has fewer than 32 frames, two or more steps map to one frame. The design goal (Task 04) was a fixed-size input that is independent of frame rate.
* [Measured] The DHG gestures are short: median 27 frames (0.87 s). 406 of 663 videos (61.2%) have fewer than 32 frames and 63 have 15 or fewer. Steps that repeat the previous frame: 21.6% of all steps overall, median 58% for segments of 15 frames or fewer.

| Segment length | Videos | Repeated steps (median) | Distinct source frames (median) | Step interval (median) |
|---|---|---|---|---|
| 15 frames or fewer | 63 | 58% | 14 | 14 ms |
| 16–31 | 343 | 35% | 21 | 22 ms |
| 32–63 | 113 | 0% | 32 | 41 ms |
| 64 or more | 144 | 0% | 32 | 101 ms |

(Graph `q1_resampling_repeats.png`: distinct frames equal the segment length up to 32, then saturate.) Segments of 64 frames or more (classes 12–15) are *downsampled* instead: three real frames per step, so fast detail is averaged away or skipped.

### 1.2 Do repeated samples distort velocity?

How velocity is computed (`segment_features`): between consecutive detected steps, `(position_b - position_a) / (steps_apart * step_interval)`, where `step_interval = duration / 31`. The positions belong to *source frames* that are one real frame interval (33.3 ms) apart when a step lands on a new frame, and zero apart when it repeats.

* [Measured] **Zero velocity.** 24.06% of the 21,151 detected steps have all three velocities exactly 0 (5,088). They split into 663 first-found steps (velocity is never assigned) and **4,425 repeated frames. Nothing else produces a zero** (0 cases of identical positions across different frames).
* [Measured] **Inflation.** On a transition step the speed is divided by the step interval (median 28 ms; 14 ms for the shortest segments) instead of the real frame interval (33.3 ms). The factor is `real interval / step interval`: median 1.82 and range 1.03–3.10 among the 69 extreme steps (56 of 69 at 1.5× or more). Compared with the real frame times the 95th-percentile wrist speed is 1.8× too high for segments of 15 frames or fewer and 1.3× for 16–31, while for 32–63 it is 0.93× and for 64 or more 0.81× (averaged over steps).
* [Measured] The result is a bimodal velocity signal: zeros at repeats and inflated spikes at transitions. The *time-average* is not wrong, but the instantaneous values are.
* [Hypothesis] This hurts classifiers in two ways: the zero/spike pattern depends on segment length (which differs by class, so it can leak class information through an artefact), and it adds noise to the velocity columns. Neither was tested; no model was trained.

### 1.3 Would interpolation preserve temporal information better?

[Measured] Comparison on each segment's real frames (found frames only): nearest-frame sampling (dyn-v1) against linear interpolation of the same 32 times, wrist and finger-landmark positions. Errors are the fit of the 32-step series, linearly read back at the real frame times (palm sizes, median over videos):

| Segment length | Wrist error nearest / linear | Finger error nearest / linear | p95 speed true / nearest / linear | Zero-velocity steps nearest / linear |
|---|---|---|---|---|
| 15 or fewer | 0.000 / 0.003 | 0.000 / 0.007 | 3.75 / 6.85 / 3.77 | 60% / 0% |
| 16–31 | 0.004 / 0.005 | 0.005 / 0.009 | 5.52 / 7.00 / 5.15 | 31% / 0.3% |
| 32–63 | 0.016 / 0.010 | 0.025 / 0.021 | 5.45 / 5.09 / 4.65 | 0.2% / 0% |
| 64 or more | 0.007 / 0.006 | 0.011 / 0.010 | 1.49 / 1.21 / 1.16 | 0% / 0% |

(`interpolation_by_length.csv`, graph `q6`.) Position fit is equivalent (all errors under 0.03 palm). Linear interpolation removes the zeros and brings the p95 speed back to the real one for short segments. Caveats:

* Interpolation **adds no information**: 14 real frames are still 14 frames. It only removes the artefact.
* [Measured] Downsampling (64 or more frames) is unchanged by interpolation: p95 speed falls to 0.8× of real either way, because 3 frames are merged per step.
* [Hypothesis] Computing velocity from the real frame timestamps (and masking the first step) would give the same benefit without interpolating.
* [Proposal] Alternatives are listed in `task06_experiment_plan.md` (interpolation, native-rate windows, fewer steps).

### 1.4 Are missing-hand masks handled correctly?

* [Measured] Correct: the `detected` flag equals "a valid hand was found in that frame" for all 663 videos (0 mismatches); a step without a hand is all zeros with `detected = 0`; the velocity after a gap divides by the true number of steps elapsed; the displacement reference is the first *detected* step. Only 65 steps of 21,216 (0.3%) are undetected inside the annotated segments.
* [Measured] Weakness 1: **the first detected step has velocity 0, indistinguishable from a stationary hand** (663 steps, 3.1% of detected steps); there is no flag for "velocity unknown".
* [Measured] Weakness 2: of the 65 undetected steps, **32 (49%) have a neighbouring frame (±1) with a hand**: they were lost only because the nearest-frame rule picked the one frame without a hand. Interpolation across such 1-frame gaps would recover them.
* [Measured] Hand identity: 48 frames in the segments show two hands; the followed hand switched index 16 times in 8 videos (2 of the 69 extreme velocities). Small, but not zero.
* [Hypothesis] Zero-filled steps are mixed with real values when a classifier standardises columns. Detection-aware scaling (statistics from detected steps only) is the safer choice; untested.

### 1.5 Is finger articulation adequately represented?

* [Measured] Each step holds 60 non-wrist shape coordinates and 33 geometry values (10 joint angles, 5 straightness ratios, 14 distances, 4 spreads), so postures are fully present. Per-step finger posture is therefore available, but there is **no finger-motion feature**: no angle velocity, no fingertip speed, no per-finger activity. A classifier has to learn the change from the step-to-step difference of postures.
* [Measured] The shape coordinates are wrist-relative and **not rotation-normalised** (by design, so inverted gestures stay distinct). A rigid rotation of the hand therefore changes all finger coordinates without any finger bending. In classes 04, 10 and 17 the mean landmark shift relative to the first frame is 1.4–1.75 palm sizes, while the rotation-invariant angle range stays at 0.08–0.15 (about 14–27°): their "finger" change is mostly hand rotation or orientation, not articulation (`class_typology.csv`, flag `large_shape_change_without_angle_change`).
* [Measured] Rotation-invariant articulation (angles, straightness, spreads) is largest for classes 11 (0.45), 09 (0.28), 08 (0.26), 05 (0.23), 06 (0.19), 07 (0.18) and lowest (0.02–0.08) for classes 01–03, 10, 12, 14, 15, 16.
* [Measured] The class explains a large part of the between-video variance of finger measures (eta squared 0.69 for finger extent, 0.77 for the angle range, 0.84 for finger path; descriptive, not a classifier), so articulation does carry class information.
* [Measured] Finger usage differs by class (heat map `q4`): classes 01 and 02 move index, middle and ring about equally and the thumb least; class 09 mostly the index; classes 04 and 17 move all fingers together (consistent with rotation or opening).

### 1.6 Is wrist movement overemphasised?

* [Measured] Counts: 6 of 104 columns are wrist or palm kinematics (position 3, velocity 3). 93 columns are posture, 2 are flags, 3 are constant zeros (the wrist origin).
* [Measured] **Scale and tails** (detected steps; `feature_groups.csv`):

| Group | Median std | Max abs z | Share of values above 5 sd | Median excess kurtosis |
|---|---|---|---|---|
| Shape (60) | 0.36 | 7.5 | 0.1% | 1.6 |
| Geometry (33) | 0.26 | 11.4 | 0.2% | 2.2 |
| Wrist/palm position (3) | 0.48 | 8.0 | 0.3% | 6.4 |
| **Wrist/palm velocity (3)** | **2.60** | **29.1** | **0.7%** | **32.7** |

* [Measured] Class information: duration explains 89% of between-video variance (eta squared; this is a property of the dataset's annotation), wrist extent 79%, wrist path 76%, palm range 60%, angle range 77%, finger path 84%. Wrist movement is not stronger than the finger measures.
* [Hypothesis] Wrist kinematics are not over-represented in information but can dominate distance-based models (SVM, MLP after standard scaling) through the heavy-tailed velocity columns; random forests are insensitive to scale. Untested.
* [Measured] An important side finding: **gesture duration is the single most class-informative quantity** (eta squared 0.89), yet dyn-v1 time-normalises to 32 steps and keeps duration only in a separate `duration_s` value. Live, the duration depends on how the movement detector cuts the sequence, which can differ from the dataset's annotation. See `dynamic_architecture_recommendations.md`.

## 2. Velocity investigation

[Measured] 69 of 21,151 steps (0.33%) in 36 of 663 videos (5.4%) have a velocity component above 20 palm sizes per second. The maximum is 65.4 (class_17, user 04, video take 2, steps 19, frames 50→51). Listing: `velocity_extremes.csv` (video, step, source frames, component, dyn-v1 value, value over the real frame times, inflation, flags, cause). Largest ten:

| Video | Step | Frames | dyn-v1 | Over real frame time | Inflation | Primary cause |
|---|---|---|---|---|---|---|
| c17_u04_t2 | 19 | 50→51 | 65.4 | 38.0 | 1.72 | sustained real motion |
| c17_u04_t2 | 22 | 52→53 | 46.3 (palm) | 26.9 | 1.72 | hand index switched |
| c06_u18_t1 | 21 | 40→41 | −37.5 | −15.7 | 2.38 | short-step inflation |
| c05_u18_t1 | 26 | 66→67 | 34.7 | 22.4 | 1.55 | sustained real motion |
| c17_u04_t3 | 22 | 52→53 | 34.3 | 26.5 | 1.29 | sustained real motion |
| c06_u10_t1 | 12 | 40→41 | −34.0 | −13.2 | 2.58 | short-step inflation |
| c17_u04_t2 | 25 | 54→55 | 33.0 | 19.2 | 1.72 | missing-hand gap nearby |
| c04_u02_t1 | 28 | 42→43 | 30.0 | 13.6 | 2.21 | short-step inflation |
| c11_u10_t2 | 24 | 26→27 | 28.9 | 9.3 | 3.10 | short-step inflation |
| c06_u10_t1 | 15 | 41→42 | −28.6 | −11.1 | 2.58 | short-step inflation |

Cause by a fixed rule order (hand switch, missing-hand gap, step-interval inflation of 2× or more, reversing spike, otherwise sustained). The rules are heuristics:

| Primary cause | Steps | Median dyn-v1 / real-time value (palm/s) |
|---|---|---|
| Sustained real motion (inflation 1.03–1.94×) | 38 | 22.4 / 14.1 |
| Short-step interval inflation of 2× or more | 25 | 24.0 / 10.5 |
| Hand identity switch | 2 | 36.3 / 19.4 |
| Missing-hand gap nearby | 2 | 30.7 / 16.0 |
| Spike that reverses (jitter-like) | 2 | 25.1 / 13.8 |

Findings:

1. [Measured] **All 69 are in segments shorter than 32 frames** and **all are inflated by the step interval** (1.03–3.10×; 27 of them by 2× or more). Short-segment resampling is the main amplifier.
2. [Measured] **Most are not isolated spikes.** For 58 of 69 the median raw wrist speed in the frames around the step (about 7) is at least 5 palm/s. After re-timing, the median is 12.8 and the maximum 38.0 palm/s. So the motion is genuinely fast (wrist moves about a palm per frame at the extreme: `palm_unit` median 82 px), not mere jitter.
3. [Measured] **Tracking jitter, missing-hand gaps and hand switches explain only 6 of 69** under these rules. The detector for jitter (a reversal) is crude; subtler jitter is not excluded. [Hypothesis]
4. [Measured] Concentrated by participant and class: user 10 (21 steps), user 04 (13), users 09 and 12 (8 each); class_17 (19), class_06 (17), classes 02 and 05 (10 each). These are the fast, large-movement classes (section 3).
5. [Measured] Raw per-frame wrist speed over annotated segments: 99th percentile 9.9, maximum 61.5 palm/s (one frame pair; not examined individually).
6. [Proposal] Compute velocity from real frame times, mask the first step, clip or scale robustly using training statistics, and check the few hand-switch cases.

## 3. Class-specific analysis (classes 1–17, training participants)

Classes are called `class_NN`; no names are invented. Quantities (median over 39 videos each): wrist extent (largest distance of the wrist from its start, palm sizes), wrist path (palm sizes), rotation-invariant angle range (finger articulation, 0.15 is about 27°), and the share of annotated frames the current movement detector (default configuration, **untuned**, no result used for tuning) labels moving. Rules for the types are fixed in `classify_classes.py` and are descriptive only: wrist = extent ≥ 1.0 or path ≥ 3.0; articulation = angle range ≥ 0.15.

| Class | Type | Wrist extent | Wrist path | Angle range | Shape change incl. rotation | Frames moving (wrist gate) | Notes |
|---|---|---|---|---|---|---|---|
| 01, 02, 03 | **wrist** | 1.6 | 1.9–2.1 | 0.02 | 0.3–0.6 | 0.90–0.97 | one stroke, fingers nearly constant |
| 16 | **wrist** | 2.43 | 2.65 | 0.06 | 0.97 | 0.99 | large translation, depth change 0.36 |
| 17 | wrist (boundary) | 3.71 | 4.66 | 0.15 | 1.75 | 0.96 | largest motion, depth change 0.52; articulation at the cut |
| 10 | wrist (boundary) | 1.13 | 4.08 | 0.08 | 1.38 | 0.99 | path/extent 3.6: repeated movement |
| 12 | wrist | 0.40 | 5.62 | 0.08 | 0.72 | 0.99 | path/extent 14: oscillation in a small area; 2.9 s |
| 04 | wrist (boundary) | 1.30 | 1.74 | 0.13 | 1.50 | 0.79 | shape change mostly rotation |
| 05 | **mixed** (boundary) | 1.00 | 1.66 | 0.23 | 1.00 | 0.93 | wrist and fingers |
| 06 | finger (boundary) | 0.95 | 1.34 | 0.19 | 0.91 | 0.90 | wrist at the cut |
| 07, 08, 09, 11 | **finger** | 0.25–0.45 | 0.5–0.8 | 0.18–0.45 | 0.45–0.66 | 0.72–0.92 | small wrist motion, clear articulation (11 largest) |
| 13 | finger (boundary) | 0.53 | 1.18 | 0.15 | 0.36 | **0.22** | 3.2 s, slow |
| 14, 15 | **low motion** | 0.47, 0.55 | 1.15, 1.17 | 0.08 | 0.27, 0.28 | **0.20, 0.19** | 3.1–3.2 s, slow |

Reading (all [Measured] unless noted):

1. **Dominated by wrist motion:** 01, 02, 03, 16, 17, 10, 12, (04). Three of them (10, 12 and in part 17) are repetitive or depth-changing rather than a single sweep.
2. **Dominated by finger articulation:** 07, 08, 09, 11 clearly; 06 and 13 on the boundary.
3. **Mixed:** 05 (clear), 04, 06, 17 (boundary).
4. **Further investigation needed:**
   * **Classes 13, 14, 15** (3 s, wrist moving on only 19–22% of the frames, angle range 0.08–0.15, shape change 0.3). Whatever distinguishes them is small in every measure here. [Hypothesis] subtle or slow finger or orientation changes, depth, or a held pose with small drift. The 3-D depth coordinate (noisy in MediaPipe) was not analysed.
   * **Class 12:** 14× path/extent, 3 s: repetitive movement; its time structure (frequency, repetitions) is not captured by a 32-step stretch.
   * **Classes 4, 10, 17:** large shape change without angle change: rotation or whole-hand orientation. Rotation-sensitive features need care.
   * **Class 17 and 06 and 02:** largest velocities (section 2).
5. **Variation within a class and between participants:** for every class a large share of the variance in wrist extent (eta squared 0.28–0.73) and finger extent (0.32–0.76) is explained by the participant (`class_profile.csv`). Within the same class, videos fall into different types: only classes 03 (100%) and 10 (92%) have more than 90% of their videos in one type; classes 07, 08, 09, 14, 15 have 51% or less (`types_vary_within_class`). So the types above describe the typical video, not every video.
6. [Measured] **Segment length:** classes 07, 08, 11 have a median of 16–17 frames and a 48–52% repeat share; classes 12–15 have 88–97 frames and no repeats (but are downsampled 3:1).

Caveat: finger extent as used in the `finger_extent` column contains rotation; the typology therefore uses the rotation-invariant angle range for articulation.

## 4. Is dyn-v1 sufficient?

* [Measured] The input *contains* wrist motion, finger posture sequences and duration, and class identity explains much of the variation in all of them; there is no evidence yet that dyn-v1 cannot represent these 17 classes.
* [Measured] It has three concrete, fixable defects: the repeat/inflation artefact in 61% of the videos, the unflagged first-step velocity (3% of steps) and heavy-tailed velocity columns.
* [Measured] It has two structural gaps: no explicit finger-motion features, and rotation mixed into the shape coordinates.
* [Hypothesis] The defects may or may not limit classification. The only way to find out is the controlled comparison in `task06_experiment_plan.md`, after the extraction is complete and the dataset frozen. **dyn-v1 was not changed**; improved variants must be new versions.

## 5. Limits of this review

* 17 of 27 classes; 13 training participants; one dataset; all numbers may change when the extraction finishes.
* Finger and class typology rules are mine, fixed in advance in the script; boundaries are given. They are exploratory, not a classification of the gestures' meaning.
* "Outside the annotation" frames are not rest frames; movement-signal AUCs are discussed in `dynamic_architecture_recommendations.md`.
* No data from validation or the sealed test were read; no classifier or threshold was fitted.
* Jitter was judged by a crude reversal rule; the Hand Landmarker's own noise was not measured separately.

## 6. Reproduce

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe artifacts\results\dynamic_quality\investigate_quality.py --max-class 17
.venv\Scripts\python.exe artifacts\results\dynamic_quality\classify_classes.py
```

Both refuse to overwrite existing outputs, read only finished training files (a guard blocks sealed-test, validation, partial files, the ledger and `run.json`) and run at below-normal priority.
