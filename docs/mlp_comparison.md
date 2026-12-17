# Task 03: MLP classifier and four-model comparison (2026-12-16)

Status: finished. All figures are **validation** figures; the sealed test set was not opened. The application still uses Random Forest E8 (`random_forest_exp_e8_v1`). The E8, SVM and KNN model files are unchanged (checksums compared before and after).

## 1. What the four models share

Verified from the saved metadata before comparing:

| Item | Value (same for all four) |
|---|---|
| Rows | 23,059 training, 4,937 validation hands (HaGRID, detected by MediaPipe) |
| Split | frozen group split, seed 42; no participant group in both (5,487 and 1,109 groups) |
| Inputs | E8 transform: left hands mirrored, 63 coordinates + 33 geometry features = 96 |
| Classes | 19 |

They differ in scaling and in how hyperparameters were chosen:

| Model | Scaling | Hyperparameters chosen by | Candidates | Score used for rejection |
|---|---|---|---|---|
| Random Forest E8 | none needed | validation (E1–E8) | 8 | share of trees |
| SVM (RBF, C=100, gamma=0.003) | StandardScaler | validation | 13 (33 with KNN) | logistic mapping of decision values |
| KNN (K=3, distance, Manhattan) | StandardScaler | validation | 20 | neighbour vote share |
| MLP | StandardScaler | **cross-validation inside training** | 12 | softmax output |

Because E8, SVM and KNN were chosen on the validation rows that also score them, their figures are slightly optimistic. The MLP's validation rows played no part in its selection.

## 2. MLP

```
96 inputs -> StandardScaler -> Dense 128, ReLU -> Dense 19, softmax
```

14,867 weights. scikit-learn 1.9.1 `MLPClassifier`; no new dependency. Code: [`mlp.py`](../src/gesturecontrol/models/mlp.py), settings: [`mlp.json`](../configs/mlp.json).

| Setting | Value |
|---|---|
| Optimiser | Adam, learning rate 0.001, batch 256 |
| L2 penalty (alpha) | 0.0001 |
| Seed | 42 |
| Early stopping | 10% of training **groups** held out; stop after 10 epochs without a log-loss gain of 0.0001; at most 200 |
| Final fit | from the start, on all training rows, for the best epoch count (20) |
| Rejection threshold | 0.90 |

scikit-learn's own `early_stopping` was not used: it holds out random rows, so one participant would be on both sides.

**Selection.** Grid: hidden layers (128), (256), (128, 64), (256, 128) × alpha 0.0001, 0.001, 0.01. Each candidate was scored with 5 group folds of the training rows, with early stopping inside each fold. Rule, set before the run: highest macro F1; within 0.003 of it, the smallest network. All 12 candidates fell between 0.9745 and 0.9763, so the choice of architecture hardly matters. Cross-validated accuracy of the chosen one: 0.9778.

**Threshold.** Same rule as SVM and KNN: the highest value on the grid {0 … 0.9} that still accepts 90% of correct gestures, measured on out-of-fold training scores. It reached the top of the grid; higher values were not examined.

## 3. Results (validation)

| Measure | E8 | SVM | KNN | MLP |
|---|---|---|---|---|
| Accuracy | 0.9747 | 0.9753 | 0.9607 | 0.9755 |
| Balanced accuracy | 0.9726 | 0.9728 | 0.9573 | 0.9734 |
| Macro precision | 0.9727 | 0.9742 | 0.9578 | 0.9733 |
| Macro recall | 0.9726 | 0.9728 | 0.9573 | 0.9734 |
| Macro F1 | 0.9725 | 0.9734 | 0.9572 | 0.9733 |
| Detection-aware accuracy | 0.8248 | 0.8253 | 0.8130 | 0.8255 |
| `no_gesture` recall | 0.9944 | 0.9986 | 0.9944 | 0.9958 |
| Weakest class F1 | 0.945 (`three`) | 0.946 (`three`) | 0.905 (`peace`) | 0.948 (`three`) |
| Wrong gesture commands, no threshold | 117 | 110 | 185 | 115 |
| Score AUC, correct against wrong | 0.948 | 0.841 | 0.789 | 0.949 |

Detection-aware accuracy counts images where MediaPipe found no hand as misses, which caps every model near 0.83.

Paired group-bootstrap 95% intervals for the difference from E8, in percentage points:

| | Accuracy | Macro F1 |
|---|---|---|
| SVM | −0.27 to +0.41 | −0.25 to +0.46 |
| KNN | −1.80 to −1.00 | −1.98 to −1.09 |
| MLP | −0.26 to +0.41 | −0.29 to +0.43 |

**SVM and MLP cannot be told apart from E8 on accuracy. KNN is worse.**

### With rejection

