# Humanoid imitation: animation foundation

Page: `/imitation`. The humanoid plays animations chosen by hand (diagnostic previews). Recognition is shown beside it and does **not** drive it yet.

## How it is built
- `frontend/src/features/imitation/registry.ts`: one entry per original model identifier (data only).
- `.../imitation/pose.ts`: hand pose, reusable hand shapes, keyframe sampling and the one player (blend, repeat, interrupt, freeze).
- `frontend/src/components/robot/three/hand.ts`, `armPose.ts`: articulated fingers and the arm solver. The delivery courier keeps its simple hands.
- To add a gesture: add keyframes to the registry. No new playback code.
- `POST /api/v1/interaction/observe`: while the page is open, gestures drive nothing except Stop. It expires after 5 s without a refresh.

## Static vocabulary
19 model classes (Random Forest E8) plus 4 pointing directions from the landmark rule; all have a pose.
`call, dislike, fist, four, like, mute, no_gesture, ok, one, palm, peace, peace_inverted, rock, stop, stop_inverted, three, three2, two_up, two_up_inverted`.
`mute` is approximate (no lip contact). The live controls use only `point_left` and `point_right`; up and down belong to the parked finger-control profile.

## Dynamic vocabulary (27 classes, SVM)
Names are project-made; the dataset publishes numbers only and **none is verified**. Animations are modelled by hand from these
descriptions and the training statistics in `dynamic_gesture_evidence.csv`. No person has checked them against the gesture,
and they were not compared frame by frame with the recordings. After a second review against five training participants per class, 25 are animated (classes 05, 06, 18 and 22 as approximate) and 2 are not (class_20, class_21: the recordings do not separate them from their neighbours).

| Class | Description | Description confidence | CV recall / accepted share / accepted wrong | Animation |
|---|---|---|---|---|
| class_01 | Open palm sweeps to image-right | medium | 0.97 / 0.49 / 0 | animated |
| class_02 | Open palm sweeps to image-left | medium | 0.80 / 0.56 / 3 | animated |
| class_03 | Open palm lifts upward | high | 1.00 / 0.72 / 0 | animated |
| class_04 | Upright palm folds down to flat palm-down | medium | 0.97 / 0.77 / 0 | animated |
| class_05 | Two fingers rotate to point image-right | low-medium | 0.95 / 0.72 / 0 | **not animated** |
| class_06 | Two fingers rotate to point image-left | low-medium | 0.92 / 0.74 / 0 | **not animated** |
| class_07 | Fist opens to two raised fingers | medium | 0.97 / 0.49 / 0 | animated |
| class_08 | Two raised fingers close toward fist | medium | 0.97 / 0.44 / 0 | animated |
| class_09 | Index finger bends down and returns (tap) | medium-high | 1.00 / 0.61 / 0 | animated |
| class_10 | Palm-up hand swings up, fingers curl (beckon) | medium | 0.90 / 0.64 / 0 | animated |
| class_11 | Fist opens to spread fingers toward camera | medium | 1.00 / 0.69 / 0 | animated |
| class_12 | Open hand waves side to side | high | 0.97 / 0.82 / 0 | animated |
| class_13 | Index-up pose formed and held | medium | 1.00 / 0.67 / 0 | animated |
| class_14 | V sign (index+middle spread) held | medium | 0.97 / 0.46 / 0 | animated |
| class_15 | Three fingers (index, middle, ring) held | medium | 1.00 / 0.59 / 0 | animated |
| class_16 | Palm-up hand rises/tilts upward | high | 1.00 / 0.87 / 0 | animated |
| class_17 | Raised open hand lowers to flat palm-down | high | 0.92 / 0.92 / 2 | animated |
| class_18 | Open palm pushed toward camera | low-medium | 1.00 / 0.74 / 0 | **not animated** |
| class_19 | Low palm-up hand flips to upright open hand | medium | 0.92 / 0.74 / 1 | animated |
| class_20 | Two-finger hand oscillates (variant A) | low | 1.00 / 0.72 / 0 | **not animated** |
| class_21 | Two-finger hand oscillates (variant B) | low | 0.97 / 0.82 / 1 | **not animated** |
| class_22 | Two raised fingers fold to forward-pointing hand | low-medium | 1.00 / 0.56 / 0 | **not animated** |
| class_23 | Open hand closes to fist and reopens (about 2 cycles) | high | 0.95 / 0.64 / 1 | animated |
| class_24 | Thumbs-up held | medium | 1.00 / 0.72 / 0 | animated |
| class_25 | OK sign (thumb-index ring) held | medium | 1.00 / 0.74 / 0 | animated |
| class_26 | Fist with thumb out moves to image-right | high | 1.00 / 0.61 / 0 | animated |
| class_27 | Fist with thumb out moves to image-left | high | 0.97 / 0.44 / 0 | animated |

