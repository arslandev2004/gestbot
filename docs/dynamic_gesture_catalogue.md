# Dynamic gesture catalogue (DHG, 27 classes)

**Status: draft from automated + visual review of TRAINING recordings only. No class is human-verified.**

## Method and limits

- Source: original DHG videos (Fronteddu, Porcu, Floris, Atzori; Zenodo 16040322; CC BY 4.0). Training participants only {1,2,3,4,6,9,10,12,14,16,17,18,19}; contact sheets use participants 1,3,6,10,14 (7 frames over the annotated interval, 5 examples per class). Sealed-test and validation videos were not used for descriptions.
- Quantities come from stored landmarks of 39 training videos per class (`docs/dynamic_gesture_evidence.csv`): medians of duration, wrist displacement in hand sizes (dx>0 = image-right, dy<0 = up), finger extension. Left/right are **image coordinates** as recorded (all hands are tagged MediaPipe "Right"; images are unmirrored).
- **Names:** the dataset publishes class numbers only (`Info.docx`); the paper was not reachable. Every official name is therefore *not verified*. The "project-created label" is a descriptive phrase for the UI and is **not** an author name. Classes stay `class_01..class_27`.
- Reliability columns come from cross-validation on training data (`docs/dynamic_class_reliability_cv.csv`), not from the sealed test.

## Catalogue

| ID | Project label (not official) | Start | Direction | Fingers | Duration | Confidence | CV recall | CV accepted | Ambiguity |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Open palm sweeps to image-right | Raised open palm, fingers spread, facing camera | Toward image-right (95% of videos) | Fingers stay open; palm tilts/sweeps | Short (~0.7 s) (median 733.333 ms) | medium | 0.974 | 0.487 | Mirror of 02 |
| 2 | Open palm sweeps to image-left | Raised open palm, fingers spread, facing camera | Toward image-left (100%) | Fingers stay open; palm tilts/sweeps | Short (~0.6 s) (median 633.333 ms) | medium | 0.795 | 0.564 | Mirror of 01; most frequent CV confusion source (3 accepted-wrong) |
| 3 | Open palm lifts upward | Open palm, facing camera, low-to-mid height | Upward (100%) | Fingers open throughout | ~0.9 s (median 900.0 ms) | high | 1.0 | 0.718 | Similar to 16 (palm-up, tilt) in direction only |
| 4 | Upright palm folds down to flat palm-down | Upright open palm | Downward (92%) | Fingers foreshortened as palm turns horizontal | ~0.8 s (median 800.0 ms) | medium | 0.974 | 0.769 | Confused with 17 in CV (4 cases) |
| 5 | Two fingers rotate to point image-right | Index+middle together, ring/pinky curled, upright | Rotation toward image-right (67%) | Two-finger group rotates from vertical to horizontal; some hook at end | ~0.7 s (median 700.0 ms) | low-medium | 0.949 | 0.718 | Start pose varies across participants; pair with 06 |
| 6 | Two fingers rotate to point image-left | Curled/pinched start, then index+middle | Rotation toward image-left (74%) | Two-finger group ends pointing horizontally | ~0.6 s (median 566.667 ms) | low-medium | 0.923 | 0.744 | Start pose varies; pair with 05 |
| 7 | Fist opens to two raised fingers | Closed fist | Slight lift | Index+middle extend together | ~0.5 s (median 500.0 ms) | medium | 0.974 | 0.487 | Reverse of 08; finger-only (wrist gate cannot see it); low CV acceptance |
| 8 | Two raised fingers close toward fist | Index+middle raised | Little translation | Fingers retract toward fist | ~0.5 s (median 533.333 ms) | medium | 0.974 | 0.436 | Reverse of 07; lowest CV acceptance |
| 9 | Index finger bends down and returns (tap) | Index finger raised | In-place finger flex | Index hooks down then returns | ~0.9 s (median 900.0 ms) | medium-high | 1.0 | 0.615 | Finger-only |
| 10 | Palm-up hand swings up, fingers curl (beckon) | Open palm-up, roughly horizontal | Upward (97%) then curl | Fingers curl at end | ~1.3 s (median 1300.0 ms) | medium | 0.897 | 0.641 | Lowest per-class CV recall after 02 (0.897) |
| 11 | Fist opens to spread fingers toward camera | Fist | In place | All fingers spread, palm to camera | ~0.5 s (median 533.333 ms) | medium | 1.0 | 0.692 | Ambiguous with 18 (u01 start from fist) |
| 12 | Open hand waves side to side | Open hand raised | Repeated left-right rocking at wrist | Fingers open | ~2.9 s (repeated) (median 2900.0 ms) | high | 0.974 | 0.821 | Long, periodic; amplitude varies |
| 13 | Index-up pose formed and held | Fist/curled | Held, near zero movement | Index extended, held ~3 s | ~3.2 s (median 3200.0 ms) | medium | 1.0 | 0.667 | Held static pose; duplicates static one |
| 14 | V sign (index+middle spread) held | Curled/relaxed | Held, near zero movement | Index+middle spread | ~3.2 s (median 3200.0 ms) | medium | 0.974 | 0.462 | Held static pose; duplicates static peace; low CV acceptance |
| 15 | Three fingers (index, middle, ring) held | Curled/relaxed | Held, near zero movement | Three fingers extended | ~3.1 s (median 3100.0 ms) | medium | 1.0 | 0.59 | Held static pose; near static three |
| 16 | Palm-up hand rises/tilts upward | Palm-up hand held forward | Upward (100%), large | Fingers open | ~0.9 s (median 866.667 ms) | high | 1.0 | 0.872 | Direction similar to 03 |
| 17 | Raised open hand lowers to flat palm-down | Raised open hand | Downward (100%), large | Fingers open, hand flattens | ~1.0 s (median 1000.0 ms) | high | 0.923 | 0.923 | Confused with 04 (4 cases); 2 accepted-wrong in CV |
| 18 | Open palm pushed toward camera | Open palm (u01 starts from fist) | Toward camera (size +60%) | Fingers open | ~1.1 s (median 1066.667 ms) | low-medium | 1.0 | 0.744 | Ambiguous with 11 |
| 19 | Low palm-up hand flips to upright open hand | Low palm-up hand | Upward, axis turn ~57 deg | Fingers open | ~0.7 s (median 733.333 ms) | medium | 0.923 | 0.744 | 1 accepted-wrong in CV |
| 20 | Two-finger hand oscillates (variant A) | Index+middle together | Repeated oscillation/tilt | Two fingers together | ~3.1 s (median 3100.0 ms) | low | 1.0 | 0.718 | Hard to distinguish from 21; top CV confusion (5 and 9) |
| 21 | Two-finger hand oscillates (variant B) | Index+middle together | Repeated oscillation/wiggle/vertical | Two fingers together | ~3.0 s (median 3000.0 ms) | low | 0.974 | 0.821 | Hard to distinguish from 20; 1 accepted-wrong |
| 22 | Two raised fingers fold to forward-pointing hand | Two raised fingers (fist in some) | Toward camera | Fingers fold, thumb flexes | ~0.9 s (median 933.333 ms) | low-medium | 1.0 | 0.564 | Start pose varies |
| 23 | Open hand closes to fist and reopens (about 2 cycles) | Open spread hand | In place, repeated | Open-close cycles | ~1.1 s (median 1066.667 ms) | high | 0.949 | 0.641 | 1 accepted-wrong in CV |
| 24 | Thumbs-up held | Fist/curled | Held, near zero movement | Thumb extended up, held ~3 s | ~3.2 s (median 3233.333 ms) | medium | 1.0 | 0.718 | Held static pose; duplicates static like |
| 25 | OK sign (thumb-index ring) held | Relaxed | Held, near zero movement | Thumb-index ring, held ~3 s | ~3.3 s (median 3300.0 ms) | medium | 1.0 | 0.744 | Held static pose; duplicates static ok |
| 26 | Fist with thumb out moves to image-right | Open hand closing to fist | Rightward (100%) | Thumb extended pointing right | ~1.1 s (median 1100.0 ms) | high | 1.0 | 0.615 | Mirror of 27 |
| 27 | Fist with thumb out moves to image-left | Open hand closing to fist | Leftward (100%) | Thumb extended pointing left | ~1.1 s (median 1066.667 ms) | high | 0.974 | 0.436 | Mirror of 26; lowest CV acceptance (0.44) |

