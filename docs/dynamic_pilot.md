# Task 04: dynamic gesture dataset, acquisition and extraction pilot (2026-12-17)

Nothing was trained. E8, the command engine, the live application and the existing features are unchanged. The sealed HaGRID test set was not opened.

**State:** pilot finished and the full archive is downloaded and verified (size and MD5 match); see section 1.

## 1. Dataset, provenance and attribution

> Dataset for Dynamic Hand Gesture Recognition Systems. G. Fronteddu, S. Porcu, A. Floris, L. Atzori (University of Cagliari). DOI [10.21227/43mn-bb52](https://doi.org/10.21227/43mn-bb52), open copy at [zenodo.org/records/16040322](https://zenodo.org/records/16040322), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Gestro derives hand landmarks and features from the videos; the videos are not redistributed.

Cite this in any report that uses the data. The videos show identifiable volunteers; `data/` is not in Git.

| File | Bytes | MD5 | State |
|---|---|---|---|
| `Info.docx` | 17,654 | `eadab152a09a0ad0b1344f05129d05c5` | verified |
| `hand_gesture_timing_stats.csv` | 36,243 | `b65735c46b8f581af8ac874a0bff53fb` | verified |
| `stats_gestures.xlsx` | 24,084 | `cdd0a2eeb9b2f25293cb98fc7eccf973` | verified |
| `hand_gesture_dataset_videos.zip` | 22,909,383,561 | `b01233f176d0e8e51643dd3cd8b571d5` | **verified** (2026-12-17) |

All are in `data/raw/dhg/`. `scripts/download_dynamic.py` uses 8 connections (the server limits each one), resumes after interruption and gives the file its final name only if size and MD5 match. The PNG frame archives were not downloaded.

The 54 pilot videos were fetched one by one from the same archive, each CRC-checked, and kept in `data/raw/dhg/videos/` (0.72 GB). They also exist inside the full archive; delete them yourself if you want the space.

## 2. Participant split (fixed before looking at any video)

Seed 42, by whole participant: 13 train, 4 validation, 4 test (`configs/dynamic_gestures.json`, `dynamic/dataset.py`). Outputs of test participants go to a `sealed_test/` folder that analysis processes block. **The pilot used no test participant.**

## 3. Pilot extraction

54 videos: 2 of each of the 27 classes, rotating through the 17 non-test participants and the 3 takes. Classes keep their numbers; no names were invented.

Each frame is read in order, resized from 1920×1080 to 640×360 and passed to the application's sandboxed MediaPipe in VIDEO mode (up to 2 hands). Black frames between videos reset tracking. Stored per video: timestamps, presence, handedness, landmarks, world landmarks, detector errors, class, participant, take and gesture segment. No image is stored.

| Measure | Result |
|---|---|
| Frames | 6,480 of 6,480 read; 0 detector errors |
| Hand found, during the annotated gesture | **2,504 of 2,506 frames (99.9%)** |
| Hand found, all frames | 71.5% (outside the gesture the hand is often out of view) |
| Frames with two hands | 37 |
| Predicted handedness | 98.8% Right |
| Shared landmarker against a new one per video | identical on 4 videos (480 frames) |

## 4. Temporal features, version dyn-v1

One array per video: the annotated segment resampled by time to **32 steps × 104 values** (`float32`), plus `duration_s` and `detected_share`.

| Index | Values | Meaning |
|---|---|---|
| 0–62 | 63 | wrist-origin, palm-scaled coordinates (existing normalization) |
| 63–95 | 33 | existing geometry features |
| 96–97 | `move_x`, `move_y` | wrist position minus its first position, in palm sizes (x right, y down) |
| 98 | `palm_log_ratio` | log of palm size over the median; rises as the hand approaches |
| 99–101 | velocities | change per second of 96–98 |
| 102 | `detected` | 0: no hand at this step, and every other value is 0 |
| 103 | `right_hand` | predicted handedness |

Nothing is mirrored, so left and right movements stay different. Unlike the static inputs, left hands are therefore not flipped. The followed hand is the largest one first, then the nearest to where it was.

## 5. E8 interference

The application's own E8 recognizer, prediction conversion and command engine were run over every pilot frame, with a fresh engine per video. "During" means inside the annotated gesture.

| Per hand and frame | During (2,510) | Outside (2,159) |
|---|---|---|
| Accepted as a command gesture | **31.8%** | 19.4% |
| `no_gesture` | 0.7% | 2.9% |
| Uncertain (below 0.80) | 67.5% | 77.8% |
| Score below 0.5 | 42% | 55% |
| Score 0.5 to 0.8 | 25% | 23% |
| Score 0.8 to 0.9 | 9% | 7% |
| Score 0.9 and above | 24% | 15% |
| Median score | 0.63 | 0.46 |

Most accepted labels during movement: `three` 181, `ok` 166, `two_up` 137, `peace` 99, `palm` 92, `one` 72, `stop` 30. Outside: `palm` 211, `one` 59, `stop` 49.

| Commands the engine would issue | Result |
|---|---|
| Videos with a command during the gesture | **16 of 54 (30%)** |
| Videos with any command | 23 of 54 (43%) |
| Commands, during / outside | 17 / 7 |
| Videos where `stop` halted the robot | **4 of 54 (7%)**, 2 of them during the gesture |
| Longest run of `stop` frames in those 4 | 39, 13, 8 and 1 |

**Meaning.**

* Without a movement gate, about a third of dynamic gestures would also fire a static command.
* Holding back static commands while the hand moves would remove most of this.
* `stop` acts on one frame. **Requiring a few frames in a row would not solve it**: three of the four cases lasted 8 frames or more. The choice is between keeping the instant stop (and accepting that some gestures halt the robot) and ignoring `stop` while the hand is moving (which weakens the safety rule). That is your decision.
* E8 almost never answers `no_gesture` here, and uncertain frames do not count as a release, so a moving hand does not re-arm a repeat.

Per class the pilot has only 2 videos, too few to rank classes. Full figures: `artifacts/results/dynamic_pilot/report.json` (private).

This is not live accuracy: the videos are 1080p studio-style recordings at 30 fps, and the live camera runs at a lower resolution and about 15 processed frames a second.

## 6. Measured resources

Measured on this laptop while the archive was downloading.

| Measure | Value |
|---|---|
| Time per video, median (range) | 10.7 s (7.8 to 19.2) |
| MediaPipe per frame, mean | 63 ms |
| Decode and resize per frame, mean | 29 ms |
| Memory, main process / sandbox worker | 60 MB / 192 MB (sampled after each video, not peak) |
| Temporary disk in archive mode | one video, at most 27.5 MB |
| Landmarks per video, mean | 45 KB |
| Features per video, mean | 11 KB |

| Full set of 1,701 videos | Estimate from the pilot |
|---|---|
| Extraction time | about 5.3 hours |
| Landmarks | about 76 MB |
| Features | about 19 MB |

Video sizes in the pilot: 7.8 to 26.6 MB.

## 7. Commands (PowerShell, repository root)

```powershell
$env:PYTHONPATH = "src"

# 1. download (already done and VERIFIED; rerunning is safe and does nothing)
.venv\Scripts\python.exe scripts\download_dynamic.py

# 2. full extraction, about 5 hours, resumable, one temporary video at a time
.venv\Scripts\python.exe scripts\extract_dynamic.py --subset all

# repeat the pilot and its report
.venv\Scripts\python.exe scripts\extract_dynamic.py --subset pilot --fetch
.venv\Scripts\python.exe scripts\report_dynamic_pilot.py

.venv\Scripts\python.exe -m pytest tests\test_dynamic.py
```

Outputs: `data/processed/dynamic/{pilot,all}/` with `landmarks/`, `features/` (each split into `development/` and `sealed_test/`), `videos.csv` and `run.json`. Existing outputs are skipped, never overwritten. Keep the laptop plugged in and awake during extraction.

The archive path of the extractor was smoke-tested on a two-video archive, including resume and temporary-file removal. It has not yet run on the full archive.

## 8. Limitations

* 54 videos; per-class figures are anecdotal.
* The timing annotations are the authors'; they were not checked by eye.
* Handedness is MediaPipe's prediction; whether the videos are mirrored is not stated by the authors.
* No "no dynamic gesture" examples exist yet beyond the frames outside each segment.
* Gesture names are still unknown.

## 9. Recommendation for Task 05

1. Confirm the archive is `VERIFIED`, then run the full extraction.
2. Check every video produced output; report detection rates per class and participant for **train and validation only**.
3. Build the training set from train and validation participants; leave `sealed_test/` unopened.
4. Define "no dynamic gesture" examples: windows outside the annotated segments, plus our own recorded everyday hand movements (with consent).
5. From train participants' wrist speed, measure whether a movement gate can separate moving from still hands, and how many `stop` detections it would affect.
6. Before that task ends, decide the `stop` question in section 5 and get the class names (Fig. 2 of the authors' paper).

No model training in Task 05; baselines come after the dataset is frozen.
