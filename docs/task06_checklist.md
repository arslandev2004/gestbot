# Task 06: implementation and documentation checklist

Status values: **Pending**, **Blocked** (waits for something named), **Done** (only with evidence). Nothing below is trained or run. Sections 0 and 1 are the gate: **no model is trained until every item in section 1 is Done.**

## 0. Approved decisions (recorded 2026-12-18)

| # | Decision |
|---|---|
| 1 | Metrics: macro F1, accuracy, balanced accuracy, per-class precision and recall, confusion matrix, inference latency, false command activation rate. **No numeric acceptance targets are invented before the training results are reviewed.** |
| 2 | Strategy: grouped cross-validation on training participants; validation participants for independent model and threshold checks; freeze model configuration and threshold; **retrain the selected final model on train + validation participants**; open the sealed test participants **once**. |
| 3 | Models: Random Forest, SVM, MLP first. No LSTM, GRU or other temporal neural network now; more models only after the baselines are complete. |
| 4 | Classes stay `class_01` to `class_27` (plus `no_gesture`). Descriptive names only if authoritative dataset documentation gives them. No invented robot command mappings. |
| 5 | STOP stays instant and is never suppressed because of movement ([stop_safety_policy.md](stop_safety_policy.md)). |

**Class names, checked today:** the dataset's own `Info.docx` and `stats_gestures.xlsx` (both in `data/raw/dhg/`) give class numbers only and name no gesture. The authors' article (ScienceDirect S1389128622000172) is the likely source; it has not been read (earlier access was refused). Until a name is quoted from it with a citation, every class is `class_NN`.

## 1. Gate before any training

| # | Item | Status | Evidence required |
|---|---|---|---|
| G1 | DHG extraction finished (1,701 of 1,701, `run.json` written) | Blocked: extraction running | `videos.csv` row count, `run.json` |
| G2 | `analyze_dynamic.py verify --deep` exits 0 | Blocked by G1 | `verification.json`: complete, no problems |
| G3 | Task 05 corrections reviewed by you | Pending | your approval |
| G4 | `analyze_dynamic.py build` done: `train.npz`, `validation.npz`, manifests | Blocked by G2 | `dataset.json` with sha256 |
| G5 | No-gesture windows are enough and spread over participants (counts per participant, class and subset; pilot expectation about 0.4 to 0.5 windows per video) | Blocked by G4 | table in the freeze report; if not, change `configs/movement.json`, rebuild, say so |
| G6 | `analyze_dynamic.py thresholds` done; movement gate settings chosen on train, validation measured once | Blocked by G4 | `threshold_selection.json` |
| G7 | **Dataset freeze:** one file records the sha256 of both datasets and manifests, the split, `dyn-v1` schema hash, `configs/movement.json` hash, library versions, code revision; the datasets are made read-only and never rebuilt without a new freeze | Pending | `dataset_freeze.json` (script below, F1) |
| G8 | Pre-registration file written and hashed **before** training: representations, model families, search spaces, fold scheme, seeds, metric definitions, threshold rule (candidates), number of allowed validation looks | Pending | `configs/dynamic_models.json` + its hash in the freeze file |
| G9 | Sealed test participants untouched (no file under `sealed_test` opened) | Done so far | audit hook in every script; hashes of the sealed folder taken at freeze time, to prove it was not altered |

## 2. Implementation checklist (code to write, after the gate opens or in parallel as tests only)

Each item is done only with its tests passing. All new code goes in new files; extraction scripts, E8, the command engine and the application are not modified.

