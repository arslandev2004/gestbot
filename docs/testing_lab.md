# Testing Lab and reliability verification (Week 2, Task 7)

Screen: `/lab`. Backend: `backend/app/services/{lab_service,lab_metrics,dataset_service}.py`, routes in `api/routes/lab.py`, settings in `configs/testing_lab.json`.

## Modes

| Mode | Data | Scored |
|---|---|---|
| Live test | camera, real robot responds | no |
| Guided test | camera, planned trials, hidden predictions | yes, confirmed trials |
| Dataset test | training or validation photographs, processed on request | yes, kept apart |
| Manual simulation | buttons for all 18 actions, a simulated trial, the mapping check | no |
| Results | totals of confirmed guided trials, per purpose | |

Screenshots are in [screenshots/lab/](screenshots/lab/). Their camera picture is a stand-in; the dataset screenshots show a real validation run.

## Guided workflow

1. Enter a participant code (`P01`, never a name), purpose (development or evaluation), hands, gestures, repetitions and conditions.
2. For each trial: drawing and instruction, **Start trial**, 3 s countdown, 3 s recording (10 s for no-command trials).
3. Answer **"Did you perform it as asked?"** before seeing any result.
4. Yes: recorded. No: a reason is required; the trial is kept as *excluded* and repeated.

Wrong, rejected and missed outcomes are valid. Pausing, stopping or losing the camera during a trial records nothing and logs it as *interrupted*. Skips are logged.

During a session gestures drive a private copy of the command engine, not Joint, so the robot cannot reveal a prediction. The Stop gesture still stops the real robot if it is doing something.

Each session is saved after every trial to `artifacts/results/lab/session_*.json` (ignored by Git): labels, scores and times. No pictures, video or landmarks.

## What is measured

| Figure | Definition |
|---|---|
| Trial accuracy | trials correct on more than half of their frames / valid gesture trials |
| Frame accuracy | correct frames / frames of gesture trials (frames within a trial are not independent) |
| Rejected, missed | trials whose most common wrong outcome was a score below 0.80, or no hand |
| Command success | the expected command, and no other, was issued and accepted |
| False activations per minute | commands issued in trials that expect none / their recorded time |
| Raw controller | acts whenever the command of a single frame changes: no hold, cooldown or release |
| Stability | share of frames agreeing with the trial's majority result (not given if no hand) |
| Processing time | camera capture to recognition result, per frame, median and p95 |
| Gesture to command | first recorded frame showing the gesture to the command being issued; excludes the person forming the gesture and the browser drawing |
| FPS | recorded frames / recording time |

Exports: **Results** gives CSV (one row per trial) and JSON (sessions and summary) for development or evaluation. **Dataset test** has its own export.

## Gesture to action verification

Each gesture held for 3 scripted seconds through the real engine (`backend/tests/test_lab.py`; also **Manual simulation → Mapping check**). This checks mapping and no-repeat, not recognition.

| Gesture | Command | Times issued | Robot state | Changed | Result |
|---|---|---|---|---|---|
| `stop` | `stop` | 1 | idle → stopped | state | pass |
| `one` | `forward` | 1 | idle → moving | state, position | pass |
| `peace_inverted` | `backward` | 1 | idle → moving | state, position | pass |
| `two_up` | `rotate` | 1 | idle → rotating | state, heading | pass |
| `two_up_inverted` | `rotate_left` | 1 | idle → rotating | state, heading | pass |
| `stop_inverted` | `home` | 1 | moving → moving | position | pass |
| `fist` | `pause` | 1 | active → paused | state | pass |
| `ok` | `resume_pause` | 1 | paused → active | state | pass |
| `four` | `faster` | 1 | idle → idle | speed | pass |
| `three` | `slower` | 1 | idle → idle | speed | pass |
| `call` | `attention` | 1 | idle → attention | state | pass |
| `mute` | `mute` | 1 | idle → idle | muted | pass |
| `three2` | `confirm` | 1 | idle → active | state | pass |
| `palm` | `greet` | 1 | idle → greeting | state | pass |
| `like` | `happy` | 1 | idle → happy | state | pass |
| `dislike` | `disappointed` | 1 | idle → disappointed | state | pass |
| `peace` | `celebrate` | 1 | idle → celebrating | state | pass |
| `rock` | `dance` | 1 | idle → dancing | state | pass |

