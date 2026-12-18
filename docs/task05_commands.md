# Task 05: commands to run after the extraction finishes

Run from the project folder. Check first that the extraction window shows `1701/1701` and has exited.

```powershell
$env:PYTHONPATH = "src"

# 1. every output present and consistent? (opens development files; sealed-test files are only listed by name)
.venv\Scripts\python.exe scripts\analyze_dynamic.py verify --deep      # exit 0 = complete, 2 = not

# 2. train and validation datasets, 27 gestures plus no_gesture (class 0)
.venv\Scripts\python.exe scripts\analyze_dynamic.py build              # refuses to overwrite

# 3. movement thresholds chosen on train, reported on validation
.venv\Scripts\python.exe scripts\analyze_dynamic.py thresholds

# or all three, stopping at the first problem
.venv\Scripts\python.exe scripts\analyze_dynamic.py all

# threshold/class reports are never replaced silently; add --overwrite-reports to replace earlier ones

# tests
.venv\Scripts\python.exe -m pytest tests\test_movement.py tests\test_dynamic.py -q
```

`complete` now also needs `run.json` (written when the extraction ends), a ledger row for every output, an empty `tmp/` and, with `--deep`, every development feature file recomputed for every 20th video. Datasets are built in `datasets.building` and moved into place only when complete.

`--root pilot --allow-partial` runs the same steps on the 54 pilot videos (already done once; delete `data/processed/dynamic/pilot/datasets` before building again).

Outputs, none in Git:

| Path | Content |
|---|---|
| `artifacts/results/dynamic_movement/all/verification.json` | counts, missing files, problems, split, per-subset counts |
| `.../distribution.csv`, `detection_stats.json` | class x subset counts; detection statistics (train and validation only) |
| `.../threshold_grid.csv`, `threshold_selection.json` | all 56 settings; the chosen one and its train and validation metrics |
| `.../class_speed.csv`, `class_movement.csv` | wrist speed and displacement, and movement detection and coverage, per class |
| `data/processed/dynamic/all/datasets/{train,validation}.npz`, `*_manifest.csv`, `dataset.json` | X (n, 32, 104), y (0 = no_gesture, 1..27 = dataset class numbers), participant, take, key, window frames; manifest with speed statistics; SHA-256 |

Expected runtime: verify seconds, build and thresholds a few minutes (not measured on the full set).