"Image right" is the camera image, unmirrored, so it is the performer's left. Whether the recordings themselves are mirrored is still unverified.

## Parked: finger control for delivery
`configs/gesture_commands.finger_control.json` holds an unfinished profile (four-direction walking, finger-count house choice,
thumbs up). Its backend code and tests are kept; it has no frontend guide and is **not** the live configuration.

## Live imitation (the /imitation page)

The humanoid copies what the two trained models report; nothing is chosen by finger tracking.
Logic: `frontend/src/features/imitation/live.ts` (pure, unit-tested in `tests/imitation_live.test.ts`).

- Static (Random Forest): a label stable for 200 ms is shown and held without restarting; 600 ms of no hand, uncertain, `no_gesture` or no results returns to rest. Two hands with different labels are a conflict and are not copied.
- Dynamic (SVM): each new accepted `result_seq` plays once. Results arriving during playback are dropped, a class re-reported within 3.5 s is the same gesture, stale results (older than 1.5 s) and results from before the page opened are ignored. Classes 20 and 21 report "not supported".
- Pointing (geometric rule) is shown separately and never drives the humanoid. STOP freezes it; Reset pose ignores the gesture still in view until it changes.
- The page tells the backend to "observe", so camera gestures never move the delivery robot. Change: while observing, an open hand latches STOP only if the delivery robot is already moving; the Stop button always works.
- Diagnostic previews sit in a collapsed panel and are labelled "not recognition".

### Testing live with a webcam
1. `python backend/run.py`, open the app, go to Humanoid Imitation, Connect, Start camera.
2. Hold a static pose (like, fist, peace...) for a second: the humanoid copies it and holds it. Lower the hand: it rests.
3. Make one dynamic gesture, then pause: it plays once. Repeat after lowering your hand.
4. Press Stop: it freezes; Resume then Reset pose returns it to rest.
5. Check that the delivery robot (Studio page) did not move.

Automated tests and recorded-video replay are not live recognition: the replay uses TRAINING videos the SVM was fitted on, so it shows the wiring works, not accuracy.

## Real-time performance (measured on this laptop, training video replayed at its real 30 fps, real timestamps)

| | before | after |
|---|---|---|
| processing fps, no browser | 14.9 | 18.8 |
| frame gap median / p95 | 65 / 126 ms | 65 / 104 ms |
| MediaPipe per frame (median) | 53 ms | 53 ms |
| classes recognised (of 5 tried, 2 clips each) | 3 | 5 |
| processing fps with the browser page open | 2.9 | 4.6 |
| classes recognised with the browser open | 0 | 0 |

Per-frame cost without a browser: MediaPipe 53 ms, everything else (features, Random Forest, SVM bookkeeping, publishing) under 1 ms each.
Changes: the sequence buffer's gap limit grows to 3 frame intervals (cap 400 ms) while keeping real timestamps; a live window needs 6 real detections; the page reports "camera too slow" when under 8 fps; only a steady new STOP cuts a movement short (not a palm); the detector process runs at above-normal priority; the humanoid is drawn at 30 fps and not in a hidden tab.
Open problem: with a browser open next to the backend, MediaPipe slows 3-4x (cause not isolated; headless Edge here, not verified in a normal browser). Classes 20 and 21 stay unsupported (no new evidence).

## Browser contention (normal visible Edge, training video at real 30 fps, 5 classes x 3 clips)

| | processing fps (median / min) | edge CPU | python CPU | GPU 3D |
|---|---|---|---|---|
| 3D drawing off (`/imitation?render=off`) | 13 / 5.9 | 7.6% | 19.3% | 11.5% |
| 3D on, drawn only when something changes | 11.4 / 4.9 | 5.8% | 20.5% | 15.9% |
| headless Edge, 3D drawn every frame (earlier test) | 4.5 | n/a | n/a | n/a |

The 3 to 4 fps seen earlier came mostly from the headless test browser; a normal window reaches 11 to 13 fps median with the 3D page open (target 15+ not met in the median). The humanoid is now drawn only while it moves or something changed (72 draws in a whole run), at pixel ratio 1 with 512 px shadows, and at 15 fps while a movement is being collected. Recognition of the same 5 classes was the same with 3D on and off (3 of 5), so the remaining misses are not caused by rendering. Percent figures are of the whole machine (8 logical CPUs). The old always-drawing build was not re-measured in a normal window.
