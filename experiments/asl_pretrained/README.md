# Pretrained ASL model, standalone webcam test

Isolated experiment. Gestro itself is not modified or imported. Everything is local; nothing is uploaded or saved except numbers.

## Launch (PowerShell, from the repository root)
```powershell
cd experiments\asl_pretrained
.\.venv\Scripts\python.exe asl_app.py guided          # guided test of the 15 candidate words
.\.venv\Scripts\python.exe asl_app.py live            # free test: SPACE = start/stop one capture, L = rolling 2 s window
.\.venv\Scripts\python.exe asl_app.py idle --condition hands_resting --seconds 30   # false-activation test: do NOT sign
.\.venv\Scripts\python.exe report.py                  # accuracy from your labelled attempts
```
If the environment is missing: `py -3.11 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
Keys: SPACE start/stop capture, Q or Esc quit (the camera is released). Guided: N/P next/previous word, R retry. Add `--mirror` to feed the model a flipped
frame (to test whether orientation matters), `--complexity 0` for faster landmarks, `--threshold 0.5` for the uncertainty cut-off.

## How to test properly
1. Guided mode: for each word open the reference link printed in the console (Lifeprint / Signing Savvy), perform the sign, SPACE at the start and SPACE at the end.
2. At least 5 attempts per word before reading anything into the numbers. `report.py` reports only these labelled attempts.
3. Run `idle` for 30 s with your hands resting in view, then 30 s with hands out of view, to count false activations.
4. Try once with `--mirror` and compare; keep the better setting.

## What was verified without a person (see PROVENANCE.md)
Model downloads and loads; input and output specification; vocabulary contains all 15 candidate words; plumbing works on a real camera
(camera 10 fps, Holistic landmarks 13.6 ms median, RAM about 320 MB). **Sign recognition accuracy is not measured: it needs a person performing signs.**