| # | Item | New file(s) | Definition of done |
|---|---|---|---|
| F1 | Freeze script: refuses unless `verify` passes; writes `dataset_freeze.json`; marks outputs read-only | `scripts/freeze_dynamic_dataset.py` | test: refuses on an incomplete layout; second run refuses; hashes reproducible |
| F2 | Label scheme: `class_01` to `class_27`, `no_gesture` = 0; a names table that stays **empty unless a citation is recorded** | `src/gesturecontrol/dynamic_models/labels.py` | test: a name without a source is rejected; labels round-trip |
| F3 | Data loading and the two representations (R1 flat 3,328 values; R2 time-summary statistics) | `.../dynamic_models/data.py` | test: shapes, finite, R2 reproducible; loader opens development files only (sealed paths refused) |
| F4 | Grouped cross-validation by participant (13 folds), producing out-of-fold probabilities; scalers and PCA fitted inside folds | `.../dynamic_models/cv.py` | leakage tests: no participant in two sides of any fold; a deliberately leaky variant is caught; shuffled-label control near chance |
| F5 | Model wrappers: Random Forest, SVM (RBF), MLP, reusing the conventions of `models/random_forest.py`, `svm_knn.py`, `mlp.py`; search spaces read from the pre-registration file | `.../dynamic_models/models.py` | test: fits on synthetic data; seeds make runs reproducible; class weights handle the `no_gesture` imbalance |
| F6 | Metrics: macro F1, accuracy, balanced accuracy, per-class precision and recall with support, confusion matrix (counts and row-normalised), cluster bootstrap over **participants**, latency, false command activation rate (section 3) | `.../dynamic_models/metrics.py` | tests with hand-computed small cases; bootstrap resamples participants, not samples |
| F7 | Calibration (temperature scaling and one-vs-rest isotonic or Platt, chosen by out-of-fold NLL) and the risk-coverage curve | `.../dynamic_models/calibration.py` | test: calibrated probabilities sum to 1; fitted on out-of-fold data only |
| F8 | Threshold rule (one global confidence threshold). **No target is invented:** the candidate rules are in the pre-registration file; the rule is picked from the *training* out-of-fold curves after reviewing them and **before** validation is looked at, and the choice is written to a dated decision note | `.../dynamic_models/threshold.py` | test: threshold chosen from out-of-fold training data only; refuses validation data as input |
| F9 | Training driver: grouped CV, tuning, one scoring pass on validation per family (looks counted and stored), selection of the final configuration | `scripts/train_dynamic_baselines.py` | refuses without `dataset_freeze.json` whose hashes match; refuses to touch `sealed_test`; writes a run manifest |
| F10 | **Freeze the model configuration and threshold** (family, hyper-parameters, representation, calibrator, threshold, seeds) and its hash, before any refit | `scripts/freeze_dynamic_model.py` | a refit with different settings is refused |
| F11 | Final refit on train + validation participants with the frozen configuration; **no re-tuning, no new threshold**. Diagnostic only: leave-one-participant-out on the 17 pooled participants, comparing coverage and selective accuracy at the frozen threshold with what was seen earlier. A large shift is reported to you, not corrected silently | `scripts/refit_dynamic_final.py` | the model file, its sha256 and the freeze hash stored together |
| F12 | Final sealed-test evaluation, **once**: needs an explicit confirmation flag, checks the model hash, writes a marker so a second run is refused, then computes every metric of section 3 and reports all of it, good or bad | `scripts/evaluate_dynamic_sealed_test.py` | test with a fake sealed folder: the second run is refused; nothing is computed before the hash check |
| F13 | Plug-in: wrap the final scorer as `ScoringClassifier` for the router; replay `no_gesture` and idle sequences through the router offline to measure false command activation; **no command adapter, no command mapping** | `.../dynamic_models/replay.py` | replay test; STOP tests of [stop_safety_policy.md](stop_safety_policy.md) still pass with the real classifier plugged in |
| F14 | Model asset record with checksum, as for E8 (`docs/model_assets.md`) | docs update | checksum verified at load |
| F15 | Reproducibility: seeds, pinned versions (`requirements.lock.txt`), configuration and data hashes in every run manifest under `artifacts/results/dynamic_models/<run>/` | in F9 to F12 | a rerun gives identical numbers |

## 3. Metric definitions (no targets set)

| Metric | Definition |
|---|---|
| Accuracy, macro F1, balanced accuracy | over the 27 gestures and `no_gesture` (28 classes); also reported over the 27 gestures only |
| Per-class precision and recall | with support; the confusion matrix in counts and row-normalised |
| Inference latency | time of `predict` on one `(32, 104)` sequence on this laptop (i5-1135G7, single process, warm model), median, 95th percentile and maximum over a fixed number of repetitions; also the feature step, and the router's verdict delay (about 0.36 s on the synthetic scene before the classifier) reported separately |
| False command activation rate | (a) window level: share of `no_gesture` windows that end with an **accepted** gesture prediction (the model fired although no gesture happened); (b) system level: accepted dynamic predictions per minute while idle and no-gesture video is replayed through the whole router (movement gate, classifier, threshold); (c) wrong-command rate: accepted but wrong class among gesture windows. No robot command exists because no mapping exists, so "activation" means an accepted prediction event |
| Uncertainty | cluster bootstrap over participants; with 4 validation and 4 test participants the intervals are expected to be wide, and that is reported as it is |

