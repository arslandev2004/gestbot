# ASL runtime integration (pretrained model, inference only)

Status: **integrated and verified for plumbing and isolation; recognition accuracy at a webcam is NOT measured yet.**
Nothing was retrained. The model is `sign/kaggle-asl-signs-1st-place` (MIT; Kaggle/PopSign data, not IEEE).

## What the model needs (from the original solution notebook, `experiments/asl_pretrained/PROVENANCE.md`)
- Input: one array per sign, `(frames, 543, 3)`: MediaPipe **Holistic** rows 0-467 face, 468-488 left hand, 489-521 pose,
  522-542 right hand; x, y, z as Holistic returns them; parts not found are NaN. Normalisation and padding are inside the model.
- Frames in which none of the landmarks the model uses (lips, both hands, nose, eyes) were found are dropped first (`asl/core.py::usable`).
- Output: 250 logits; softmax gives the probability shown. Needs the legacy `mp.solutions.holistic` API, which the project
  environment's MediaPipe 0.10.35 no longer ships, so the worker uses its own pinned environment (MediaPipe 0.10.21, numpy 1.26).

## Design (security boundary kept)
- `asl/worker.py` runs inside the **same capability-less AppContainer** as the hand detector (no network; it proves this at start-up
  and refuses to run otherwise). It holds Holistic **and** the TFLite model; frames and landmarks never leave it, only
  `{ms, hands, usable}` per frame and `{top3, ms}` per sign.
- Its own private runtime copy (`runtime_asl`, profile `asl` in `vision/isolation.py`): the ASL environment's packages, the model,
  the project code. The hand detector's runtime is unchanged. **The first ever start copies about 1 GB and took 353 s**; run
  `scripts/verify_asl_worker.py` once beforehand (later starts: about 7-10 s).
- **One landmark model at a time.** Switching the ASL context on pauses hand-gesture recognition (the camera frames go to Holistic
  instead of HandLandmarker) and ends the Holistic worker when the context is switched off, the session ends or the worker fails.
  Failure turns ASL off with a message; there is no unrestricted fallback.
- STOP is untouched: ASL events never reach the robot (no code path), and the STOP/Resume routes work while ASL is on (tests).
- Context: ASL is switched on only by the button in Gesture Academy > ASL signs, and switched off when that tab is left.

## Sign segmentation (`asl/segmenter.py`)
A sign starts after 2 frames with a hand and ends after 600 ms with no hand (or at 4 s). Fewer than 6 hand frames: rejected as too short.
Accepted only if the top probability is at least 0.5 (the standalone test's default; **not tuned, accuracy at this value unknown**).
Words are never forced: low probability is shown as "not accepted".

## Humanoid response
Eight ASL animations exist (`features/imitation/aslAnimations.ts`): hello, bye, thank you, please, yes, water, wait, happy. All are
labelled **approximate**: the rig has one hand, no second hand, no face and no mouth. They are based only on the written text of
the Lifeprint pages (read 2026-12-19):

| Word | What the page text gives | Shown |
|---|---|---|
| Thank you | flat hand, from the lips forward and a bit down | yes (one hand; smile not shown) |
| Please | flat hand circling on the chest, a few times | yes |
| Water | W hand taps the mouth twice | yes (no mouth on the rig) |
| Happy | flat hands circling forward, down, back, up on the chest | yes (one hand) |
| Wait | hands up to the side, fingers wiggling | one of two hands |
| Yes | S hand bending at the wrist | yes (palm direction unstated) |
| Hello | "wave hello side to side" only | a wave (not the salute form) |
| Bye | "bending of the large knuckles or at the wrist" | a knuckle wave |
| **No** | no handshape in the text | **none** |
| **Food** | no written description | **none** |

A recognised word without an animation is reported as recognised, with no movement.

## Measured (this laptop, this session; scene content unknown, no deliberate signing)
| Item | Value |
|---|---|
| Sandbox network block | proved at start and re-probed: blocked |
| Holistic in sandbox, blank frames, quiet machine | 26 ms median (unsandboxed 24 ms): no sandbox penalty |
| Backend, hand detector (two runs) | 14.4 and 29.7 fps, landmarks 60 and 28 ms, 52% and 3% of camera frames not analysed |
| Backend, ASL Holistic (two runs) | 9.2 and 9.8 fps, landmarks 88 ms, model 21-34 ms, camera 30 fps, 63% of frames not analysed, largest frame gap 192-310 ms |
| Start-up stall removed | first-frame graph build (8.7 s gap) moved into a warm-up before "ready" |
| Non-sign segments with nobody signing | 11 over 40 s: 0 accepted, 6 low confidence, 5 too short (whether hands were in view is unknown) |

Bottleneck: Holistic (face + pose + hands) at about 88 ms per frame limits ASL to about 10 frames/s. The rendering of the 3D humanoid
was measured earlier at 11.4 vs 13 fps with 3D off (normal Edge). I did not lower any threshold. `model_complexity=0` was tried
outside the sandbox: it downloads a model from the network (impossible in the sandbox) and was not faster on blank frames, so it was
not adopted.

## Not done / needs a person
Accuracy, latency per sign, wrong recognitions and rejected attempts for ASL, static and dynamic gestures at a real webcam:
`scripts/guided_live_test.py` (commands in `docs/gestro_platform_report.md`).
