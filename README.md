# Gestro

Control a virtual robot with hand gestures, using your laptop webcam. Academic graduation project.

```
Webcam -> MediaPipe (21 hand points) -> Random Forest -> gesture -> virtual robot
```

It recognises 18 gestures plus "no gesture". It runs on the CPU, on your computer only.

## What you need

- Windows 10 or 11, 64-bit
- A webcam
- Git, Python 3.11 and Node.js 22.22 or newer
- An internet connection for setup

```powershell
winget install --id Git.Git --exact
winget install --id Python.Python.3.11 --exact
winget install --id OpenJS.NodeJS.LTS --exact
```

Open a new terminal after installing.

## New setup

Run everything in PowerShell, from the project folder.

**1. Get the code**

```powershell
git clone https://github.com/thenewapple2004-netizen/gestbot
cd gestbot
```


**2. Set up Python**

```powershell
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -c requirements.lock.txt
python -m pip install -e . --no-deps
python scripts/verify_environment.py
```

**3. Download the hand model**

```powershell
python scripts/download_hand_model.py
python scripts/verify_isolation.py
```

The second command checks that MediaPipe runs with no network access.

**4. Gesture models**

The two models the app needs at start-up are included in Git, so there is nothing to copy:

```
artifacts/models/experiments/random_forest_exp_e8_v1.joblib (+ .json)    static gestures
artifacts/results/dynamic_experiment/run_reduced6/models/final_A_svm.joblib (+ .contract.json)    movements
```

If a file is missing (for example the repository was copied without them), copy them from a computer that has them. No copy? See [Train the model yourself](#train-the-model-yourself).

**5. Build the web page**

```powershell
cd frontend
npm ci
npm run build
cd ..
```

## Run it

```powershell
.\.venv\Scripts\Activate.ps1
python backend/run.py
```

1. Open http://127.0.0.1:8000.
2. Go to **Live Studio**.
3. Press **Connect**.
4. Start the camera and show your hand.

Press `Ctrl+C` in the terminal to stop.

Without the web page: `python scripts/live_recognition.py` (press `Q` to quit).

## Tests

```powershell
python -m pytest
cd frontend; npm test
```

## Common problems

| Problem | Fix |
|---|---|
| `Activate.ps1` is blocked | Run the `Set-ExecutionPolicy` line from step 2 |
| Camera does not open | Close Teams, Zoom and browser tabs. Allow camera access in Windows Settings > Privacy & security > Camera |
| Server says the model is not ready | Do step 4 |
| Page does not load at port 8000 | Do step 5, then restart the server |
| First start is slow | Normal: the sandbox is being prepared |
| Recognition is slow | Plug in the laptop and close other apps |

## Train the model yourself

Only needed if you have no copy of the model. It takes a long time and several GB of disk space. You need two files that are not in Git:

- `data/raw/hagrid-sample-30k-384p.zip` (the dataset, see [docs/dataset.md](docs/dataset.md))
- `configs/same_person_links.json` (your private copy)

Do steps 1 to 3 first, then:

```powershell
python scripts/extract_dataset.py
python scripts/assess_quality.py
python scripts/extract_landmarks.py
python scripts/make_splits.py
python scripts/train_random_forest.py
python scripts/run_experiments.py
```

## Folders

| Folder | Contents |
|---|---|
| `src/gesturecontrol/` | Camera, features, training and evaluation code |
| `backend/` | Local server |
| `frontend/` | Web page |
| `scripts/` | Commands |
| `configs/` | Settings |
| `tests/` | Tests |
| `docs/` | Detailed notes |
| `data/`, `artifacts/` | Private data, models and results (not in Git) |

## Results and limits

- The model in use scores 97.47% accuracy on **validation images**. The final test set is unused.
- Live accuracy with a real person has **not been measured**.
- Speed on the development laptop has been below the 20 FPS target.
- The HaGRID licence is custom, so dataset images are not shared here. Supervisor approval of the dataset is pending.

## More

[Progress](docs/progress.md) · [Model](docs/model.md) · [Testing Lab](docs/testing_lab.md) · [SVM and KNN comparison](docs/svm_knn_comparison.md) · [Privacy](docs/privacy.md)
