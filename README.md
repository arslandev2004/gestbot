# GestureControl AI

Recognise hand gestures with your laptop webcam. This is an academic graduation project; the long-term aim is to control a virtual robot.

```
Webcam -> MediaPipe (21 hand points) -> Random Forest -> gesture name
```

It recognises 18 gestures plus "no gesture". It runs on the CPU, on your computer. Robot control is not part of this branch yet.

## What you need

- Windows 10 or 11, 64-bit
- A webcam
- Git and Python 3.11
- An internet connection for setup

```powershell
winget install --id Git.Git --exact
winget install --id Python.Python.3.11 --exact
```

Open a new terminal after installing.

## Setup

Run everything in PowerShell, from the project folder.

**1. Get the code**

```powershell
git clone https://github.com/thenewapple2004-netizen/gestbot
cd gestbot
```

**2. Create the Python environment**

```powershell
py -3.11 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

**3. Install the packages**

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt -c requirements.lock.txt
python -m pip install -e . --no-deps
python scripts/verify_environment.py
```

**4. Download the hand model**

```powershell
python scripts/download_hand_model.py
python scripts/verify_isolation.py
```

The second command checks that MediaPipe runs with no network access.

**5. Try the camera**

```powershell
python scripts/hand_preview.py
```

You should see your hand with points drawn on it. Press `Q` to quit.

**6. Add the gesture model**

The trained model is **not in Git**. Ask the project owner for these two files and put them in `artifacts/models/experiments/` (create the folder if needed):

```
random_forest_exp_e8_v1.joblib
random_forest_exp_e8_v1.json
```

Only use model files from someone you trust, because this kind of file can run code when opened.

## Run it

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/live_recognition.py
```

Show a gesture to the camera. Below 80% score it says `Uncertain`. Press `Q` or `Esc` to quit.

## Tests

```powershell
python -m pytest
```

## Common problems

| Problem | Fix |
|---|---|
| `Activate.ps1` is blocked | Run the `Set-ExecutionPolicy` line from step 2 |
| Camera does not open | Close Teams, Zoom and browser tabs. Allow camera access in Windows Settings > Privacy & security > Camera. Or try `--camera 1` or `--backend dshow` |
| Model file is missing | Do step 6 |
| First start is slow | Normal: the sandbox is being prepared |
| Recognition is slow | Plug in the laptop and close other apps |

## Folders

| Folder | Contents |
|---|---|
| `src/gesturecontrol/` | Camera, features, training and evaluation code |
| `scripts/` | Commands |
| `configs/` | Settings |
| `tests/` | Tests |
| `docs/` | Detailed notes |
| `data/`, `artifacts/` | Private data, models and results (not in Git) |

## Results and limits

- The model scores 97.47% accuracy on **validation images**. The final test set is unused.
- Accuracy with a live webcam has **not been measured**.
- Speed with hands has been below the 20 FPS target.
- The model was trained on a subset of the HaGRID dataset, which has a custom licence. Images are not shared here. Supervisor approval of the dataset is pending.

## More

[Progress](docs/progress.md) · [Model](docs/model.md) · [Dataset](docs/dataset.md) · [Privacy](docs/privacy.md)
