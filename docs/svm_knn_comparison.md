# Week 2, Task 8: SVM and KNN training and comparison with Random Forest E8

Status: finished on branch `weektwo`, **nothing committed**. E8 (`random_forest_exp_e8_v1`,
SHA-256 `b3aeb35b…c44b7`) is unchanged and remains the active model; its checksum was verified
before and after the run. The sealed test partition was not opened (the runner calls
`splits.block_sealed_test()` first and only `load_partition("train"/"validation")` is used).
All numbers below are **validation** numbers, produced by `scripts/run_svm_knn.py`; private
outputs are in `artifacts/results/svm_knn/` and `artifacts/models/svm_knn/` (both git-ignored).

## 1. Method

| Item | Value |
|---|---|
| Rows | 23,059 training, 4,937 validation (frozen group split, seed 42) |
| Inputs | the E8 transform: mirror left hands, + 33 geometry features = 96 (fingerprint `9043d3b02c2acffc`) |
| Labels | 19, sorted class order |
| Scaling | `StandardScaler` **fitted on the training rows only**, inside the saved pipeline |
| Software | scikit-learn 1.9.1, numpy 2.4.6, scipy 1.17.1; CPU only, one thread |
| Code | `src/gesturecontrol/models/svm_knn.py`, `scripts/pilot_svm_knn.py`, `scripts/run_svm_knn.py`, `configs/svm_knn.json`, `tests/test_svm_knn.py` |

**Pilot first** (`pilot.json`, training rows only, 1.5k / 3k / 6k stratified rows): RBF SVM fit
took 0.4 → 0.7 → 2.4 s (C=10) and 0.6 → 2.1 → 6.5 s (C=100, gamma 0.03), growing a little faster
than linearly; LinearSVC took 1.8 → 3.8 → 11 s; KNN needs no fitting, but one call costs 5–12 ms and
grows with the training size. Extrapolating to 23k rows gave roughly 0.5–2 minutes per SVM fit, so
the whole 33-candidate grid was affordable (it took well under an hour on the throttled laptop).
The pilot did not use validation data and saved nothing.

**Grid** (bounded, 33 candidates): linear SVM C ∈ {0.01, 0.1, 1, 10}; RBF SVM C ∈ {1, 10, 100} ×
gamma ∈ {`scale`, 0.003, 0.03}; KNN K ∈ {3,5,7,9,11} × {uniform, distance} × {Euclidean,
Manhattan} (brute-force search, because tree indexes do not help in 96 dimensions). Each candidate
was fitted on training rows and scored on validation.

## 2. Hyperparameter experiment table (validation)

### SVM
| Candidate | Accuracy | Balanced acc. | Macro F1 | Detection-aware | No-gesture recall | Fit s | File MB | 1-hand median ms |
|---|---|---|---|---|---|---|---|---|
| linear_C0.01 | 0.9688 | 0.9670 | 0.9665 | 0.8198 | 0.9875 | 39.7 | 0.02 | 3.4 |
| linear_C0.1 | 0.9733 | 0.9719 | 0.9712 | 0.8236 | 0.9875 | 36.9 | 0.02 | 3.4 |
| linear_C1.0 | 0.9749 | 0.9736 | 0.9729 | 0.8250 | 0.9875 | 26.6 | 0.02 | 1.6 |
| linear_C10.0 | 0.9751 | 0.9735 | 0.9732 | 0.8252 | 0.9903 | 28.0 | 0.02 | 1.9 |
| rbf_C1.0_gscale | 0.9725 | 0.9700 | 0.9702 | 0.8229 | 0.9958 | 12.8 | 3.37 | 35.3 |
| rbf_C1.0_g0.003 | 0.9690 | 0.9662 | 0.9664 | 0.8200 | 0.9958 | 19.9 | 4.18 | 18.6 |
| rbf_C1.0_g0.03 | 0.9702 | 0.9672 | 0.9693 | 0.8210 | 0.9986 | 37.5 | 3.81 | 25.9 |
| rbf_C10.0_gscale | 0.9753 | 0.9730 | 0.9732 | 0.8253 | 0.9972 | 14.2 | 2.81 | 19.7 |
| rbf_C10.0_g0.003 | 0.9751 | 0.9727 | 0.9728 | 0.8252 | 0.9972 | 10.6 | 2.42 | 37.9 |
| rbf_C10.0_g0.03 | 0.9741 | 0.9716 | 0.9733 | 0.8243 | 0.9972 | 38.1 | 3.84 | 6.8 |
| rbf_C100.0_gscale | 0.9769 | 0.9748 | 0.9751 | 0.8267 | 0.9972 | 6.9 | 2.83 | 5.3 |
| rbf_C100.0_g0.003 | 0.9789 | 0.9769 | 0.9770 | 0.8284 | 0.9986 | 3.3 | 2.16 | 5.3 |
| rbf_C100.0_g0.03 | 0.9743 | 0.9718 | 0.9735 | 0.8245 | 0.9972 | 14.5 | 3.87 | 6.0 |