## Representative training videos

Keys follow `cNN_uPP_tT` (class, participant, take); archive member `hand_gesture_dataset_videos/class_NN/User{P}_/User{P}_{T}.avi`. Per class the five reviewed participants are u01, u03, u06, u10, u14 (take 1). Full list per class in the CSV column `representative_training_videos`.

## Ambiguities and cautions

- **Held static-like poses (13, 14, 15, 24, 25):** ~3 s, near-zero wrist movement; they resemble static E8 gestures (one, peace, three, like, ok). A movement gate cannot see them and they add no complementary value over static recognition.
- **Finger/hand-shape classes (07, 08, 09, 11, 22, 23):** wrist barely moves, so the live movement gate rarely triggers; the SVM sees them only in timed capture.
- **Mirror pairs (01/02, 05/06, 26/27):** differ only by direction; image-left/right depends on camera mirroring - confirm before showing users.
- **Confusable pairs:** 20 vs 21 (CV: 9 and 5 confusions), 04 vs 17 (4), 11 vs 18 (visual). 05/06 and 22 start poses vary by participant.
- **Periodic classes (12, 20, 21, 23):** duration depends on number of repetitions performed.
- Descriptions are from 5 visual examples per class plus landmark statistics; participant variation is real, so confidence is at most medium-high.

## Human verification needed

Every row requires a human to watch the clips and confirm or correct the description and direction wording. Official names require the paper or the authors.