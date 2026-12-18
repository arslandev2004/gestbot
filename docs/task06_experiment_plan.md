# Task 06 experiment plan: comparing dynamic feature versions (proposal)

**Status: a proposal. Nothing was run or trained.** It extends [task06_checklist.md](task06_checklist.md) (approved decisions D1–D5, gate G1–G9) with a controlled comparison of four feature versions, motivated by [dynamic_feature_quality_review.md](dynamic_feature_quality_review.md) and [dynamic_architecture_recommendations.md](dynamic_architecture_recommendations.md). If you approve it, it becomes part of the pre-registration file (G8). **No model is trained before the gate (extraction finished, `verify` passed, dataset frozen, pre-registration hashed).** The sealed-test participants stay untouched until the single final evaluation (F12). Labels: **[Proposal]** unless stated; **[Measured]** points to Task 09 and 10 evidence.

## 1. Questions

| # | Question | Evidence so far |
|---|---|---|
| Q1 | Does the short-segment repeat/velocity artefact matter for classification? | [Measured] 61% of segments are under 32 frames; 24% of steps have zero velocity, all structural; extreme velocities are inflated 1.0–3.1×. |
| Q2 | Do explicit finger-articulation features help beyond posture sequences? | [Measured] no finger-motion features exist; rotation is mixed into shape coordinates; class explains much of the angle-range variance. |
| Q3 | Do wrist/palm kinematics add information on top of finger features, or can finger features carry the classes that have little wrist motion (13–15, 07–09, 11)? | [Measured] class typology in the review. |
| Q4 | Does each version survive realistic segmentation (boundaries differing from the annotation)? | [Measured] duration explains 89% of between-class variance. |

## 2. The four arms [Proposal]

One change at a time, built from the **same stored landmarks**. dyn-v1 files are never overwritten: new arms are new feature versions written to a new location by a new script.

| Arm | Name | Definition | What it isolates |
|---|---|---|---|
| A1 | **dyn-v1** (reference) | The stored sequences exactly as extracted: 32 × 104, nearest-frame resampling, velocity over the step interval. | baseline |
| A2 | **dyn-v1 with improved interpolation** (`dyn-v1i`) | Same 104 columns and the same time window. (a) Linear interpolation of positions and shape at the 32 times (the shape then the geometry recomputed from the interpolated shape), (b) velocities from the real frame timestamps of the two nearest real frames (not the step interval), (c) first-step velocity masked with a flag column instead of 0, (d) undetected steps linearly filled across gaps of at most 2 frames, otherwise zero with `detected = 0`, (e) robust scaling of velocity columns from training-fold statistics. | interpolation and velocity definition (Q1) |
| A3 | **Finger-articulation** (`dyn-v2f`) | A2's posture columns (60 shape, 33 geometry) **without** wrist/palm position and velocity, plus the finger block: per step the rotation-invariant geometry (the 10 joint angles, 5 straightness values, 4 spreads, 14 distances) and their time derivatives (from real frame times), fingertip-to-palm distance derivatives, per-finger activity (mean landmark speed in the wrist frame), hand orientation angle and its derivative (so rotation is explicit and not confused with articulation), plus the detection and mask flags. | what articulation alone can do (Q2) |
| A4 | **Combined** (`dyn-v2c`) | A3's columns plus A2's wrist/palm position, palm-size change and velocities. | whether wrist motion adds to finger motion (Q3) |

Duration (`duration_s`, from the annotated or the detector-cut segment) is **always supplied as one scalar**, and a duration-ablation (below) reports its contribution. Time is a window of 32 steps in all four arms in the primary comparison; alternatives are secondary ablations (section 6).

New code goes in new files only (suggested: `src/gesturecontrol/dynamic_models/features_v2.py`, `scripts/build_dynamic_features_v2.py`), reading `landmarks/development` for the frozen training and validation participants. Unit tests: exact reproduction of A1 from the same arrays (A1 must equal the stored features bit for bit), each change of A2 can be switched off separately and with all of them off A2 equals A1, no sealed path can be opened, rotation invariance of the rotation-invariant block.