Calibration (NLL, Brier score, ECE, reliability diagram) and coverage vs selective accuracy are reported as supporting evidence, without targets.

## 4. Documentation checklist

| # | Document | Content | Status |
|---|---|---|---|
| D1 | `docs/dynamic_dataset_freeze.md` | what was frozen, hashes, counts per subset, class and participant, no-gesture sufficiency, the movement gate settings | Pending (after G7) |
| D2 | `docs/dynamic_training_protocol.md` | the pre-registration in prose: representations, models, search spaces, folds, metric and threshold rules, the limit on validation looks, the retrain decision and its calibration caveat | Pending (before G8) |
| D3 | `docs/dynamic_results.md` | all results, negative ones included; per-class and per-participant tables; confusion matrix; latency; false command activation; calibration | Pending (after F12) |
| D4 | model card | data, intended use, limits (lab video, 27 numbered classes, right-handed majority, 21 participants, webcam gap), the retrain caveat | Pending |
| D5 | `docs/report_content.md` update | dynamic methodology, evaluation design and results with sources, no invented numbers | Pending |
| D6 | `docs/model_assets.md`, `docs/progress.md`, `README.md` | asset record, status, how to run | Pending |
| D7 | Attribution and privacy | CC BY 4.0 credit to Fronteddu, Porcu, Floris, Atzori and the Zenodo record; no frames or participant images in the report without the licence and ethics check | Pending |
| D8 | Class-name note | which names were quoted from which authoritative page, or "none: classes stay `class_NN`" | Pending (needs the article) |
| D9 | Limitations list | movement gate measures hand movement not gestures; false stops accepted; wrist-still gestures; thresholds from 30 fps lab video not yet checked live | Partly in [movement_detection.md](movement_detection.md) |

## 5. Safety and integrity checklist (applies to every step)

* [ ] STOP stays instant; every script and test that plugs a classifier into the router re-runs the STOP tests.
* [ ] No file under `sealed_test` is opened before F12; the audit hook is installed in every training and analysis script.
* [ ] No model is trained before the section 1 gate is Done; no hyper-parameter or threshold is changed after F10.
* [ ] The number of looks at validation is stored and reported.
* [ ] No class gets a descriptive name or a robot command without a quoted authority and your approval.
* [ ] The dynamic command adapter is not built; nothing reaches the robot from the dynamic path.
* [ ] Extraction scripts and outputs, E8, the command engine and the backend are not modified; datasets and models are never overwritten.
* [ ] Nothing is committed or pushed without your approval; datasets, models and participant data stay out of Git.

## 6. Known risks to watch (from the plan and the Task 05 review)

1. **Retrain after freezing the threshold (decision 2):** the threshold was set for a model fitted on 13 participants and is applied to one fitted on 17. Calibration can shift. F11's diagnostic exists to expose this; it must not turn into re-tuning.
2. **Few participants:** validation and test have 4 participants each, so per-class numbers rest on 12 samples per class; expect wide intervals.
3. **No-gesture windows** may be few, concentrated near the gesture and contain real movement (G5).
4. **Gestures with a still wrist** cannot be gated by movement and rely on the classifier alone.
5. **Domain gap:** the DHG videos are lab recordings; a short live check is needed before any dynamic command is ever enabled (not part of this task).

## 7. Suggested order

G1 to G6 (waiting on the extraction) -> D2 and G8 (pre-registration) -> F1, G7 (freeze) -> F2 to F8 written and tested on synthetic data meanwhile -> F9 (train and tune) -> F10 (freeze model) -> F11 -> F12 -> F13 -> D1, D3 to D9.

F2 to F8 and F13 can be written and tested **now** on synthetic data without breaking the "do not train" rule; say so if you want them started.
