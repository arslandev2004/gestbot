# Protocol deviations for the Task 15 run (recorded 2026-12-18 BEFORE any model was fitted)

Approved by the researcher in the Task 15 approval message. Reference: `docs/dynamic_training_protocol.md`, `configs/dynamic_models.json`, schedule `configs/dynamic_schedule_reduced6.json`, scope `configs/dynamic_models_scope27.json`.

| # | Preregistered | Run instead | Reason |
|---|---|---|---|
| D1 | 28 labels (0 = background, 1..27) | 27 labels; the 544 unverified candidates are scored only | the candidates are unverified and must not be supervised background; the original plan hash and the frozen manifest are unchanged |
| D2 | 4 conditions x 3 models = 12 cells | conditions A and B only = 6 cells; C and D deferred and reported as not run | full nested schedule measured at about 5.7 h serial (about 3.9 h wall), the delivery window is 90 minutes |
| D3 | Random Forest with inner search over 4 settings | Random Forest fixed at 300 trees, balanced class weights, default depth, `min_samples_leaf` 1; no inner search | 78% of the time was Random Forest search |
| D4 | R2 defined over background windows labelled class 0 | R2 = share of unverified candidate windows whose maximum class probability reaches the threshold | consequence of D1; a candidate-based result is not proof of real-world background rejection |
| D5 | SVM/MLP inner selection scored with the probability model | inner selection scores `predict()` (SVC `probability=False`); outer and final models use `probability=True` | the Platt calibration is 5x cost and does not change which setting is chosen in expectation |
| D6 | threshold qualifies when both ceilings are met | additionally requires at least one accepted gesture prediction | otherwise a threshold above every score would satisfy both ceilings vacuously |

Unchanged: participant-separated nested evaluation (outer 13 folds, inner 4), seed 42, robust clip + standard scaling fitted inside every training fold only, metrics, 5% ceilings, one validation look, sealed test untouched, no integration.
