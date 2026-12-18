# Task 06 preregistration: dyn-v1 versus dyn-v2 (written before any training; nothing has been run)

Machine-readable twin: `configs/dynamic_models.json` (its `plan_hash` must equal `experiment.plan()["plan_hash"]`, tested). Its sha256 goes into `dataset_freeze.json`. **Status: approved 2026-12-18 (Task 14 decisions). No training authorized yet.** Any departure is written in `docs/progress.md`, dated, before the affected result is reported.

## 1. Research questions
RQ1 Does dyn-v2 (B) classify the 27 gestures plus background better than dyn-v1 (A) on unseen participants? RQ2 Do the finger-derivative columns help (B vs C)? RQ3 Do the explicit orientation columns help (B vs D)? RQ4 Does a classifier trained with unverified DHG candidate negatives fire falsely on background windows of unseen participants, and does that differ between A and B?

**Primary hypothesis:** B has a higher participant-level macro F1 than A. Tested separately in the three model families with a participant bootstrap interval and Holm correction over the three; no numeric margin is fixed in advance. "No difference detected" is a valid outcome.

## 2. Configurations and models
| | Columns | Content |
|---|---|---|
| A | 104 | dyn-v1 as stored |
| B | 144 | dyn-v2 |
| C | 106 | dyn-v2 without the finger group (derivatives and finger speeds; posture kept) |
| D | 141 | dyn-v2 without the orientation group |

Random Forest, SVM (RBF), MLP, fixed settings and search spaces in the config. Inputs are 32 steps x columns flattened; duration and detected share are **not** inputs (a duration-added ablation is secondary). Classes: `class_01..class_27` and background 0. Class weight `balanced`, no resampling (background has 446 training windows against 39 per gesture class, an 11-fold imbalance, reported). SVM/MLP: robust clipping then standard scaling fitted on the training fold only.

## 3. Evaluation
Outer: leave-one-participant-out over the 13 training participants (no participant in both sides, asserted). Inner (hyperparameters): GroupKFold(4) by participant inside each outer training set, seed 42. Identical rows, folds and seed for all 12 cells. Validation (4 participants): **one** look at all 12 cells after the configuration is chosen; reported, never used to tune. The sealed test is not part of any of this.

**Metrics:** macro F1 (primary), accuracy, balanced accuracy, per-class precision and recall, confusion matrix, inference latency, false command activation rate, background false-activation rate. Short segments (under 32 frames, 58% of gestures) reported separately.

## 4. Model selection (no numeric acceptance target is invented)
Hyperparameters: highest mean inner macro F1; ties to the simpler setting. Candidate for use: the cell with the highest mean outer macro F1; cells within one bootstrap standard error prefer fewer columns, then lower latency. Any acceptance targets are written in a dated decision note after reviewing training results and before validation is opened.

**Threshold:** one global confidence threshold from training out-of-fold predictions only; candidate rules R1 (macro F1 with rejections as errors), R2 (background false-activation ceiling) and R3 (wrong-command ceiling) are in the config; **decision note, 2026-12-18: primary rule R2 then R3; background false-activation ceiling 0.05 (R2) and wrong-command ceiling 0.05 (R3), both on training out-of-fold data; if no threshold satisfies both, nothing is mapped.** The ceilings were fixed before any model output exists. Rejected, uncertain and insufficient-data predictions never map to a command.

## 5. Background evaluation
Window-level false-activation rate over background windows of held-out participants, by subtype and participant, participant-cluster bootstrap (2000, seed 42); activity-signal false activation over a threshold sweep. **All 544 windows are unverified candidates** (`docs/dynamic_background_data.md`; manifest in `artifacts/results/dynamic_background/`); results are reported for all candidates and for the reviewed subset when it exists, with the caveat that a high rate may reflect gestures hidden among the candidates. Consented recordings do not exist yet; if made, they join as held-out participants only.

## 6. One-time sealed-test protocol
Preconditions: verified `dataset_freeze.json`; this file's hash in it; configuration and threshold frozen; validation look used at most once; gate G1 to G9 done; your written approval. Then: check the sealed listing hash against the freeze (names and sizes); refit on train + validation with the frozen configuration; open the 324 files **once** with a logged script; compute every metric, save raw predictions; report everything. No second evaluation and no change afterwards; a defect found later is a reported deviation and the sealed test is regarded as spent.

## 7. Not included
LSTM/GRU, augmentation, class resampling, hand-picked examples.

## 8. Known weaknesses stated in advance
The movement gate is weak (inside-vs-quiet speed AUC 0.57 train, 0.51 validation), so activity is advisory. Condition A differs from B in windowing details as well as columns. C and D remove derived columns, not the underlying information. Training windows are annotation-based while live windows will come from the detector. The inner search multiplies compute (about 2,500 fits plus the outer fits; time not measured).

## 9. Approved decisions (2026-12-18)
G3 (Task 05 corrections) approved; nested participant-based CV with a 4-fold inner loop approved; one validation comparison of the 12 configurations approved; the 544 DHG candidates stay unverified and are not genuine background examples; all 27 classes keep `class_NN` until verified; **no training is authorized yet**.

## 10. Restrictions on the validation comparison
One look at all 12 cells after hyperparameters and threshold are fixed from training data; validation participants (5, 8, 13, 21) are not used for fitting, search, threshold, scaling or weights before it; nothing is changed in response; all 12 cells are reported; with four participants the comparison is descriptive and cannot establish significance; a second or partial look is a deviation recorded before it is run; the sealed test is not touched.
