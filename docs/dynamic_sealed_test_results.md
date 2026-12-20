# Final held-out (sealed-test) evaluation: dyn-v1 + RBF SVM (single evaluation, 2026-12-18)

**Protocol.** Authorized in Task 16 Part A. Before any sealed content was opened: frozen manifest verified identical (`70a19ea5...`), model sha256 `1741c781216c65b8...` equal to its contract, feature contract (dyn-v1, 32 x 104, names hash `ac189dea28b5830c`, schema hash `832f312a7c53bb0d`) verified, parameters (C=10, gamma scale) and threshold (stored value 0.647685; the authorization quotes 0.6477) checked, protocol file and one-time marker written (`run_reduced6/sealed_test/protocol.json`, `evaluation.lock`). Inputs: only the 324 files `features/sealed_test/*.npz` (stored dyn-v1 sequences); landmark files were never opened; each feature file was read twice (bytes for the checksum, then loaded), so the audit hook counted 648 opens, all feature files. Nothing was retrained, tuned or selected on these results. A second run is refused by the marker. Before the real run the identical code path was smoke-tested on the validation features (in-sample for this model, so its score means nothing); the first real attempt stopped on my own output-folder guard before any sealed file was read or any marker written.

## Results: 324 videos, 4 sealed participants (7, 11, 15, 20)
| Metric | Value |
|---|---|
| Accuracy | **0.9846** (319 of 324) |
| Macro F1 | **0.9847** |
| Balanced accuracy | 0.9846 |
| Confidence-threshold coverage (accepted at 0.6477) | **71.6%** (232 accepted, 92 rejected) |
| Error rate among accepted predictions | **0 of 232 (0.0%)** |
| Correct predictions that were rejected | 87 |
| Inference latency per window (single-sample predict_proba) | mean 6.8 ms, p95 10.4 ms |

**Participant level:** 7: accuracy 1.000, coverage 0.79; 11: 0.963, 0.64; 15: 0.975, 0.75; 20: 1.000, 0.68 (error among accepted 0 for all).

**Errors (5, all below the threshold, so all would be rejected):** c06_u11_t3 (6 to 20, confidence 0.38), c08_u15_t1 (8 to 21, 0.26), c16_u11_t1 (16 to 17, 0.22), c20_u11_t2 (20 to 17, 0.22), c20_u15_t3 (20 to 17, 0.21). Per-class values below 1.0: class_06 recall 0.917; class_08 recall 0.917; class_16 recall 0.917; class_17 precision 0.800; class_20 precision 0.909 and recall 0.833; class_21 precision 0.923. All other classes: precision and recall 1.0. Full per-class table, confusion matrix and predictions: `run_reduced6/sealed_test/{results.json, confusion.csv, predictions.npz}`.

## Interpretation and limits
* Consistent with cross-validation (0.964) and validation (0.960); the sealed score is higher, within what four participants of 81 videos each can produce (no interval is claimed).
* **The windows are the authors' annotated gesture spans.** The model was not tested on windows cut by the movement detector, which is weak, so live accuracy will be lower. Coverage 72% means about 28% of correct gestures would be rejected and need repeating.
* Zero errors among accepted predictions are on 232 windows from 4 people; it is not a guarantee.
* **No claim is made about rejecting real background**: no background data were part of this evaluation; the earlier candidate-based rates were unverified.
* The model was fitted on train + validation (17 participants) only; class names are unverified (`class_NN`).
