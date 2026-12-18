# Task 06: plan for the dynamic gesture classifier (nothing is trained yet)

**Approved decisions of 2026-12-18 and the working checklist:** [task06_checklist.md](task06_checklist.md). Where this plan and the checklist differ, the checklist wins. In particular the final model is **refit on train + validation** with the frozen configuration and threshold, only Random Forest, SVM and MLP are in scope for now, classes stay `class_01` to `class_27`, and no numeric acceptance targets are set before the training results are reviewed.

**Preconditions:** the DHG extraction has finished; `analyze_dynamic.py verify` passes; `build` has written `train.npz` and `validation.npz`. This plan fixes the procedure **before** any result is seen. Numbers below are expected sizes from the dataset design, not results. Acceptance targets are left open on purpose: they must be agreed with the supervisor, not chosen after looking at scores.

## 1. Data and splits (fixed, participant-based)

| Subset | Participants | Gesture samples | Use |
|---|---|---|---|
| train | 13 | 1,053 (27 classes x 39) | fitting, cross-validation, calibration, threshold choice |
| validation | 4 | 324 (27 x 12) | independent checks and the choice between model families |
| test (sealed) | 4 | 324 (27 x 12) | opened **once**, at the very end |

Plus class 0 `no_gesture` windows from outside the annotated gesture, same subsets. The pilot gave about 0.4 to 0.5 usable windows per video, so roughly 400 train and 160 validation windows are expected; **check the real counts per participant first** (they sit mostly next to the gesture, none are hand-absent, and some contain real movement). If they are too few or too concentrated, relax `min_detected_share` or raise `per_video` and `tries` in `configs/movement.json` before training, and report the change.

Classes keep the dataset numbers 1 to 27; no names are invented (take them from the authors' paper if needed).

## 2. Inputs and representations

* Input `(32, 104)` dyn-v1 (`dynamic.features.NAMES`). Missing steps are zeros with `detected` = 0.
* **R1 flat:** 3,328 values. **R2 summary:** per feature the mean, standard deviation, minimum, maximum and the means of the three time thirds, plus path length and net displacement of the wrist; about 700 values. R2 tests whether the order of time steps matters. Report both for every model.
* Scaling (`StandardScaler`) and any PCA are fitted **inside each training fold only**.
* Handedness: nearly all pilot hands were right hands; report the left-hand count, and do not mirror (dyn-v1 forbids it).

## 3. Models

| Model | Notes |
|---|---|
| Baselines | chance (1/28); majority class; wrist-speed-only classifier (Task 05 showed speed barely separates gesture from quiet frames: AUC 0.58 on the pilot) |
| Random Forest | `n_estimators`, `max_depth`, `min_samples_leaf`, `class_weight='balanced_subsample'`; fast, a natural comparison with E8 |
| SVM (RBF) | needs scaling (and probably PCA on R1); `C`, `gamma`; probabilities come from the calibration step in section 5, not from the internal Platt option |
| MLP | the repository's MLP code (`models/mlp.py`) as the template; small layers, early stopping on a *grouped* inner split, several seeds |
| Optional later | a 1-D CNN or GRU on the raw sequence, **only** if the three above leave a clear gap that R2 vs R1 suggests is temporal. Not planned. |

Search budget fixed in advance (a small grid or a fixed number of random draws per family); the number of looks at validation is recorded.

## 4. Evaluation protocol

1. **Training participants only for tuning:** leave-one-participant-out or `GroupKFold` (13 groups), groups = participant. Take (repeat) 1 to 3 of one participant never straddle a fold. Choose hyper-parameters by mean macro-F1 across folds; report the spread.
2. **Out-of-fold (OOF) predictions** from step 1 are kept: they feed calibration and the threshold (section 5) without touching validation.
3. **Validation (4 participants):** each family's tuned model is scored once; the family is chosen by macro-F1. With 4 participants the choice is noisy, so report per-participant results and prefer the simpler model when differences are within the spread.
4. **Metrics:** accuracy, macro-F1, per-class precision/recall/F1 with support, the 28 x 28 confusion matrix (counts and row-normalised), top-2 accuracy, per-participant accuracy, and for the full system the false-command rate on `no_gesture` windows. Confidence intervals by resampling **participants** (cluster bootstrap), never samples.
5. **Control experiments:** shuffled labels (should be near chance), and a train-on-validation sanity check of the pipeline, to catch leakage.

## 5. Calibration and threshold selection

* RF scores are tree votes and SVM/MLP scores are not probabilities. Calibrate on **train OOF** predictions: temperature scaling or one-vs-rest isotonic/Platt with renormalisation; pick the method by OOF negative log-likelihood. Report NLL, Brier score, ECE (note: few samples per bin) and reliability diagrams.
* **One global confidence threshold** (per-class thresholds would overfit 39 samples per class). Rule fixed now: the lowest threshold whose selective accuracy on the OOF predictions reaches a target set by the supervisor, with the risk-coverage curve shown. A predicted `no_gesture` or a below-threshold prediction gives no command (`decide()`).
* Validation then **checks** the threshold (coverage, selective accuracy, false commands on no-gesture windows). If it misses the target, the threshold is re-chosen on train and validation OOF pooled across the 17 participants and validation is declared no longer independent for that threshold.
* The movement gate (Task 05) is evaluated as part of the system, not as a classifier input.

## 6. Final held-out test (once)

1. Freeze: dyn-v1 version, representation, model family and hyper-parameters, calibrator, threshold; store them with checksums and a note of how many times validation was used.
2. Run a dedicated script that refuses to start without an explicit confirmation flag and writes a marker so it cannot run a second time. Only then open `sealed_test`.
3. Report everything computed in section 4, including bad results; no retuning afterwards. If anything must change, the test set is considered used and that is stated.
4. **Decided:** the final model is refit on train + validation (13 -> 17 participants) with the frozen configuration and the frozen threshold. The threshold was calibrated for the smaller fit, so a diagnostic on the pooled participants is reported, without re-tuning (checklist F11).

## 7. Leakage and reproducibility controls

Whole participants per subset (seed 42, `dynamic.dataset.split_participants`); no-gesture windows stay in the subset of their video; durations for windows come from train gestures; scalers, PCA and calibrators fitted on training folds; sealed-test files blocked by `block_sealed_test` and refused by `read_development`; fixed seeds, pinned library versions, configuration and data hashes stored with every run under `artifacts/results/dynamic_models/<run>/`; every number in the report traces to a stored file.

## 8. Integration after training

The chosen model plugs in as `ScoringClassifier(scorer, classes, threshold, name)` (see [realtime_architecture.md](realtime_architecture.md)); the model file gets the same checksum pinning as E8. Measure classifier latency on this laptop and the end-to-end verdict delay (about 0.36 s on the synthetic scene before the classifier). A live-webcam check of false triggers is required before any dynamic command reaches the robot; the dynamic command adapter is **not** built yet.

## 9. Questions

Closed on 2026-12-18: acceptance targets (none before results are reviewed), final model (train + validation refit), temporal networks (not now), class names and commands (`class_NN`, no mapping). Still open: the source for descriptive class names (the authors' article has not been read).
