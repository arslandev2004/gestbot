# IEEE dataset audit and integration plan (2026-12-17)

This is an audit and a proposal. Nothing was trained, and no code, model, dataset, live behaviour or frontend was changed. Dataset archives were **not** downloaded.

How each fact was obtained is marked: **[checked]** measured or read directly from the files, **[page]** stated by a published page, **[unknown]** not established.

## 1. Summary

| | Dynamic gestures (Dataset A) | "Virtual Reality" gestures (Dataset B) |
|---|---|---|
| Real dataset on this computer | no | no |
| Free to download | **yes** (Zenodo copy, CC BY 4.0) | **no** (IEEE DataPort subscription) |
| Content | 1,701 videos [checked] | CSV hand measurements [page] |
| Labels known | 27 numbered classes, **no names** | **none** |
| Fits the one-webcam application | yes, with a new temporal model | **not on present evidence** |
| Recommendation | go ahead | put on hold until the file is inspected |

## 2. Repository audit

| Area | State |
|---|---|
| Data | `data/raw/`: HaGRID sample zip (1.0 GB) and extracted folder; `data/processed/`: manifest, landmarks, frozen splits (105 MB). No file of either IEEE dataset in the project or in the Downloads folder |
| Models | `artifacts/models/` (451 MB): Random Forest baseline and E1–E8, SVM, KNN, MLP. Deployed: E8, pinned by checksum in `configs/live_recognition.json` |
| MediaPipe | HandLandmarker (full) 0.10.35, up to 2 hands, in a no-network Windows sandbox. Live camera uses VIDEO mode (`detect_for_video`); HaGRID extraction used IMAGE mode |
| Features | 63 coordinates, wrist origin, palm scale (`features/normalization.py`) + 33 geometry features; left hands mirrored: 96 inputs |
| Scripts | extraction, splits, training, experiments, SVM/KNN, MLP, comparison, benchmarks |
| Backend | `camera_session` → `recognition_service` → `command_service` → `robot_state_service`; FastAPI with `/ws/events`, `/ws/video` |
| Frontend | React; draws the state it is sent. No model choice anywhere |
| Robot commands | 18 static gestures → 18 actions (`configs/gesture_commands.json`); only `stop` is one-frame |
| Documentation | `docs/`; backup `gestbot-backups/gestro-20261216-173539` with manifest, checksums and restore notes |

**The backup is older than the current work.** The Task 02 and MLP changes are uncommitted and are not in it. Commit or back them up before Task 04.

## 3. Provenance and licensing

### Dataset A

