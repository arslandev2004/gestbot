# Task 15: benchmark and a reduced schedule for approval (2026-12-18; nothing trained)

## Preflight (evidence: `artifacts/results/dynamic_experiment/preflight.json`)
Plan hash `015fc02bee7243a3` equal in code, preregistration and the scope addendum; freeze verification identical (manifest `70a19ea5...`); training participants {1,2,3,4,6,9,10,12,14,16,17,18,19} equal the frozen split, none from validation or test; 8 logical CPUs, 16.8 GB RAM (7.0 GB free), 34.5 GB disk free; HEAD `b4dc72e`, no tracked changes; threads limited to 1 per process.

## Scope versioning (done before any fitting)
`configs/dynamic_models_scope27.json` ("27-class-v1"): labels 1..27, the 544 candidates are scored only and never fitted. The original plan (labels 0..27) and the frozen manifest are unchanged; each run's `run_plan_hash` combines the original plan hash, the scope version and the schedule.

## Benchmark (training participants only; fits discarded)
Inner-fold-sized fits (729 rows) and an outer-sized probability refit (972 rows), measured on A (3,328 inputs) and B (4,608); C and D scaled by width.

| Cell | RF (4 combos, s) | SVM (2 combos, s) | MLP (2 combos, s) | refit with probabilities (s) |
|---|---|---|---|---|
| A dyn-v1 | 9.5 to 11.6 | 0.8 | 4.4 to 5.8 | RF 20.1, SVM 11.1, MLP 9.0 |
| B dyn-v2 | 22.3 to 28.9 | 2.7 to 3.6 | 5.9 to 6.2 | RF 30.2, SVM 20.5, MLP 7.3 |

Full nested schedule (13 outer folds x 4 inner folds x full grids, 12 cells): **5.7 hours serial**; 78% of it is Random Forest (B and D about 92 minutes each, A and C about 42). With 3 worker processes the measured speed-up is only **1.45x** (a lower bound that includes process start-up), so the wall time is about **3.9 hours** (2.8 hours if the speed-up were 2x). **It does not fit in 90 minutes.** (`benchmark.json` carries a wrongly labelled "parallel_efficiency"; the corrected figures are in `estimate_corrected.json`.) Memory use was modest (about 1.3 GB drop in free RAM with three workers).

## Proposed reduced schedule (needs your approval; each change is a documented deviation from the preregistration)
**Option 1 (recommended): A and B first, all three algorithms, full participant separation.**
* Outer: leave-one-participant-out over all 13 training participants (unchanged). Inner: GroupKFold(4) by participant (unchanged) for **SVM and MLP**.
* **Random Forest: no inner search**; fixed at the preregistered base setting (300 trees, `class_weight` balanced, default depth and leaf size). This removes 16 of 17 fits per RF outer fold, which is where the time goes.
* Conditions A and B in phase 1 (6 cells): about **48 minutes serial, about 33 minutes wall** at the measured speed-up. Phase 2, conditions C and D with the same rules, would add about the same (together about 66 minutes wall).
* After phase 1: the threshold from training out-of-fold predictions (R2 then R3, ceilings 0.05 and 0.05), the single validation look on the evaluated cells, a final refit of the chosen cell on train + validation, and the report: about 15 more minutes. If C and D do not fit in the delivery window, they are reported as **not run**, not dropped silently.

**Option 2:** all 12 cells with the same RF rule: about 66 minutes wall for the cross-validation alone, leaving too little margin for the validation look, refit and report. Not recommended.

Not changed in either option: participant separation, the 27-class scope, the metrics, the 5% ceilings, scoring candidates separately and not describing them as confirmed background, no sealed-test access, one validation look only.

## What "a model integrated today" requires (before you decide)
1. A trained model needs the cross-validation, the threshold, one validation look and a final refit; a sealed-test evaluation is a separate, one-time step and has not been approved here.
2. **dyn-v1 (condition A) could run in the existing router** through `ScoringClassifier`; **dyn-v2 cannot** until the sequence buffer and router are changed (`docs/dyn_v2_realtime_requirements.md`).
3. **No class has a verified name or robot-command mapping**, so even an integrated model would trigger no robot command; at most it could display or log predictions ("shadow mode"). Real commands need the class names (paper still unread) and your approved mapping.
4. Integration is a separate approval; none is made by this task.

## State
Written: `training.py` (data loading, models, inner selection, outer unit, threshold rule), `scripts/run_dyn_experiment.py` (preflight and benchmark stages only), the scope addendum. **Not yet written:** the checkpointed cross-validation stage, the validation stage with its one-look lock, and tests for `training.py`; these are written after approval (about 10 minutes) and the first run starts immediately after.