### KNN
| Candidate | Accuracy | Balanced acc. | Macro F1 | Detection-aware | No-gesture recall | Fit s | File MB | 1-hand median ms |
|---|---|---|---|---|---|---|---|---|
| knn_euc_k3_unif | 0.9627 | 0.9594 | 0.9594 | 0.8147 | 0.9958 | 0.0 | 9.04 | 4.9 |
| knn_euc_k3_dist | 0.9627 | 0.9594 | 0.9593 | 0.8147 | 0.9958 | 0.1 | 9.04 | 5.8 |
| knn_euc_k5_unif | 0.9627 | 0.9596 | 0.9594 | 0.8147 | 0.9944 | 0.1 | 9.04 | 6.1 |
| knn_euc_k5_dist | 0.9629 | 0.9598 | 0.9596 | 0.8149 | 0.9944 | 0.1 | 9.04 | 7.6 |
| knn_euc_k7_unif | 0.9623 | 0.9592 | 0.9592 | 0.8144 | 0.9944 | 0.1 | 9.04 | 5.2 |
| knn_euc_k7_dist | 0.9625 | 0.9594 | 0.9595 | 0.8145 | 0.9944 | 0.1 | 9.04 | 6.6 |
| knn_euc_k9_unif | 0.9625 | 0.9595 | 0.9595 | 0.8145 | 0.9930 | 0.1 | 9.04 | 4.5 |
| knn_euc_k9_dist | 0.9627 | 0.9597 | 0.9597 | 0.8147 | 0.9930 | 0.1 | 9.04 | 4.5 |
| knn_euc_k11_unif | 0.9603 | 0.9571 | 0.9570 | 0.8126 | 0.9930 | 0.1 | 9.04 | 4.5 |
| knn_euc_k11_dist | 0.9607 | 0.9575 | 0.9575 | 0.8130 | 0.9930 | 0.1 | 9.04 | 4.9 |
| knn_man_k3_unif | 0.9605 | 0.9571 | 0.9569 | 0.8128 | 0.9944 | 0.1 | 9.04 | 4.8 |
| knn_man_k3_dist | 0.9607 | 0.9573 | 0.9572 | 0.8130 | 0.9944 | 0.1 | 9.04 | 2.8 |
| knn_man_k5_unif | 0.9613 | 0.9581 | 0.9579 | 0.8135 | 0.9930 | 0.1 | 9.04 | 4.9 |
| knn_man_k5_dist | 0.9611 | 0.9579 | 0.9578 | 0.8133 | 0.9930 | 0.1 | 9.04 | 3.1 |
| knn_man_k7_unif | 0.9621 | 0.9589 | 0.9588 | 0.8142 | 0.9944 | 0.1 | 9.04 | 4.8 |
| knn_man_k7_dist | 0.9621 | 0.9589 | 0.9589 | 0.8142 | 0.9944 | 0.0 | 9.04 | 2.8 |
| knn_man_k9_unif | 0.9611 | 0.9578 | 0.9578 | 0.8133 | 0.9944 | 0.1 | 9.04 | 4.5 |
| knn_man_k9_dist | 0.9617 | 0.9584 | 0.9584 | 0.8138 | 0.9944 | 0.1 | 9.04 | 3.0 |
| knn_man_k11_unif | 0.9597 | 0.9564 | 0.9563 | 0.8121 | 0.9930 | 0.1 | 9.04 | 4.4 |
| knn_man_k11_dist | 0.9605 | 0.9573 | 0.9572 | 0.8128 | 0.9930 | 0.1 | 9.04 | 3.1 |