## 3. Evaluation design (participant-separated)

Data: the 13 training participants (and later the 4 validation participants); never a video of a participant on both sides of any split.

| Stage | Design |
|---|---|
| **Primary comparison** | **Leave-one-participant-out (13 folds)** on the 13 training participants, the same folds for every arm and every model, as in F4. All preprocessing (scalers, clipping bounds, PCA if used, imputation statistics) is fitted inside each training fold only. Out-of-fold probabilities are stored. |
| Hyper-parameters | Small pre-registered search spaces per model family, tuned by inner grouped CV on the training folds (or fixed defaults if the cost is too high; decide at G8). The same search effort in every arm. |
| Models | Random Forest, SVM (RBF), MLP only (approved scope). No LSTM/GRU. Two representations as in F3: R1 flattened (steps × columns) and R2 time-summary statistics (mean, std, min, max, range, first, last, plus duration). |
| Seeds | Fixed list; MLP and Random Forest repeated over the seed list; the participant folds are fixed. |
| Validation | After the arm and model are chosen from the training CV, the 4 validation participants are scored **once per frozen configuration** (looks counted, F9). They are not used to choose between arms. |
| Final | Per the approved plan: freeze, retrain on train+validation, open the sealed test once. |

Classes: all 27 (plus `no_gesture`) once the extraction is complete. **The 17 classes now available are not used to decide anything**; they could be used only to test the code, on synthetic data, with no training of the real models.

## 4. Metrics

Primary: **macro F1 per participant fold, then averaged** (so that participants are the unit of analysis). Also: accuracy, balanced accuracy, per-class precision and recall with support, confusion matrix (counts and row-normalised), inference latency (feature build + prediction, median and 95th percentile, single process, this laptop), and the **false command activation rate** (window level on `no_gesture` windows; system level on idle/entering/leaving sequences replayed offline through the router, F13). Calibration and the risk-coverage curve as in F7. No numeric acceptance targets before the results are reviewed (decision D1).

Supporting analyses (descriptive, reported even if unfavourable): per-class and per-participant tables; classes grouped by the exploratory typology (wrist, finger, mixed, low motion, repetition); classes 13–15 shown separately because they have little wrist motion and long duration.

## 5. Statistics

* Unit: participant. With 13 folds the intervals are wide; report them as they are.
* **One primary hypothesis**, written in advance: A4 against A1 on macro F1 (best model family per arm chosen by the training CV). Secondary comparisons: A2 against A1 (Q1), A3 against A2 (Q2), A4 against A3 (Q3).
* Paired differences per participant; **cluster bootstrap over participants** (10,000 resamples) for the 95% interval of the mean difference; a Wilcoxon signed-rank test as a robustness check. Multiple secondary comparisons are labelled exploratory, with no correction claimed.
* Report the effect in macro-F1 points and the number of participants who improved. No claim of benefit if the interval includes zero.
* Compare arms only on identical folds and seeds; report the variation across seeds as well as across participants.

## 6. Secondary ablations [Proposal]

| Ablation | Purpose |
|---|---|
| **Duration in/out** | [Measured] duration is the most class-informative quantity; see how much of each arm's result it carries. |
| **Boundary robustness** | Train on annotated segments; test each arm on (a) annotated segments, (b) segments with start and end shifted by ±100, ±200 and ±300 ms, (c) segments cut by the existing movement detector (default configuration, untuned) to mimic live segmentation. A feature version whose score collapses in (b) or (c) is risky for live use. |
| **Sequence length** | Steps 16, 32 and native-rate windows (fixed 30 fps, padded and masked up to a maximum), for A2 only, to see whether 32 stretched steps are a good representation. |
| **Rotation** | A3 with and without the orientation block, to see whether rotation explains classes 04, 10, 17. |
| **Representation** | R1 against R2 per arm. |

