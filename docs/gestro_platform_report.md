# Gestro platform report: Humanoid Studio

Gestro is a gesture recognition, humanoid imitation and programming-by-demonstration platform. The delivery
simulator is kept (Live Studio, Robot Controls) but is no longer the primary demonstration.

## Run it
`python backend/run.py`, then open `http://127.0.0.1:8000/imitation` (hard refresh Ctrl+F5 after a rebuild).
ASL experiment (separate, standalone): see `experiments/asl_pretrained/README.md`.

## Architecture
- **Recognition sources.** Static Random Forest E8 (19 classes, threshold 0.8) and dynamic SVM dyn-v1 (27 classes,
  threshold 0.6477) are Gestro's own models, trained on Gestro's recordings. The pretrained ASL model
  (`sign/kaggle-asl-signs-1st-place`, MIT, 250 signs) is a third, separate source and is **not** trained by us.
- **Unified events.** `frontend/src/lib/recognition/unified.ts` normalises both live results into one
  `RecognitionEvent` (id, name, category static|dynamic|asl|pointing, source, confidence, status, timestamp,
  latency, hand). ASL has the category reserved but produces no live events.
- **Activities.** Humanoid Studio (`/imitation`) has three activities, selected by `?activity=`:
  Live Imitation (humanoid copies accepted gestures, Static / Movements / Both), Gesture Academy (browse, "Show
  me", Practise with live feedback, completion kept in the browser), Teach & Replay (record the accepted gestures,
  their order and timing, save/export/replay on the humanoid). Diagnostics is an expandable panel of measured numbers.
- **Teach & Replay** stores identifiers and timings only, no camera footage, and trains nothing. STOP cancels
  every pending replay cue.
- **Backend.** `GET /api/v1/asl/status` returns catalogue, provenance and `enabled: false`.

## ASL status (honest)
- Integrated: the pretrained model runs in its own sandboxed Holistic worker (no network), only while the ASL context is switched
  on in Gesture Academy; the hand detector pauses meanwhile. Design, measurements and limits: `docs/asl_runtime_integration.md`.
- **Not measured: sign accuracy.** It needs a person at a webcam (`scripts/guided_live_test.py`). Results shown in the UI are unverified.
- Eight approximate, text-based humanoid animations (not No, not Food); the rig has one hand and no face, so none is a faithful sign.

## Datasets and research integrity
- PopSign / Kaggle ASL Signs is **not** an IEEE dataset. It is third-party pretraining data of the ASL model.
- Gestro's models use the frozen Gestro dataset; the sealed test was not accessed; nothing was retrained.
- Independent evaluation on an IEEE DataPort dataset is a proposal only (see `docs/third_dataset_feasibility.md` and `docs/multi_dataset_audit.md`);
  no large download or training was done without approval.
- Do not read training-video replay as live accuracy. Live accuracy of all models is still unmeasured.

## Verified in this session
Backend 344 tests, frontend 167 tests, typecheck, lint and production build clean.

## Manual webcam steps (results NOT recorded; run these yourself)
Window 1: `cd C:\Users\Admin\Desktop\projects\gestbot; .\.venv\Scripts\python.exe backend\run.py`
Window 2, one-off: `.\.venv\Scripts\python.exe scripts\verify_asl_worker.py` (prepares the ASL sandbox; the first run takes several minutes)
Window 2: `.\.venv\Scripts\python.exe scripts\guided_live_test.py --phase all --reps 3` (about 15 min; close the web page's camera first)
Pipeline numbers: `.\.venv\Scripts\python.exe scripts\measure_pipeline.py --seconds 20` (put your hands out of view, then again signing)
In the web page (`http://127.0.0.1:8000/imitation`): press Start camera; Gesture Academy > ASL signs > Switch ASL recognition on; sign; STOP.
Also: unplug the camera mid-session (expect a visible camera alert) and press STOP during a Teach & Replay replay.
