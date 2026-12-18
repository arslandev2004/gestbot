# dyn-v1 / dyn-v2 experiment framework (Task 11; nothing trained, no results)

Code: `src/gesturecontrol/dynamic_v2/{experiment,readiness,reporting}.py`; scripts `scripts/check_dataset_readiness.py`, `scripts/report_dyn_comparison.py`; tests `tests/test_dynamic_v2_experiment.py`. The experiment plan is a single object, `experiment.plan()`, with a hash that every results folder must quote (`artifacts/results/dynamic_readiness/experiment_plan.json` is its snapshot).

## 1. Schema validation (22 automated checks, all pass; plus real-data checks)

| Item | Finding |
|---|---|
| dyn-v1 | 104 unique names: 63 shape, 33 geometry, 6 motion, `detected`, `right_hand`. Published schema agrees with the names. |
| dyn-v2 | 144 unique names in five groups (93/38/3/6/4); order equals the groups concatenated; hash 16 hex characters, changes with content and step count. |
| Hashing | **dyn-v1 has no schema hash, and no stored feature file carries one.** dyn-v1 is not edited; `experiment.v1_schema_hash()` hashes its published schema from outside. A frozen dataset manifest must record the hash for each file set. |
| Missing values | dyn-v1: an undetected step is an all-zero row with `detected` = 0 (checked on 869 stored files: 0 violations, 0 non-finite). dyn-v2: `detected` and `gap_filled` masks, never NaN; `build_sequence` raises rather than emit a non-finite value (0 failures on 869 files). |
| Stored vs recomputed | The stored dyn-v1 sequence equals `segment_features` on the stored landmarks for all 869 finished training videos (0 mismatches). |
| Model compatibility | `Condition.contract()` (schema version, source hash, steps, names hash, width, labels) and `check_model_compatible`: a model trained on one condition is refused by the other three, and a different label set is refused. Models must save this contract with their weights. |

## 2. Experiment design: identical conditions

Conditions (column selections only): **A** dyn-v1 (104), **B** dyn-v2 (144), **C** dyn-v2 without the finger group (106; drops the 33 geometry derivatives and 5 finger speeds, keeps the static posture and the geometry), **D** dyn-v2 without the orientation group (141). Models: Random Forest, SVM (RBF), MLP, with fixed settings and a small search of identical size per cell (`experiment.MODELS`). 12 cells.

Identical across cells: the rows (intersection of rows available for all four conditions), 13-fold leave-one-participant-out over the training participants, seed 42, labels 0..27 (0 = background), class weighting `balanced` and no resampling, inputs = 32 x columns flattened step-major, **duration and detected share not used as inputs**, preprocessing for SVM/MLP = `RobustClipper` then standard scaling fitted on the training fold only, and the metrics of the approved Task 06 list plus background false-activation rate. Validation is for independent checks, then the configuration is frozen; the sealed test is not part of any cell. Planned comparisons: B vs A (primary), B vs C, B vs D, paired by participant with a participant bootstrap. No acceptance target is set before results are seen. A secondary ablation adding duration to all four conditions equally is declared in advance.

Caveat to state in the report: condition C removes derivative features, not posture, and D removes only three columns; neither tests whether finger articulation *information* is needed, only whether the explicit derived columns help. Condition A uses dyn-v1's own stored annotation windows, so it differs from B in windowing details (interpolation, velocity) as well as columns; that is intended (it is what dyn-v2 changes).

## 3. Dataset readiness (`readiness.json`, a snapshot while extraction still runs)

869 finished training files (13 participants), 264 validation and 264 sealed-test files **listed by name only**; no content of validation or test was opened. Findings: 23 of 27 classes present so far (24 to 27 missing: not yet extracted); participants never in two subsets and all in their frozen subset; per-class counts 11 to 39 (ratio 3.55) **reflect extraction progress, not the dataset, which is balanced at 39 per class in the training participants**; segment duration median 0.93 s (0.30 to 3.93 s), 58.5% shorter than 32 frames; mean detected share 0.996, 34 videos with any missing hand, 3 below 0.8; background examples: none exist (`no negative examples exist yet`). Rerun the script after extraction finishes; the checks that must be green before training are in `docs/task06_checklist.md`.

## 4. Reporting

`report_dyn_comparison.py RUN OUT --metric macro_f1` builds the summary table (mean, sd, participant-bootstrap interval per cell), the paired-difference table, a Markdown file, a per-participant plot and a difference plot. It refuses a run whose `run.json` plan hash is not the current plan, refuses missing/empty/ill-formed files, labels cells with no rows as missing (NaN) and never overwrites. Blank CSV templates: `docs/report_templates/dyn_comparison_fold_metrics.csv` and `dyn_comparison_per_class.csv`. The tests feed it invented numbers inside `tests/` only to check the plumbing; no result file exists.

## 5. Outstanding blockers

1. Extraction not finished (classes 24 to 27 missing; sealed-test and validation unread).
2. Authoritative class names unverified.
3. No negative examples; recording protocol needs approval and consent.
4. Movement-detector thresholds and activity thresholds untuned; Task 05 verification not done.
5. No schema hash stored with feature files; the frozen manifest must add it.
6. No training/evaluation runner yet (deliberately); it must write `run.json` with the plan hash, the contract per model and `fold_metrics.csv`.
7. dyn-v2 feature files for all videos are not generated yet (build on demand from landmarks, or add a generation script after extraction).