Fit seconds and single-call latency in this grid are from a loaded, throttled laptop and one
sequential timing loop, so they are **noisy** (for example identical-cost RBF models range 5–38 ms).
Use the interleaved benchmark in section 4 for any latency claim. Per-class F1, confusion matrices
and similar-gesture pair counts of every candidate are in `grid_f1.csv` and `grid_cache.json`.

Reading the table:
* Linear SVM already reaches 0.975 accuracy; the extra RBF flexibility adds about +0.4 points
  (best RBF 0.9789). Training accuracy of the best RBF is 0.995, so it is not memorising.
* **The best SVM sits on the edge of the grid** (C=100, the largest tried). A larger C might do
  slightly better; it was not explored to respect the bounded budget.
* KNN is best at roughly K=5–9 with Euclidean distance (0.9629 accuracy), but all 20 KNN variants
  lie in a narrow 0.960–0.963 band; K, weighting and metric hardly matter. The brief's K range
  was kept, with `knn_man_k3_dist` saved because the pre-declared rule (within 0.003 macro F1 of the
  best, then lowest latency) chose it; that tie-break used a noisy timer, so a Euclidean K=9
  model (macro F1 0.9597, +0.0025) would be equally defensible.
* No hyperparameter was tuned on the sealed test set. Choosing among 33 candidates on validation
  gives a small optimistic bias for the winners.

## 3. Comparison with E8 (validation, same rows, same inputs)

| Measure | E8 (Random Forest) | Best SVM | Best KNN |
|---|---|---|---|
| Validation accuracy | 0.9747 | 0.9753 | 0.9607 |
| Balanced accuracy | 0.9726 | 0.9728 | 0.9573 |
| Macro precision | 0.9727 | 0.9742 | 0.9578 |
| Macro recall | 0.9726 | 0.9728 | 0.9573 |
| Macro F1 | 0.9725 | 0.9734 | 0.9572 |
| Detection-aware accuracy | 0.8248 | 0.8253 | 0.8130 |
| No-gesture recall | 0.9944 | 0.9986 | 0.9944 |
| Weakest class F1 | 0.9451 | 0.9460 | 0.9055 |
| Weakest class | three | three | peace |
| False commands from no_gesture | 4 | 1 | 4 |
| Wrong gesture commands (no threshold) | 117 | 110 | 185 |
| One-hand median ms | 8.16 | 4.19 | 2.86 |
| One-hand p95 ms | 11.55 | 5.50 | 3.77 |
| Two-hand median ms | 7.12 | 4.70 | 3.89 |
| Two-hand p95 ms | 9.26 | 6.87 | 5.09 |
| Model file MB | 24.7 | 2.2 | 9.0 |
| Memory added by load+use (MB, fresh process) | 26.1 | 2.6 | 9.5 |
| Training time s (this run) | 16.0 (recorded) | 3.2 | 0.1 |
| Score AUC (correct vs wrong) | 0.9481 | 0.8411 | 0.7891 |
| Mean top score, correct / wrong | 0.962 / 0.591 | 0.971 / 0.819 | 0.983 / 0.764 |
| Rejection threshold | 0.80 (E8, from Task 6) | 0.9 (training out-of-fold) | 0.9 (training out-of-fold) |
| At threshold: coverage | 0.930 | 0.926 | 0.928 |
| At threshold: accepted accuracy | 0.9939 | 0.9877 | 0.9839 |
| At threshold: correct gestures accepted | 0.918 | 0.903 | 0.902 |
| At threshold: wrong gesture commands | 28 | 53 | 73 |
| At threshold: false commands from no_gesture | 0 | 1 | 1 |