## 7. Controls and leakage guards

* Same participants, folds, seeds, hyper-parameter budget and code path for every arm.
* Features for each arm are built from the same frozen landmark files; the build refuses to open anything under `sealed_test` and logs the files read.
* Scaling, clipping, imputation and any selection are inside the folds.
* Sequence boundaries come from the annotation for training in every arm; the same for evaluation except in the boundary-robustness ablation.
* Takes of the same participant and class are never separated (participant folds).
* `no_gesture` windows are built by the rules fixed at G5 and assigned by participant.
* No threshold is chosen on the evaluation fold.
* Any code change after pre-registration requires a recorded new version, not a silent edit.

## 8. Prerequisites and order

1. Extraction finished (G1) and verified (G2), Task 05 corrections reviewed (G3), build and thresholds (G4, G6), freeze (G7).
2. Write this plan into the pre-registration file and hash it (G8).
3. Implement `features_v2` and its tests on synthetic and on the 17 finished classes **as code tests only** (no model fitting), see section 2.
4. Build A1–A4 features for the frozen training and validation participants (A1 is read from the stored files).
5. Run the primary comparison (F4, F9) and secondary ablations; freeze (F10); validate once; final refit and sealed test (F11, F12).
6. Report all four arms and all negative results (`docs/dynamic_results.md`, D3).

Compute (estimate, not measured): Random Forest, SVM and MLP on about 1,000 × 3,300 values are minutes per fit on this CPU; 13 folds × 3 families × 4 arms × seeds is hours, not days. The extraction must not be running while models are trained on the same machine if timing is reported.

## 9. Decision rules before looking at results [Proposal]

* An arm is **recommended for the application** only if it (1) is not worse than A1 on the primary metric (interval for the difference does not exclude a loss larger than a margin you set), (2) keeps its score under the boundary-robustness test, and (3) has an acceptable false command activation rate. Margins and acceptable rates are set by you after the first review, not by me.
* If A1 matches the others within the intervals, keep dyn-v1 (the simplest) and document that the improvements were not needed.
* If A3 or A4 clearly helps classes 13–15 (little wrist motion) but not others, consider using it only for those classes: a decision for the router design, not this plan.
* Classes the review marked for investigation (13–15, 12, 04, 10, 17) are reported individually whatever the overall result.

## 10. What this plan does not do

It does not train anything now, change dyn-v1, E8, the command engine, the movement detector or the router, build the dynamic command adapter, open validation or sealed-test content, or set accuracy targets. The activity-based router in the architecture recommendations is evaluated only offline, through F13, after a classifier exists.

## 11. Update after the Task 10 decisions (approved)

* **Scope.** All 27 classes (`class_01..class_27`, names unverified) plus an explicit background class (`no_gesture`, 0). Negatives must be genuine and documented (`docs/dynamic_background_data.md`); time outside an annotation is not assumed background.
* **dyn-v2 exists as code** (`docs/dyn_v2_design.md`): arms A2/A3/A4 correspond to `build_v1_compatible` (**105 columns**: dyn-v1's 104 plus `velocity_valid`; this corrects the "same 104 columns" wording in section 2), `v2f_finger` and `v2c_combined`. A1 stays dyn-v1, unchanged.
* **Added comparisons**: dyn-v1 against dyn-v2 with participant-separated folds (`leave_one_participant_out`, `paired_participant_bootstrap`); background false-activation analysis (`false_activation`, `cluster_bootstrap_rate`, `threshold_sweep`) for the activity signals (wrist, palm size, finger speed, geometry rate, orientation rate) and later the classifier; evidence that activity detection must not suppress E8 (`static_mask` default no mask) and that STOP is never masked.
* **Still not done**: no model trained, sealed test unopened, thresholds untuned, nothing connected to the application. Gate G1 to G9 in `docs/task06_checklist.md` still applies.