| | E8 | SVM | KNN | MLP |
|---|---|---|---|---|
| Threshold | 0.80 | 0.90 | 0.90 | 0.90 |
| Coverage | 0.930 | 0.926 | 0.928 | 0.947 |
| Correct gestures accepted | 0.918 | 0.903 | 0.902 | 0.933 |
| Wrong gesture commands | 28 | 53 | 73 | 29 |
| False commands from `no_gesture` | 0 | 1 | 1 | 0 |
| **At E8's coverage (0.930):** wrong gesture commands | 28 | 53 | 74 | 24 |

Unlike the SVM and KNN, the MLP knows when it is wrong about as well as E8 does. The 24 against 28 difference is small and has no confidence interval; do not read it as a proven gain. The equal-coverage row picks each cut from validation scores, so it describes the models and is not a usable threshold.

### Cost

| | E8 | SVM | KNN | MLP |
|---|---|---|---|---|
| Fit time, s (median of 3, one thread) | 20.8 | 1.8 | 0.04 | 6.4 |
| One hand, median / p95 ms | 7.4 / 11.7 | 4.5 / 8.0 | 3.9 / 6.5 | 1.0 / 2.3 |
| Two hands, median / p95 ms | 7.6 / 12.0 | 4.8 / 8.3 | 6.4 / 9.4 | 1.1 / 2.3 |
| Model file, MB | 24.7 | 2.2 | 9.0 | 0.25 |
| Memory added by load and use, MB | 26.1 | 2.8 | 9.9 | 0.9 |

* **The MLP is not faster than the deployed E8.** The application calls the trees directly, and that path measured 1.0 ms (p95 2.1) for one hand. The 7.4 ms above is E8 through the general scikit-learn interface.
* MLP fit time includes the early-stopping run and the refit. SVM and KNN exclude their out-of-fold score fits. None includes the hyperparameter search.
* Latency is classifier time only (not MediaPipe), on a laptop running well below its rated clock. Treat differences under about 1 ms as noise.

### Per gesture

MLP F1 ranges from 0.948 (`three`) to 0.996 (`no_gesture`). Against E8 it is better on `like` (98.0 against 96.2) and `call` (97.4 against 96.5), and worse on `fist` (97.8 against 98.5) and `peace_inverted` (97.5 against 98.3). Main MLP confusions: `three` as `four` 10 (E8 13), `call` as `like` 7 (E8 11), `peace_inverted` as `two_up_inverted` 6 (E8 2).

Full tables and figures are written to `artifacts/results/mlp/` (private, not in Git): `confusion_*.csv`, `per_class_*.csv`, `pairs_*.csv`, `confusion_matrices.png`, `per_class_f1.png`, `comparison.json`, `search.json`.

### Seed sensitivity

The chosen network was retrained with four other seeds. Reported only; none was used for selection, and the saved model is seed 42.

| Seed | 42 | 7 | 13 | 99 | 2024 |
|---|---|---|---|---|---|
| Accuracy | 0.9755 | 0.9753 | 0.9769 | 0.9761 | 0.9779 |
| Macro F1 | 0.9733 | 0.9733 | 0.9750 | 0.9738 | 0.9759 |

The seed alone moves accuracy by 0.26 points, more than the gap between the MLP, SVM and E8.

## 4. Recommendation

**Keep E8 active.** The MLP is the strongest alternative: equal accuracy, comparable rejection, and a file about 100 times smaller. It gives no proven accuracy or speed benefit in the application, so there is no reason to switch before a final held-out evaluation and live testing.

## 5. Using the model

The saved file is `artifacts/models/mlp/mlp_best_v1.joblib` with a metadata sidecar. It loads through the same interface as the other candidates, which checks the feature schema, library version and checksum first:

```python
candidate = experiments.load_candidate(folder, "mlp_best_v1", current_feature_metadata)
scores = candidate.predict_proba(X63, handedness)
```

The **live application cannot run it as it stands**: `recognizer.py` is written for the forest's trees. Deploying any non-forest model needs a change there and approval.

## 6. Reproduce

Needs the private processed data in `data/processed/` and the saved E8, SVM and KNN models. From the repository root, in PowerShell:

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe scripts\train_mlp.py       # search, train, save once (about 10 minutes)
.venv\Scripts\python.exe scripts\compare_models.py  # four-model comparison (a few minutes)
.venv\Scripts\python.exe -m pytest tests\test_mlp.py
```

A second run of `train_mlp.py` does not overwrite the model; it retrains and checks that the scores are identical. That second full run has not been done. `compare_models.py` did retrain the chosen network with seed 42 and matched the saved model exactly. Scikit-learn may warn that probabilities "do not sum to one" during the search; this is 32-bit rounding.

## 7. Limitations

* No sealed-test result and no live accuracy exist for any model.
* The validation set has now served several rounds of model choice. A further round should not be judged on it alone.
* HaGRID photographs differ from webcam use; 23,059 training hands come from one dataset.
* The grid is small: fixed learning rate and batch size, no dropout or batch normalisation (not offered by this estimator).
* The MLP threshold is at the grid edge, and its scores were not otherwise calibrated.
* Latency and fit times come from one noisy machine.