| Item | Finding |
|---|---|
| Title | Dataset for Dynamic Hand Gesture Recognition Systems [page] |
| DOI | 10.21227/43mn-bb52 [page] |
| Authors | Fronteddu, Porcu, Floris, Atzori (University of Cagliari). The Zenodo record lists the last three only |
| Sources | [IEEE DataPort](https://ieee-dataport.org/documents/dataset-dynamic-hand-gesture-recognition-systems) (subscription); [Zenodo record 16040322](https://zenodo.org/records/16040322) (open), named on the IEEE page |
| Licence | CC BY 4.0 (Zenodo record metadata) [checked]: reuse with attribution |
| Paper | *Computer Networks* 205, 108781 (2022), DOI 10.1016/j.comnet.2022.108781. Not read (access refused) |

The videos show identifiable volunteers. Keep frames out of Git and out of reports unless the licence attribution and the university's ethics rules are satisfied.

### Dataset B

| Item | Finding |
|---|---|
| Title | Virtual Reality Gesture Recognition Dataset [page] |
| DOI | 10.21227/kyzx-m451 [page] |
| Authors | Eklund, Siniosoglou, Triantafyllou, Liatifis, Pliatsios, Lagkas, Argyriou, Sarigiannidis (2023) |
| Sources | [IEEE DataPort](https://ieee-dataport.org/documents/virtual-reality-gesture-recognition-dataset); the [TERMINET project page](https://terminet-h2020.eu/virtual-reality-gesture-recognition-dataset/) only links back to it |
| Licence | "Creative Commons Attribution" shown; files still need a subscription |
| Funding | EU Horizon 2020, grant 957406 (TERMINET) [page] |
| Linked paper | a federated-learning fairness study, DOI 10.1109/TCBB.2023.3269767. Not read |

**Provenance is weak.** No page states the capture device, the number of people, the gesture names, the units or the column names. Nothing read shows the data came from virtual-reality hardware: it is described as distances a specialist measured. The TERMINET page even opens with text about a smart house.

## 4. Actual structures

### Dataset A: `hand_gesture_dataset_videos.zip` [checked: archive index read remotely]

```
hand_gesture_dataset_videos/
  class_01 … class_27/
    User1_ … User9_, User10_ … User21_/      (note the trailing underscore)
      User1_1.avi  User1_2.avi  User1_3.avi
```

Also in the Zenodo record: `hand_gesture_timing_stats.csv` (567 rows: class, user, start/end frame and duration of each of the 3 takes), `Info.docx`, `stats_gestures.xlsx`. IEEE DataPort additionally offers 27 PNG-frame archives of about 9 GB each (about 245 GB in all); they are not needed.

| Property | Value | Basis |
|---|---|---|
| Videos | 1,701 | every entry counted |
| Balance | 63 per class, 81 per participant, 3 per class and participant | every entry counted |
| Participants | 21 | folder names |
| Video | AVI, Motion JPEG, 1920×1080, 30 fps, 120 frames (4.0 s), one stream | headers of **54 sampled videos**, all identical; not all 1,701 |
| File size | 5.2 / 12.5 / 27.5 MB (min / median / max) | archive index |
| Annotation | gesture start and end frame per take; no landmarks, no boxes | timing CSV |
| Gesture part of a clip | 0.23 s to 3.97 s, median 1.03 s | timing CSV |

### Dataset B [page only, file not seen]

`Dataset_Files.7z` (3.92 MB) holding `gestures_s_split0.csv`, `split1.csv`, `split2.csv`, described as three federated "nodes". Rows are described as hand gestures and columns as distances. The page says "five rows, each representing a different hand gesture"; whether that means five classes or literally five samples is **[unknown]**.

## 5. Gesture class inventories

**HaGRID (in use):** `call, dislike, fist, four, like, mute, ok, one, palm, peace, peace_inverted, rock, stop, stop_inverted, three, three2, two_up, two_up_inverted, no_gesture`.

**Dataset A:** `class_01` to `class_27`. **No source read gives the names** (Info.docx, the workbook, the IEEE page, Zenodo and the authors' GitHub repository were checked). They are shown in Fig. 2 of the paper. A search summary says classes 1–25 follow the NVIDIA dynamic gesture set and 26–27 are "previous/next video"; that has not been verified. Mean gesture duration per class [checked]:

| Duration | Classes |
|---|---|
| under 1 s | 01–09, 11, 16, 19, 22 |
| 1–1.4 s | 10, 17, 18, 23, 26, 27 |
| 2.7–3.1 s | 12–15, 20, 21, 24, 25 |

**Dataset B:** unknown. Class distribution, participants, missing values and data quality: **not auditable without the file**.

## 6. Sizes and storage

Free space on C: **38 GB** [checked, 2026-12-17].

| Item | Size |
|---|---|
| Dataset A video zip | 22,909,383,561 bytes (21.3 GiB; 23.0 GB unpacked). IEEE's "21.34 GB" is the same file in binary units |
| Per class inside the zip | 0.83–0.88 GB |
| Dataset A landmarks, estimated | under 0.5 GB for all 204,120 frames |
| Dataset B | 3.92 MB compressed |

| Strategy | Peak extra disk | Notes |
|---|---|---|
| **Keep the zip, read one video at a time** (recommended) | about 23.5 GB, leaving about 14 GB | originals kept, MD5 checkable, repeatable |
| Fetch one video at a time over HTTP, delete after use | under 1 GB | works (tested on headers); no local original, transfers 23 GB per full run |
| Unpack the zip | about 46 GB | **does not fit** |

Classes can be processed one at a time without downloading everything: the zip supports reading single entries. There are no per-class video archives.

## 7. VR feature compatibility

The page describes 9 distances: each fingertip to the palm (5) and neighbouring fingers (4). Our geometry features already include similar quantities (`wrist_*_tip`, `tips_*`), computed from MediaPipe landmarks.

| Requirement to reuse Dataset B | State |
|---|---|
| Definition of "palm" point and exact pairs | unknown |
| Units, and how to scale them to a webcam hand | unknown |
| Capture device and accuracy | unknown |
| Gesture names that could drive a robot command | unknown |
| Enough samples per class | unknown |

**Conclusion: not compatible on present evidence.** Similar-sounding distances are not the same feature. Do not merge it with HaGRID or feed it to E8. If the file turns out to have named classes and definable distances, it could be an *offline* study (train and report on its own features). It should enter the live application only if webcam landmarks can reproduce its columns, checked numerically. It would then recognise static poses, which E8 already does.

If the supervisor expects a working "VR" branch, a different dataset may be needed; that is a change of the selected datasets and needs approval.

## 8. Dynamic video processing strategy

**Pipeline** (one video in memory at a time):

1. Read the entry from the zip to a temporary file (at most 28 MB), open with OpenCV, delete afterwards.
2. Downscale each frame to 640×360 (near the live 640×480), run the sandboxed MediaPipe.
3. Save per frame: landmarks, world landmarks, handedness, score, presence, timestamp. No images.
4. One `.npz` per video; skip finished ones, so a stopped run resumes.

**Run time:** 204,120 frames. At the speeds this project has measured before (30–110 ms a frame) that is roughly **2 to 6 hours**, not measured on these videos. A pilot must measure it, and must also choose between VIDEO mode (as live) with tracking reset between videos and IMAGE mode.

**Temporal features.** The current normalisation puts the wrist at the origin, which **removes hand movement**. A swipe left and a swipe right would look alike. A new module (existing extraction unchanged) should give, per time step:

| Part | Values |
|---|---|
| Hand shape: the existing 96 inputs | 96 |
| Wrist position relative to the segment start, in palm units | 2 |
| Palm size relative to the start (push and pull) | 1 |
| Change per step of the three above | 3 |
| Hand detected | 1 |

* Segment with the annotated start and end frames; resample by **time** to 32 steps and add the duration, so a 30 fps recording and a 15 fps webcam look alike.
* Do **not** mirror the movement of left hands: it would swap left and right.

**Classifier, in stages:**

1. Baseline with what is installed: the flattened sequence or summary statistics into Random Forest, SVM and MLP.
2. Only if that is not enough: a small GRU or temporal CNN. This needs PyTorch (CPU), a new dependency to approve.

**Evaluation.** Split by participant (proposed 13 train / 4 validation / 4 sealed test, seed 42); all takes of a person stay together. Choose settings by participant-grouped cross-validation. With 63 videos per class and 4 test people, expect wide uncertainty.

**Negatives.** The robot also needs "no dynamic gesture". Frames outside the annotated segments give some; ordinary hand movement from our own webcam recordings (with consent) is also needed.

## 9. Proposed architecture and routing (not built)

```mermaid
flowchart LR
  C[webcam] --> M[MediaPipe landmarks] --> G{hand moving?}
  G -- still --> S[E8 static, unchanged]
  G -- moving --> B[buffer until movement ends] --> D[dynamic model]
  M -- every frame --> S2[stop check]
  S --> E[command engine]
  D --> E
  S2 --> E --> R[virtual robot]
```

* **One interface, no selector.** The gate decides; the user just gestures.
* **Gate:** smoothed wrist and fingertip speed in palm units per second, with separate start and end thresholds (hysteresis) and minimum and maximum segment lengths. All values come from validation videos and development trials.
* **While moving**, static commands are held back. A finished segment gives at most one command.
* **Same safety rules** for both paths: Stop latches, only Resume releases, release is needed after Resume, cooldown applies.
* **VR features** have no path: a webcam cannot currently produce them.

**Feasible, not yet proven.** The main risk: many dynamic gestures pass through an open hand, which E8 may read as `stop` on a single frame. Stopping is the safe direction, so keep the rule and **measure** first: run E8 over the dynamic videos and count static commands, `stop` especially. That test needs no training and should come before any routing code.

**Commands.** All 18 robot actions already belong to static gestures. Once the class names are known, pick a small set of dynamic gestures (for example 6–8) and either give them existing actions or add new ones. That is your decision.

Where it would plug in later: a second model in `model_service`, the gate in `recognition_service`, one new entry point in `command_service`.

## 10. Hardware feasibility

| Resource | Assessment |
|---|---|
| RAM 16 GB | comfortable: one video at a time; all sequences together are under 100 MB of features; the server measured about 210 MB |
| Disk 38 GB | feasible with the zip kept and nothing unpacked |
| CPU (i5-1135G7, no GPU used) | baseline models train in minutes; extraction is the long step; a small GRU is realistic |
| Live speed | earlier runs processed about 15 frames a second; the dynamic model runs once per gesture, the gate costs almost nothing. Not measured together |

## 11. Files created or modified

Only this file. Temporary downloads went to a scratch folder outside the project: Zenodo's record, `Info.docx`, the timing CSV, the workbook, the archive index (about 0.4 MB) and the first 32 KB of each of 54 videos, read into memory. No archive and no whole video was downloaded.

## 12. Risks and open questions

| Risk or question | Effect |
|---|---|
| Class names not available in anything read | blocks command mapping; read Fig. 2 of the paper or ask the authors |
| Dataset B needs a subscription | ask whether your university has IEEE DataPort access, or email the authors |
| Dataset B may be only a handful of rows | it could not support any model |
| False `stop` during movement | may make dynamic control unusable; measure first |
| 21 participants, one recording setup | weak generalisation to your webcam; own test recordings needed |
| Videos are at 1080p, webcam at 480p | resize and check detection rates |
| Downloading 23 GB | needs time and leaves about 14 GB free |
| Uncommitted Task 02 and MLP work | commit before new work starts |
| This task and the MLP task were both numbered "Task 03" | renumber in your records |

## 13. Task 04 recommendation and commands

**Task 04: Dataset A only — download, verify, pilot extraction and the false-command measurement. No training.**

1. Commit the current work (your approval needed), then re-check disk space.
2. Download and verify the zip.
3. Get the class names.
4. Pilot: one video per class and participant subset; measure detection rate, time per frame, size.
5. Run E8 over the pilot and count static and `stop` detections during movement.
6. Full landmark extraction, then freeze the participant split.

In parallel, try to obtain Dataset B's file (4 MB) and decide on it then.

Commands that work now (PowerShell, repository root). The download is **not** to be run until you approve it:

```powershell
git status --short
(Get-PSDrive C).Free / 1GB

New-Item -ItemType Directory -Force data\raw\dhg
curl.exe -L -C - --retry 20 --retry-delay 5 -o data\raw\dhg\hand_gesture_dataset_videos.zip https://zenodo.org/api/records/16040322/files/hand_gesture_dataset_videos.zip/content
(Get-FileHash data\raw\dhg\hand_gesture_dataset_videos.zip -Algorithm MD5).Hash
# expected: B01233F176D0E8E51643DD3CD8B571D5

curl.exe -L -o data\raw\dhg\hand_gesture_timing_stats.csv https://zenodo.org/api/records/16040322/files/hand_gesture_timing_stats.csv/content
curl.exe -L -o data\raw\dhg\Info.docx https://zenodo.org/api/records/16040322/files/Info.docx/content
```

`data/raw/` is ignored by Git. The extraction and measurement scripts do not exist yet; writing them is part of Task 04.
