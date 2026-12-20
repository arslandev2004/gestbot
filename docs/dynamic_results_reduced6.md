# Reduced six-cell experiment: results (2026-12-18)

Schedule `reduced6-v1`, scope `27-class-v1`, deviations D1 to D6 in `docs/dynamic_deviations_task15.md`. Conditions A (dyn-v1, 104 columns) and B (dyn-v2, 144 columns) x Random Forest (fixed: 300 trees, balanced, default depth), SVM, MLP. C and D were **not run** (deferred). Nothing here touches the sealed test. All numbers come from `artifacts/results/dynamic_experiment/run_reduced6/` (ignored by Git).

## Cross-validation (13 training participants, leave-one-participant-out; SVM/MLP settings from inner GroupKFold(4))
| Cell | Mean participant macro F1 (bootstrap SE) | Pooled accuracy | Balanced acc. | Latency per sample (ms) | Mean fit (s) |
|---|---|---|---|---|---|
| A RF | 0.961 (0.009) | 0.963 | 0.963 | 113.6 | 48.3 |
| B RF | 0.966 (0.008) | 0.968 | 0.968 | 99.9 | 56.4 |
| A SVM | 0.964 (0.010) | 0.969 | 0.969 | 12.0 | 23.9 |
| B SVM | 0.956 (0.010) | 0.961 | 0.961 | 17.1 | 57.8 |
| A MLP | 0.935 (0.009) | 0.943 | 0.943 | 4.3 | 13.1 |
| B MLP | 0.943 (0.011) | 0.950 | 0.950 | 4.5 | 17.9 |

**Paired B minus A (macro F1, participant bootstrap, 13 participants):** RF +0.006 (95% interval -0.001 to +0.014); SVM -0.007 (-0.019 to +0.004); MLP +0.008 (-0.009 to +0.024). **No interval excludes zero: no difference between dyn-v1 and dyn-v2 was detected.**

**Preregistered selection rule:** best mean = B RF (0.966, SE 0.008); eligible within one SE: A RF, B RF, A SVM; fewer columns (A, 104) then lower latency picks **A SVM**. It was chosen by the rule (parsimony), not because dyn-v1 beat dyn-v2.

## Thresholds (R2 then R3, ceilings 0.05 and 0.05, from training out-of-fold predictions; 446 unverified candidates)
| Cell | Threshold | Coverage | Wrong-command rate | Candidate false activation |
|---|---|---|---|---|
| A RF | 0.767 | 0.651 | 0.001 | 0.040 |
| B RF | 0.747 | 0.685 | 0.003 | 0.049 |
| A SVM | 0.648 | 0.665 | 0.011 | 0.049 |
| B SVM | 0.745 | 0.452 | 0.002 | 0.049 |
| A MLP | 1.000 | 0.293 | 0.003 | 0.047 |
| B MLP | 1.000 | 0.258 | 0.000 | 0.049 |

All six qualified on training data. The candidate ceiling is what limits coverage: the selected A SVM accepts 66.5% of correct-looking gesture windows. MLP probabilities are over-confident (threshold about 1.0, coverage under 30%).

## Validation (4 participants, one comparison, fitted on the 13 training participants)
| Cell | Macro F1 | Accuracy | Balanced acc. | Coverage at threshold | Wrong-command rate | Candidate false activation (98) | Fit (s) | Latency (ms) |
|---|---|---|---|---|---|---|---|---|
| A RF | 0.960 | 0.960 | 0.960 | 0.679 | 0.000 | **0.061** | 63 | 113.0 |
| B RF | 0.957 | 0.957 | 0.957 | 0.694 | 0.000 | 0.020 | 76 | 129.1 |
| **A SVM** | **0.960** | 0.960 | 0.960 | 0.654 | 0.009 | 0.031 | 21 | 11.3 |
| B SVM | 0.966 | 0.966 | 0.966 | 0.549 | 0.000 | 0.041 | 46 | 18.5 |
| A MLP | 0.924 | 0.923 | 0.923 | 0.105 | 0.029 | 0.010 | 8 | 3.3 |
| B MLP | 0.944 | 0.944 | 0.944 | 0.262 | 0.024 | **0.051** | 8 | 2.9 |

Failures of the 5% candidate ceiling on validation: **A RF (0.061) and B MLP (0.051)**; the selected A SVM is at 0.031. Wrong-command rates stay under 5% in all cells. With four validation participants and 98 candidates these are descriptive and noisy. Candidate rates are **not proof of real-world background rejection** (the candidates are unverified; some may contain gestures).

## Selected model
`run_reduced6/models/final_A_svm.joblib` (+ `.contract.json`): dyn-v1 features (104 columns x 32 steps, flattened), robust clipping + standard scaling + RBF SVM (C=10, gamma scale, probabilities), classes 1..27, accept when the maximum class probability is at least **0.6477**, otherwise reject. Fitted on train + validation (17 participants, gesture windows only, 1,377 videos), frozen configuration, no re-tuning; sha256 `1741c781216c65b8...`, 22 MB. Cross-validated macro F1 0.964, validation macro F1 0.960. **The final model itself has no held-out evaluation** (all development data were used); the sealed test has not been opened. Also saved: the six train-only validation models and contracts (`validation_*.joblib`).

## Limits to state with any claim
Per-participant macro F1 uses 81 windows (3 per class), so single-participant values are coarse. dyn-v2 did not show a measurable advantage. C and D (ablations) were not run. Class names are unverified (`class_NN`); latency of RF is over 100 ms per window. The numbers were obtained under the reduced schedule, not the full preregistered one.

## Integration requirements (not done; needs your approval)
1. **Runs in the existing router**: dyn-v1 sequences are already produced by `Sequence.features`; wrap `est.predict_proba` with `ScoringClassifier(scorer, classes=1..27, threshold=0.6477)`. dyn-v2 models cannot be used until the buffer and router change.
2. Loading needs the same scikit-learn (1.9.1) and the module `gesturecontrol.dynamic_v2.training` importable (the pickle references `ClipScale`); the model should be loaded by a small loader that checks the contract with `experiment.check_model_compatible`.
3. **No robot commands**: no class has a verified name or approved mapping (`configs/dynamic_commands.json` is empty), so integration today can only be a **shadow mode** that shows or logs predictions.
4. Latency about 11 to 12 ms per window plus about 12 ms feature building: acceptable per completed movement.
5. STOP must stay instant and unaffected; the movement gate stays advisory (weak, AUC 0.51 to 0.57); E8 and the command engine unchanged.
6. Remaining before any claim of final accuracy: the one-time sealed-test evaluation (separate authorization).