## Reliability and safety tests (scripted, no camera)

| Check | Result |
|---|---|
| Stop needs one frame, from either hand, and overrides other commands | pass |
| No gesture releases a stop; ending a test releases nothing | pass |
| Resume button releases; idle timeout never releases a stop | pass |
| Held gesture issues one command | pass (but see the finding below) |
| Rapidly changing and flickering gestures | pass |
| Below 0.80, no hand, `no_gesture` do nothing | pass |
| Two different commands on two hands do nothing; matching hands act once | pass |
| Speed limits, movement limits, pause and continue | pass |
| Idle after 5 s; lost browser connection halts a moving robot | pass |
| Camera failure stops the session and the robot; no trial is recorded | pass |

Unknown shapes and ordinary hand movements depend on the model, so only the physical reliability trials can test them.

## Measurements so far

**No live accuracy exists yet.** No person has performed a guided trial.

**Validation photographs, 2 per gesture, selection 0** (36 images, fresh detection and E8): 30 correct (83.3% of images; 93.8% of the 32 with a matched hand), 0 incorrect, 2 rejected, 4 missed. Detection median 48–50 ms, p95 70–74 ms over two runs. A small sample: the full validation figures are in [model.md](model.md).

**Replay check** (`python scripts/replay_lab_check.py`): one validation photograph per gesture held in front of the real session. Not live accuracy.

| | |
|---|---|
| Correct / incorrect / rejected / missed | 13 / 1 / 1 / 3 |
| Commands in one trial, at most | 1 |
| Frames per second | 5.4 |
| Processing, median / p95 | 200 / 281 ms |
| Gesture to command, median / p95 | 713 / 1247 ms (13 commands) |

These speeds are **much slower than earlier measurements** (see [camera_integration.md](camera_integration.md), [model.md](model.md)). At the time the processor ran at 907 of 2419 MHz with 88% load from other programs, and hand detection alone took about 155 ms in the sandbox worker, whose code this task did not change. Measure again plugged in with other programs closed.

## Finding: a held gesture can repeat (not changed)

The engine re-arms after 5 frames that show no accepted command, and a score below 0.80 counts. With a gesture held, measured on scripted frames:

| Gap of uncertain frames | 30 FPS | 15 FPS | 5 FPS |
|---|---|---|---|
| 4 frames | one command | one command | one command |
| 5 frames or more | **repeats** (167 ms) | **repeats** (333 ms) | **repeats** (1 s) |

A repeat toggles Mute back, or moves a second step. **Recommended, awaiting approval:** re-arm only after a set time (about 500 ms, tuned on development trials) of *no hand* or `no_gesture`; uncertain frames would not count. First collect development trials to see how often scores drop mid-hold. The model and its 0.80 threshold stay as they are.

## Proposed experiment (needs university approval)

- 5 consenting adults (`P01`–`P05`), 18 gestures × 2 hands × 2 repetitions = 72 trials each, 360 in all; about 20 minutes each with breaks.
- Reliability trials once per participant. Purpose **Evaluation**. Same camera, plain background, normal light, medium distance; record any change.
- Written consent and information sheet; codes only; no pictures; participant may stop at any time.
- Fix all settings before the first participant. Tune only on **Development** sessions, never with these people.
- Report per participant as well as pooled: 360 trials from 5 people are not 360 independent observations.

## Your physical test

1. `python backend/run.py`, open <http://127.0.0.1:8000>, paste the token in **Live Studio**.
2. **Testing Lab → Live test:** start the camera; try gestures, then Stop, then press **Resume robot**.
3. **Guided test:** code `P01`, purpose Development, 1 repetition, tick reliability trials. Create, then record.
4. **Results:** check totals and export.
5. Press **Stop camera** during one recording: that trial must not be recorded.

## Limitations

- No live accuracy yet; the camera in this task's browser checks was a stand-in.
- Speed under load is low; 20 FPS is not demonstrated.
- `stop` acts on one frame, so a single misread can stop the robot (the safe direction).
- A restarted backend cannot continue an unfinished session; its confirmed trials are saved.
- The left or right hand is the one *asked for*; the participant's confirmation is the only check.
- Dataset test needs the local HaGRID sample and shows hand points, not photographs.
- Screen reader and full manual keyboard testing are not done; automated checks only.