Paired group-bootstrap 95 % intervals for the difference from E8 (positive = better than E8):
* Best SVM: accuracy −0.27 to +0.41 points, macro F1 −0.25 to +0.46 points. **Statistically
  indistinguishable from E8.**
* Best KNN: accuracy −1.80 to −1.00 points, macro F1 −1.98 to −1.09 points. **Clearly worse than E8.**

Confusion matrices: `confusion_E8.csv`, `confusion_svm_best.csv`, `confusion_knn_best.csv`;
per-class precision/recall/F1: `per_class_*.csv`; similar-gesture pairs: `pairs_*.csv`.

Visually similar gestures (errors out of the class total, validation): three→four E8 13, SVM 9,
KNN 14; call→like E8 11, SVM 9, KNN 12; two_up↔peace: E8 0 and 2, SVM 0 and 1, **KNN 6 and 16**;
two_up_inverted↔peace_inverted: E8 0 and 2, SVM 0 and 4, **KNN 10 and 16**. KNN confuses the
two-finger gestures most, which is where its distance-based view of the hand is weakest.

Detection-aware accuracy counts images where MediaPipe found no hand as misses; it is capped near
0.83 for every model, so this cap comes from hand detection, not from the classifier.

## 4. Latency, size and memory

Median and p95 come from the Task 6 interleaved method (`run_experiments.latency`): the three
models take turns in each of 10 rounds × 30 calls, on the same validation inputs, in the same process,
including the E8 input transform, scaling and scoring. Classifier time only; MediaPipe is not
included. A single run on a machine under load: treat differences under about 1 ms as noise.
Both challengers are faster than E8 (SVM about 2× in this run, KNN about 3×), well inside the
camera frame budget. KNN time grows with the training-set size and it must store all 23,059
training vectors; the SVM stores only 2,032 support vectors. Memory is the working-set growth
of a fresh process that loads the model and predicts 50 hands.

## 5. Confidence handling (the 0.80 threshold does **not** transfer)

* The forest score is the share of trees that voted for the top class. E8's top score separates right
  from wrong well (AUC 0.948; mean 0.96 when right, 0.59 when wrong).
* **SVM** produces decision values, not probabilities. They were mapped to class scores by a
  multinomial logistic regression fitted on **out-of-fold training predictions** (5 folds,
  `GroupKFold` on the recording group, so a model never scores a group it trained on). Cost: 5 extra fits
  (16 s here) plus a trivial fit; each prediction adds a matrix product (negligible).
  Validation and test data never touched the mapping.
* **KNN** has no learned parameters to calibrate: its score is the (distance-weighted) share of
  the K neighbours that voted for the class. With K=3 it takes only a few values (1, 2/3, 1/3 when unweighted),
  so thresholds are coarse. Training predictions of KNN are meaningless (a row is its own neighbour), so
  the threshold was derived from the same group-aware out-of-fold scores (5 refits, 22 s).
* **Threshold rule** (mirrors Task 6): the highest threshold on the grid {0 … 0.9} that still
  accepts at least 90 % of correct gestures **on training out-of-fold data**. Both models got 0.90, the top of the grid;
  a higher value was not examined. The out-of-fold estimate matched validation closely (accepted
  correct gestures 0.906 vs 0.903 for SVM).
* **Result:** both scores separate worse than E8's (AUC SVM 0.841, KNN 0.789). At comparable coverage (about 93 %), E8 lets
  28 wrong gesture commands through on validation, the SVM 53, the KNN 73. So although the SVM's
  raw accuracy equals E8's, **E8 is still better at knowing when it is wrong**, which is what protects
  a robot. Rejection tables: `rejection_validation_*.csv`, `rejection_train_oof_*.csv`.
  Different calibrators (for example temperature scaling or a margin-based score) were not compared;
  this is a limitation.

## 6. Saved models (private)

`artifacts/models/svm_knn/svm_best_v1.{joblib,json}` (RBF, C=100, gamma=0.003) and
`knn_best_v1.{joblib,json}` (K=3, distance, Manhattan). Each sidecar holds the hyperparameters,
transform and fingerprint, 96 input names, class order, feature schema, dataset and training-partition
fingerprints, split config, rejection threshold and how it was derived, score cost, library versions,
model size and SHA-256. Loading reuses `experiments.load_candidate`: schema, library versions and checksum
are checked before unpickling, nothing is overwritten, and the reloaded model reproduced the
in-memory model's validation probabilities exactly. The application's active model is still E8.

## 7. Plain-language explanations (for the report and viva)

**SVM.** A support vector machine draws the boundary between two gestures so that it sits as far as possible from
the nearest examples of each (the *margin*); only those nearest examples, the *support vectors*, define it. A
*linear* SVM uses a flat boundary. The *RBF* kernel measures similarity as a bump around each support vector, which
allows curved boundaries. **C** says how hard to punish training mistakes (small C: smooth, forgiving; large C: fits
the training data tightly). **gamma** is how far each bump reaches (large: wiggly boundaries, risk of memorising).
With 19 classes, scikit-learn trains one SVM per pair of classes and combines their votes.

**KNN.** To classify a hand, find the K training hands whose 96 numbers are closest and let them vote. There is no
training; all the work is at prediction time and the whole training set is stored. Euclidean distance is the straight
line; Manhattan adds up per-feature differences. Distance weighting lets closer neighbours count more.

**Why scaling matters.** Both methods are built on distances. If one feature spans 0–200 and another 0–1, the large one
dominates. `StandardScaler` rescales every feature to mean 0, spread 1 using the **training** rows only; computing it on all
rows would leak validation information. Random forests only compare one feature at a time, so they do not need scaling.

**How hyperparameters are chosen.** Try a small grid, fit each on training rows, compare on validation rows the model never
trained on, keep the best. The final test set stays sealed so that its result is not influenced by those choices.

**Why latency matters.** The robot reacts to a stream of camera frames. A classifier adding tens of milliseconds delays each
command and, with detection, lowers the frame rate. A KNN becomes slower as the data grows; an SVM's cost depends on its support
vectors; a forest's on its trees.

**Versus Random Forest.** A forest averages many trees that split on one feature at a time, needs no scaling, is robust and its
vote share is a convenient confidence, but the file is large (24.7 MB). SVM gives a compact smooth boundary but no natural confidence;
KNN is simple and transparent but stores the data and is sensitive to the distance definition.

## 8. Recommendation (no model has been replaced)

* **KNN: do not select.** About 1.4 points less accurate, worse on two-finger gestures, weaker rejection.
* **SVM (RBF C=100, gamma=0.003): a credible candidate, not yet a replacement.** Same accuracy as E8 within noise,
  one eleventh the file size, about twice as fast, fewer false commands from `no_gesture` (1 vs 4 unthresholded).
  But its confidence scores let more wrong commands through (53 vs 28 at ~93 % coverage). For a robot this safety
  property currently outweighs the size and speed gains. **Keep E8 active.** If the next task compares models, either
  accept E8, or give the SVM a stricter threshold / better score and re-measure; any switch needs the user's approval
  and the final held-out evaluation, which was not performed.

## 9. Limitations and outstanding issues

* Validation is the only evaluation; no sealed-test result exists, and 33 candidates were compared on it.
* Latency and training times come from one noisy, throttled machine; the benchmark excludes MediaPipe and the browser.
* The best SVM is at the grid edge (C=100); the score threshold grid stops at 0.9; one calibration method was tried.
* KNN K=3 scores are coarse; the KNN tie-break relied on noisy timing.
* Offline validation does not reflect live use (see Task 7).
* **Task 7 items still outstanding** (not invented, not done by me): your physical guided test of the Testing Lab; your decision on the
  gesture re-arm change (a held gesture can re-fire after about five frames without an accepted command); speed
  re-measurement on an idle, plugged-in machine; no live accuracy exists; supervisor or university approval before
  any participant study; manual screen-reader and keyboard testing. Task 7 and Task 8 files are uncommitted.
