# Category 1 progress

Status values: **Pending**, **In progress**, **Done** (only with evidence).

| # | Deliverable | Phase | Status | Evidence |
|---|---|---|---|---|
| 1 | Initialize Git repository and modular project structure | 1 | Done | Structure committed (`df53e93`) |
| 2 | Configure Python 3.11 virtual environment | 1 | Done | `.venv` runs Python 3.11.9 (checked 2026-12-09) |
| 3 | Install and verify dependencies | 1 | Done | `pip check` clean, verification script passed, installed versions match `requirements.lock.txt`, 64 tests passed (2026-12-10) |
| 4 | Download and validate IEEE DataPort dataset | 2 | In progress | HaGRID substitute downloaded and validated (SHA-256 matches Hugging Face). **Pending: supervisor approval** to replace the IEEE DataPort dataset |
| 5 | Document dataset classes, license and distribution | 2 | Done | [dataset.md](dataset.md): classes, distribution and licence for HaGRID; open licence questions listed there |
| 6 | Implement OpenCV webcam capture | 3 | Done | Webcam capture verified: owner's screenshot shows feed, title, FPS, resolution and camera number; about 30 FPS, 0 failed reads, closed by key |
| 7 | Implement MediaPipe hand landmark detection | 3 | Done | Live detection works in the sandbox; owner's screenshot shows two hands with numbered landmarks and skeletons. Dataset-wide extraction is Phase 4 |
| 8 | Implement reusable feature normalization | 3 | Done | `features/normalization.py`, schema `wrist-palm-v1`, tests; approved by owner |
| 9 | Preprocess pilot dataset | 3 | Done | Pilot only: 152 hands, 113 feature vectors; full preprocessing is Phase 4 |
| 10 | Train baseline Random Forest classifier | 4 | Pending | |
| 11 | Generate initial evaluation metrics | 4 | Pending | |
| 12 | Initialize Overleaf report and project documentation | 4 | Pending | |

The phase numbers are an interpretation of the four-phase plan, not a stated requirement.

## Phase 2, Task 6: data quality verification (2026-12-10)

Reports: `artifacts/results/quality_summary.json` (counts, class distribution, thresholds, limitations). Rebuild with `python scripts/assess_quality.py`.

| Measure | Before | After (`status = include`) | Retained |
|---|---|---|---|
| Images | 31,833 | 31,832 | 99.997% |
| Hand instances | 38,884 | 38,883 | 99.997% |
| Target gestures | 31,832 | 31,832 | 100% |
| `no_gesture` | 7,052 | 7,051 | 99.986% |
| Participant IDs | 7,973 | 7,972 | 99.987% |
| Split groups | 7,970 | 7,969 | 99.987% |

- Status: 38,883 include, 1 review, 0 exclude. The review sample is a `fist`-folder image labelled `no_gesture`; it is not relabelled.
- 9,327 included hands carry at least one warning flag. All 8,633 hands under 32 px are kept.
- Six reviewed image links join six participant IDs into three pairs (7,973 IDs, 7,970 groups). The held sample is its participant's only image.
- Split by `split_group`, not by participant ID.
- 58 tests passed.

**Working thresholds (engineering choices, not dataset requirements):** extremely small: shorter side under 20 px; small: 20 to under 32 px; narrow or short: width or height under 20 px; possibly clipped: within 1 px of the image edge; elongated: width/height above 2.5 or below 0.4; dark or bright: mean grey below 40 or above 220; box boundary tolerance: 0.00001 of image size.

**Limitations:** participant-independent evaluation cannot be guaranteed, because unidentified overlaps may remain. Blur and label correctness were not assessed. The licence was checked later (see Task 8).

**Private files (not in Git):** the dataset, manifest, reports and `configs/same_person_links.json`. Back up the links file, because the assessment stops without it.

## Phase 2, Task 7: data visualization (2026-12-10)

Rebuild with `python scripts/visualize_dataset.py`. Output: `artifacts/results/visualizations/` (12 figures as 300 DPI PNG, 10 also as PDF, plus `chart_statistics.json`). Not in Git.

- Chart numbers reconcile with `quality_summary.json` (all 7 checks true); sample images use random seed 42.
- 64 tests passed.
- Figures 03 and 04 are photographs of identifiable people. Check the dataset license before putting them in a report.

## Phase 2, Task 8: documentation and final verification (2026-12-10)

- Created [dataset.md](dataset.md) and [phase3_handover.md](phase3_handover.md); updated `README.md`.
- Licence read: custom licence reworked from CC BY-SA 4.0, not Creative Commons. Trained-model status unresolved.
- Rerunning analysis, quality and visualization gave identical manifest, reports and PNG figures. Raw files match the ZIP.
- 64 tests passed.
- **Phase 2 tasks 1-8 are complete. Open: supervisor approval of the dataset.**

## Phase 3, Task 1: MediaPipe model setup (2026-12-10)

- `hand_landmarker.task` version 1 downloaded from Google Storage, 7,819,105 bytes, SHA-256 `fbc2a300...607cde1`, Apache-2.0.
- Smoke test (CPU, IMAGE mode): no hand in an empty image; hands found in 9 of 10 sample images; median 22 ms per image. Not an accuracy or detection-rate measurement.
- 87 tests passed; environment verification and `pip check` passed; lock file unchanged.
- HaGRID licence questions and supervisor approval of the dataset remain open.

## Phase 3, Task 2: webcam integration (2026-12-10)

- `vision/camera.py`, `vision/preview.py`, `utils/fps.py`, `configs/webcam.json`.
- Camera 0, 640x480: `msmf` 29.9 FPS measured, `dshow` 10.0 FPS although it reports 30. Default is `msmf`.
- Release and reopen succeeded; 0 failed reads. Indexes 1 and 7 could not be opened.
- Preview ran for 8 s, 241 frames, 29.9 FPS loop. **Pending: owner's visual check.**
- 113 tests passed (no camera needed for them).

### Task 2 owner verification (reported 2026-12-10)

Confirmed by the owner's screenshot: webcam feed, Gestro title, FPS, resolution and camera number. About 30 FPS, 0 failed reads, closed by a key press. **Not physically verified:** mirroring, camera light, window close button.

## Phase 3, Task 3: real-time hand detection (2026-12-10)

- VIDEO mode added to `HandLandmarker`; `vision/drawing.py`, `vision/pipeline.py`, `scripts/hand_preview.py`.
- 30 s live run, 606 timed frames (69 with no hand, 162 with one, 375 with two): 20.9 FPS processed, 30.1 FPS raw capture, inference median 33.8 ms, p95 48.7 ms, 0 failures. Model init 0.08 s, camera 0.91 s.
- 129 tests passed. **Pending: owner's visual check of landmarks, handedness and mirroring.**

MediaPipe warnings observed:
- `inference_feedback_manager`: a model without a single signature; feedback tensors disabled. Appears at load; inference works.
- `landmark_projection_calculator ... NORM_RECT without IMAGE_DIMENSIONS`: its source takes a fallback projection meant for square regions. Check on 12 dataset hands, original against square-padded image: landmark shift median 0.74 px, maximum 3.25 px (6.6% of hand size). This does not isolate the cause, and webcam frames and rotated hands were not tested separately.

### Task 3 visual evidence (owner screenshot, 2026-12-10)

Shows two hands with 21 landmarks each and skeletons following the hands in the mirrored view, labels Left (0.99) and Right (0.94), 640x480, camera 0, 18.2 processed FPS, 94.8 ms for that single frame. The text overlay covers part of one hand. **Not confirmed:** no-hand and one-hand states, which physical hand got which label, landmark numbers, closing by Q/Esc or the window button, camera light. The preview was afterwards stopped from the terminal.

## MediaPipe usage telemetry (found 2026-12-10)

MediaPipe 0.10.35 sends metrics to Google (`play.googleapis.com/log` appears in its library). Google's [MediaPipe terms](https://developers.google.com/edge/mediapipe/legal/tos) say input images are not sent, but performance and utilization metrics are, including general characteristics of processed media. There is [no official opt-out](https://github.com/google-ai-edge/mediapipe/issues/6291). This applies to every run so far. We did not inspect the traffic. **Owner decision pending:** accept, block the host, or change the MediaPipe version.

## Phase 3, Task 4: detection benchmark (2026-12-10)

Sample: 855 seed hands drawn by class and size from a fixed 15% pool of split groups (seed 20261210); with the other hands in those images, 1,069 hands in 848 images from 378 split groups. Those groups (4,067 included hands) must not enter the future test set; the list is private in `data/processed/benchmark_groups.json`.

Matching: one-to-one, landmark box against annotated box, IoU at least 0.3 and at least half of the landmarks inside.

| Method | Matched | Success | Reweighted to dataset mix | Median ms per call |
|---|---|---|---|---|
| Full image | 822 | 76.9% | 86.5% | 37.3 |
| Full image, square padded | 817 | 76.4% | 86.2% | 38.1 |
| Tight crop* | 466 | 43.6% | 48.6% | 31.1 |
| Crop +25%* | 736 | 68.9% | 76.8% | 32.5 |
| Crop +50%* | 879 | 82.2% | 87.9% | 34.0 |

\* needs the dataset annotation, so it is not possible live. Sample results, not full-dataset results, and not gesture accuracy.

| Shorter box side | Hands | Full image | Crop +50% |
|---|---|---|---|
| under 20 px | 170 | 21.8% | 48.2% |
| 20 to under 32 px | 213 | 68.1% | 78.4% |
| 32 to under 48 px | 289 | 91.0% | 88.9% |
| 48 px and over | 397 | 95.0% | 94.0% |

- Of 247 full-image misses, a +50% crop recovered 109; 111 hands were missed by every one of the 8 methods.
- Square padding changed success by at most 1.5 points.
- The method ranking holds for IoU limits 0.1 to 0.4; at 0.5 the full image and +50% crop are level (67.9% and 67.5%).
- Failure photographs were not reviewed yet (object holding and lighting by eye are unassessed).
- **Recommendation, awaiting approval:** full-image IMAGE mode on the original image; no crop recovery in the main feature set.
- 145 tests passed. Run: `python scripts/benchmark_detection.py`, then `python scripts/report_benchmark.py`.

## Phase 3, Task 5: feature extraction and normalization (2026-12-10)

Full-image extraction strategy approved by the owner. Telemetry: see [privacy.md](privacy.md); dataset inference now runs without network access.

**Features (`features/normalization.py`, schema `wrist-palm-v1`):** x*W, y*H, z*W (z is [documented](https://developers.google.com/edge/api/mediapipe/swift/vision/Classes/NormalizedLandmark.html) as scaled like x); subtract the wrist; divide by the mean wrist-to-knuckle distance (landmarks 5, 9, 13, 17); flatten to 63 float32 values x0, y0, z0 ... z20. No rotation, no mirroring. Handedness is metadata.

**Pilot:** 152 benchmarked hands (151 images, 8 per label): 113 feature vectors, 39 not detected, outcomes identical to the benchmark for all 152. Left 56, Right 57. Private outputs: `data/processed/pilot_*`, `artifacts/results/features/`.

| Largest feature change per hand (palm units) | Median | p95 |
|---|---|---|
| Landmarks shifted and rescaled | 0 | 0 |
| Same image, square padded | 0.0001 | 0.055 |
| Same image, VIDEO instead of IMAGE (24 hands) | 0.128 | 0.651 |
| Aspect correction left out | 0.190 | 0.428 |

- **Inverted classes are back-of-hand views, not upside-down hands.** In all 43 detected stop, peace and two_up hands (plain and inverted), fingers pointed up and the index/pinky order flipped with the view. So a right-hand inverted gesture resembles a left-hand plain one in x and y. This corrects the earlier assumption.
- **Open question for training:** compare, on validation data only, (a) these 63 features, (b) mirroring left hands using MediaPipe handedness, (c) handedness as an extra feature.
- **VIDEO against IMAGE:** palm size differed by a median 4.5% (p95 14%) on repeated still frames. Check live accuracy against this.
- Scale references: mean of 4 knuckles and middle knuckle alone behaved alike; maximum distance varies with pose (class medians 1.37 to 2.22 palms).
- No claim is made about classification accuracy.

### Task 5 webcam privacy verification (2026-12-10)

Task 5 features approved by the owner. `scripts/hand_preview.py` now runs MediaPipe only in the no-network sandbox; details in [privacy.md](privacy.md). The camera cannot be opened inside the sandbox, so frames are piped to it.

90 s live run, 640x480: 1,335 frames, 0 failed reads, 0 inference failures, 302 valid and 0 invalid feature vectors.

| Measure (ms unless stated) | Mean | Median | p95 |
|---|---|---|---|
| Inference inside the worker | 37.9 | 37.1 | 56.3 |
| Pipe and serialization overhead | 2.9 | 2.7 | 4.6 |
| Detection plus drawing | 46.8 | 45.9 | 68.5 |

Processed 14.7 FPS. Earlier unisolated runs gave 20.9 and 27.4 FPS (median inference 33.8 and 18.2 ms). Scenes and laptop load differed, so the sandbox's own effect on inference is **not measured**; it looks slower and should be checked.

184 tests pass inside the sandbox (`python scripts/run_tests_isolated.py`). `test_realtime.py` runs in a separate process because loading the model from both real-model test files in one sandboxed process crashes (Windows 0xc0000008, cause unknown). **Pending:** owner's visual check of the sandboxed preview.

## Phase 3, Task 6: integration (2026-12-10)

- **Privacy:** MediaPipe now refuses to start outside the sandbox; the three dataset scripts moved to the sandboxed worker. A 40-image rerun matched the earlier benchmark in all 408 comparisons; the pilot again gave 113 vectors.
- **Test crash:** in the sandbox, replacing the process's error-stream handle between model sessions crashes MediaPipe (0xc0000008): 2 of 2 runs with the swap, none without in 20 cycles. pytest's default capture does this and crashed 1 of 2 runs. Fixed with `--capture=sys`; the two-process workaround is gone. That MediaPipe keeps the old handle is our inference.
- **Tests:** sandbox 194 passed, 2 skipped (outside-only checks); plain pytest 192 passed, 4 skipped (real-model).
- Feature files now carry a schema and an extraction fingerprint.

Synthetic benchmark (`scripts/benchmark_isolated.py`, noise frames without hands, 3 runs of 300 frames):

| Per frame, medians of the 3 runs (ms) | VIDEO | IMAGE |
|---|---|---|
| Inference in the worker | 16.3 / 21.1 / 17.4 | 18.0 / 17.0 / 17.0 |
| Pipe overhead | 1.7 / 2.2 / 2.6 | 2.3 / 2.3 / 2.2 |

Normalization: 0.028 ms per hand. Neither power-throttling settings nor idle gaps between frames changed inference clearly. The 36 ms for no-hand frames in the 90 s live run remains **unexplained**; this is not evidence that the sandbox caused the lower FPS.

**Handover:** [phase4_handover.md](phase4_handover.md). **Open:** supervisor approval of HaGRID, redistribution of models and derived data, physical check of the preview.

### Sandboxed preview run during Task 6 (2026-12-10, from the program's own statistics)

34.5 s, closed with the window button: 22.0 FPS, inference median 30.2 ms in the worker, pipe overhead median 2.1 ms, 262 / 153 / 305 timed frames with 0 / 1 / 2 hands, 793 valid feature vectors, 0 failures, network blocked, no worker process left. So the 14.7 FPS of the 90 s run is not a fixed property of the sandbox; speed varies between runs. **Visual checks (handedness, alignment, mirroring, numbering, Q/Esc, camera light) await the owner's confirmation.**

## Phase 3 approval (2026-12-10)

The owner reviewed and approved the Phase 3 implementation.

**Visual evidence, as described by the owner from a screenshot:** two hands detected, landmarks correctly placed and numbered 0 to 20 on both, skeletons visible, handedness labels shown, 18.2 processed FPS, 85.6 ms inference for that frame, 640x480.

**Program statistics (not visual checks):** the sandboxed preview with numbering was closed with the window button; network blocked, no worker process left.

**Physical checks not established:** that each label matches the correct physical hand, mirrored behaviour, zero-hand and one-hand screen states, responsiveness, Q and Esc in the sandboxed version, and the camera light turning off.

## Phase 4, Task 1: landmark extraction (2026-12-10)

`scripts/extract_landmarks.py`, branch `phase4-ml`. Full original images, IMAGE mode in the no-network sandbox, one-to-one matching, `wrist-palm-v1`. Private outputs in `data/processed/landmarks/`; `checkpoint.sqlite` is both checkpoint and ledger.

- **Pilot:** 300 benchmarked images; 385 of 385 outcomes equal to the benchmark and 40 feature vectors identical to the Task 5 pilot. Worker killed once (replaced), whole run killed once (resumed without duplicates).
- **Full run:** 31,832 images (31,532 after the pilot) in 57.1 minutes, 9.2 images/s, 0 restarts, 0 image errors.
- **Hands:** 38,883 recorded = 32,936 features + 5,947 not detected (3,786 no detection, 1,797 only another hand found, 364 poor overlap). 0 ambiguous, 0 invalid, 0 errors.
- **Rate (detection, not gesture accuracy):** 84.7% overall, 88.4% for gesture hands, 68.0% for `no_gesture`. By shorter box side: under 20 px 22.5%, 20 to 32 65.3%, 32 to 48 88.2%, 48 and over 95.7%.
- **Features:** 32,936 x 63 float32. Split groups with at least one feature: 7,705 of 7,969. The 378 benchmark groups stay excluded from any test partition (3,358 of their hands have features).
- The owner approved these results and asked for Task 2.

## Phase 4, Task 2: feature dataset analysis (2026-12-10)

`scripts/analyze_features.py` (read-only, no inference). Outputs, all private, in `artifacts/results/feature_analysis/`. The six extraction files hash the same before and after.

- **Integrity:** 32,936 x 63 float32; no NaN or infinity; no duplicate sample IDs or identical vectors; labels equal the manifest; features rebuilt exactly from the stored landmarks; ledger equals checkpoint; fingerprints equal the current code, model and settings.
- **Geometry:** wrist is exactly zero, palm size 1.0, largest absolute value 4.714.
- **Statistics (3,358 development hands, 372 benchmark groups only):** constant `x0 y0 z0`; no other feature with std under 0.01; 82 of 1,770 pairs with |r| >= 0.95 (highest `y3`/`y4`, 0.9966). Nothing removed.
- **Classes:** gesture largest/smallest 1.07 before, 1.17 after; `no_gesture` 3.99 then 3.07 times the mean gesture class. No balancing.
- **Retention:** 7,708 of 7,972 participants and 7,705 of 7,969 split groups keep at least one hand.
- **Handedness (predicted, not verified):** Right 17,430, Left 15,506; 4.1% of scores below 0.8.
- **Caveats:** the development groups were sampled with rare and small hands over-represented, so their statistics are not a random sample of the dataset. Detection survivors lean towards larger hands. The extraction saved no per-run network log; isolation rests on the fail-closed design, the pilot's netstat check and a later `verify_isolation.py` run.
- **Tests:** plain 212 passed, 4 skipped; sandbox 214 passed, 2 skipped; `pip check` clean.

## Phase 4, Task 3: group split (2026-12-10)

The owner approved Task 2. `scripts/make_splits.py` (config `configs/split.json`, seed 42); module `dataset/splits.py`. Private outputs: `data/processed/splits/` and `artifacts/results/splits/`.

- **Algorithm:** `greedy-group-stratification-v1`. The 378 benchmark groups go to training first; the others, largest first with hash-of-seed tie order, go to the partition they bring closest to its targets (annotated and usable hands per label, hand-size bands).

| | train | validation | test |
|---|---|---|---|
| Usable hands | 23,059 (70.0%) | 4,937 (15.0%) | 4,940 (15.0%) |
| Annotated hands | 27,214 | 5,834 | 5,835 |
| Failed extractions | 4,155 | 897 | 895 |
| Images | 22,277 | 4,776 | 4,779 |
| Participants | 5,683 | 1,141 | 1,148 |
| Split groups | 5,682 | 1,140 | 1,147 |

- **Checks:** no group, participant, image or sample in two partitions; no identical file across partitions; the one look-alike pair spanning two split groups is inside a single partition; all 19 labels in every part.
- **Frozen:** a second run (different hash seed) confirmed identical files; different inputs or settings are refused.
- **Test protection:** `splits.load_partition` gives only train and validation; `load_final_test` needs `confirm_final_evaluation=True`. This is a software guard, not access control.
- **Caveats:** unknown participant overlaps may remain, so evaluation is not guaranteed person-independent. Under 20 px, detection success differs by partition (train 20.5%, validation 24.3%, test 30.4%); training holds the benchmark groups.
- **Tests:** plain 220 passed, 4 skipped; sandbox 222 passed, 2 skipped; `pip check` clean. No inference and no training.

## Phase 4, Task 4: Random Forest baseline (2026-12-10)

The owner approved Task 3 and training on all 19 classes. Details and reproduction: [model.md](model.md).

- **Pilot:** 1,498 training hands, 10 trees, all 19 classes; fit, probabilities and reload checks passed.
- **Full:** 23,059 hands, 100 trees, 11.1 s, peak 249 MB, 253,214 nodes, depth 24 to 37, 54.8 MB file. Retraining reproduced identical probabilities. Training-set accuracy 1.000 is resubstitution only.
- **Sandbox finding:** `n_jobs` above 1 fails there (Joblib needs a named pipe); one test is skipped for this.
- **Tests:** plain 236 passed, 4 skipped; sandbox 237 passed, 3 skipped; `pip check` clean.
- **Validation and test accuracy have not been measured.**

## Phase 4, Task 5: baseline validation (2026-12-10)

The owner approved Task 4. `scripts/evaluate_baseline.py`; full results and hypotheses in [model.md](model.md). No training, tuning, inference by MediaPipe or test access.

- **Validation:** accuracy 0.9615, macro F1 0.9587 on 4,937 hands; detection-aware 0.814 of 5,834 annotated hands.
- **Loader tightened:** `splits` now streams only the requested rows from `features.npz`; training rows verified unchanged by retraining.
- **Tests:** plain 244 passed, 4 skipped; sandbox 245 passed, 3 skipped; `pip check` clean.

## Phase 4, Task 6: candidate experiments (2026-12-10)

The owner approved Task 5. Eight candidates; details in [model.md](model.md). E4 (geometry) and E5 (mirroring) were supported and combined in E8: accuracy 0.9747, macro F1 0.9725, 24.7 MB. **E8 is recommended and awaits approval.** The test set is unused and the baseline is unchanged. The baseline subgroup report with gesture-only counts is `baseline_subgroup_metrics_v2.csv`.

## Phase 4, Task 7: live gesture classification (2026-12-10)

The owner approved Task 6 and selected E8 (`random_forest_exp_e8_v1`, threshold 0.80) as the provisional production candidate. E4 and the baseline are kept as fallbacks; nothing switches automatically. No training, no test-set access, no robot control.

- **Added:** `models/recognizer.py`, `vision/{live_recognition,guided,netcheck}.py`, `scripts/{live_recognition,verify_live_recognition}.py`, `configs/live_recognition.json`.
- **Model pinned:** SHA-256, transform fingerprint, class order and tree count are checked before the camera opens.
- **Offline against live interface:** 4,937 validation and 2,315 training hands (every 10th training image), largest probability difference 0.0, no label or rejection mismatch. This uses stored landmarks, so it does not cover webcam or VIDEO-mode differences.
- **Webcam smoke run:** 25 s, 220 timed frames, only 16 with one hand and 6 with two. 10.7 processed FPS; total per frame median 64 ms, p95 178 ms. Network blocked, no worker connection in 3 checks, camera released, worker exit 0.
- **Replay of validation photographs (not a webcam):** 460 frames, 12.0 FPS without camera, total median 87 ms, p95 127 ms.
- **Targets not met:** 20 FPS and under 100 ms at p95. Details in [model.md](model.md).
- **Tests:** plain 272 passed, 4 skipped; sandbox 273 passed, 3 skipped; `pip check` clean.
- **Longer webcam run:** 292 s, 15.6 FPS, total median 49 ms, p95 113 ms; 2 handedness flips in 2,091 frame pairs; closed by key press; camera released.
- **Pending: the owner's guided physical test** (0 trials recorded so far). No live accuracy has been measured.

### Performance investigation (2026-12-10)

The owner reviewed and approved the live implementation; Task 7 stays open for the physical test and speed.

- **No guided trial results exist:** no trial file was saved and the one guided session recorded 0 trials. No live accuracy has been measured.
- **Fix:** the 100 trees are called directly instead of through scikit-learn's job machinery. Probabilities identical on 4,937 validation and 23,059 training hands. Forest median in the pipeline 18.2 to 1.7 ms.
- **Replay, six rounds, one hand:** 10.2 to 14.0 FPS, p95 175 to 117 ms (no classifier: 15.0 FPS).
- **Webcam after the change:** 20 s with no hand, 28.2 FPS; not yet run with hands.
- **Added:** `scripts/benchmark_live.py`, camera-read and window timers, processor and memory readings.
- **Tests:** plain 279 passed, 4 skipped; sandbox 280 passed, 3 skipped; `pip check` clean. Details in [model.md](model.md).

### Final physical verification attempt (2026-12-10)

- **No guided trial files exist**, so there is no live accuracy and no webcam speed with hands since the forest change. Task 7 stays open.
- Saving was checked with simulated key presses (output outside the project, then deleted): the real script saves confirmed trials.
- CPU confirmed from Windows and the registry: 11th Gen Intel Core i5-1135G7.
- Background capture measured as a prototype only: about 13 to 20% more FPS; not implemented. Details in [model.md](model.md).

## Week 2, Task 1: design foundation (2026-12-10)

Design documents in [design/](design/README.md). The owner approved the decisions.

## Week 2, Task 2: backend foundation (2026-12-10)

Branch `weektwo`. Details: [backend/README.md](../backend/README.md), [backend_architecture.md](backend_architecture.md), [backend_api_contract.md](backend_api_contract.md), [backend_security.md](backend_security.md).

- **Built:** FastAPI app in `backend/` with health, readiness, status, model info, robot stop and resume, the `/ws/events` WebSocket, token and origin checks, and an adapter to the unchanged E8 recognizer. No camera, no frontend.
- **Smoke test on the real server:** E8 verified and loaded, ready about 3.4 s after launch, about 210 MB memory, status request median 2.5 ms (p95 3.5 ms, 200 requests), listening on 127.0.0.1 only, token absent from the log, clean shutdown. This is not recognition speed: no frames pass through the server yet.
- **Open:** the one-frame rule for `stop_inverted`; the camera and sandbox connection; how the browser receives the token. **Pending the owner's review.**

## Week 2, Task 3: React frontend foundation (2026-12-10)

Branch `weektwo`. Details: [frontend_architecture.md](frontend_architecture.md), [frontend_components.md](frontend_components.md), [frontend_testing.md](frontend_testing.md).

- **Built:** seven screens, responsive shell, light and dark themes, simulation mode in `frontend/`. Not connected to the backend; no camera.
- **Checks:** type check, lint, 34 tests and build passed; browser audit of 96 page checks with no findings. Screen reader and manual keyboard testing not done.
- **Open:** how the browser receives the backend token; `stop_inverted`; the camera session (planned as roadmap Task 3, still not built). **Pending the owner's review.**


## Week 2, Task 4: camera and live recognition (2026-12-10)

Branch `weektwo`. Details: [camera_integration.md](camera_integration.md).

- **Built:** one-at-a-time camera session in the backend, `/ws/video` preview, token paste form and live mode in the web app, backend serves the built app.
- **Measured:** about 30 FPS with the real webcam (hand presence not recorded) and 29 FPS on replayed validation images; predictions identical to direct E8 calls on 409 hand results.
- **Open:** only the safety stop acts on the robot; owner's physical gesture check; `stop_inverted`. **Pending the owner's review.**

## Week 2, Task 5: gesture control of Joint (2026-12-10)

Branch `weektwo`. Details: [robot_interaction.md](robot_interaction.md).

- **Built:** gesture mapping config, command engine (hold, cooldown, release, conflicts), full robot states with movement, rotation, speed, mute and idle timeout, animated Joint, Start and Pause buttons.
- **Owner changes:** fist is now an emergency stop; two_up rotates; four speeds up; three resumes from pause.
- **Open:** try with real hands and tune timings; one-frame rule for `stop_inverted`; whether fist should stop on one frame. **Pending the owner's review.**

- **Same day, owner revision:** 18 gestures now do 18 different actions; only the Stop gesture and button stop the robot (Palm says hello, Fist pauses).

## Week 2, Task 7: Testing Lab (2026-12-11)

Branch `weektwo`. Details: [testing_lab.md](testing_lab.md).

- **Built:** live, guided, dataset and manual modes, results with CSV and JSON export, an 18-action check. E8, the 0.80 threshold and the engine timings are unchanged; no training; the test set was not opened; no new dependency.
- **Checks:** Python 483 passed, 4 skipped; frontend 57 passed; type check, lint, build; browser audit with no findings.
- **Measured:** 36 validation images, 30 correct, 0 incorrect, 2 rejected, 4 missed. Replay through the real session: 5.4 FPS, p95 281 ms, with the processor throttled and loaded.
- **Finding, not changed:** a held gesture repeats after 5 uncertain frames. A fix is recommended and awaits approval.
- **Pending:** the owner's physical test (no live accuracy exists); supervisor and university approval for participants.

## Week 2, Task 8: SVM and KNN training (2026-12-11)

Full write-up: [docs/svm_knn_comparison.md](svm_knn_comparison.md). Validation only; sealed test untouched; E8 unchanged and still active (checksum verified before and after); nothing committed.

- Training-only pilot, then a 33-candidate grid (4 linear SVM, 9 RBF SVM, 20 KNN) on the 96 E8 inputs with a training-fitted `StandardScaler`.
- Best SVM (RBF, C=100, gamma=0.003): accuracy 0.9753, macro F1 0.9734, equal to E8 within the bootstrap interval; file 2.2 MB (E8 24.7 MB); median 4.2 ms (E8 8.2 ms).
- Best KNN (K=3, distance, Manhattan): accuracy 0.9607, macro F1 0.9572, clearly below E8.
- Confidence: E8's 0.80 does not transfer. Scores and thresholds were built from group-aware, training-only out-of-fold predictions. Both challengers separate right from wrong worse than E8 (score AUC 0.84 and 0.79 against 0.95); at about 93 % coverage wrong gesture commands were 53 (SVM), 73 (KNN) and 28 (E8).
- Recommendation: keep E8; the SVM is a credible candidate but needs better confidence handling and the final held-out evaluation, which needs approval.
- New: `models/svm_knn.py`, `scripts/pilot_svm_knn.py`, `scripts/run_svm_knn.py`, `configs/svm_knn.json`, `tests/test_svm_knn.py`. Models in `artifacts/models/svm_knn/` (private).
- Task 7 items still open: physical guided test, re-arm decision, idle-machine speed re-measure, supervisor approval for participants.

## Gesture command reliability (2026-12-16)

- **Fixed:** a held gesture repeating after uncertain or lost frames; a gesture held through Resume running at once.
- **Changed:** only Resume releases a stop (gesture release removed). New setting `release_ms` = 500, provisional.
- **Checks:** Python 477 passed, 4 skipped (sandbox tests); frontend 58 passed; type check and lint clean. Scripted frames only; no live webcam check. No training, no test-set evaluation, no model or data changes.

## Task 03: MLP and four-model comparison (2026-12-16)

Full write-up: [docs/mlp_comparison.md](mlp_comparison.md).

- MLP (96-128-19) selected by group cross-validation on training rows only; validation accuracy 0.9755, macro F1 0.9733, not distinguishable from E8.
- Recommendation: keep E8. The deployed model, existing model files and sealed test set are untouched.
- Checks: Python 484 passed, 4 skipped (sandbox tests).

## Task 04: dynamic dataset pilot (2026-12-17)

Full write-up: [docs/dynamic_pilot.md](dynamic_pilot.md).

- 54 pilot videos (no test participants): hand found in 99.9% of gesture frames; E8 would issue a command during 30% of dynamic gestures and `stop` halts in 7% of videos.
- New: `dynamic/` package, dyn-v1 temporal features, downloader, extractor, interference report. No training; E8 and the live application unchanged.
- The full archive was downloaded and verified (size and MD5 match Zenodo).

## Task 05 preparation (2026-12-18)

Prepared while the full DHG extraction was running (not touched). Nothing committed or pushed; no model trained; sealed-test data never opened.

- New: `src/gesturecontrol/movement/`, `configs/movement.json`, `scripts/analyze_dynamic.py`, `tests/test_movement.py`, [movement_detection.md](movement_detection.md), [task05_commands.md](task05_commands.md), [vr_dataset_investigation.md](vr_dataset_investigation.md), [report_content.md](report_content.md).
- Only the 54-video pilot was analysed (code check). Full-dataset verification, datasets and thresholds are **Pending** until the extraction ends.
- VR dataset: subscription required, 3.92 MB of CSV, five unnamed classes, no landmarks or video: not suitable.

## Task 06 preparation (2026-12-18)

Prepared while the DHG extraction was running (not touched). Nothing committed or pushed; no model trained; E8, the command engine and the robot are unchanged.

- New: `src/gesturecontrol/realtime/` (sequence buffer, router, classifier interface), `configs/realtime_dynamic.json`, `configs/dynamic_commands.json` (empty mapping), `tests/test_realtime_sequence.py`, `tests/test_realtime_router.py`, [realtime_architecture.md](realtime_architecture.md).
- Not connected to the application. No dynamic classifier exists: the placeholder returns "unavailable". All limits are provisional.

## Task 05 corrections and Task 06 readiness (2026-12-18)

Nothing committed or pushed; extraction, E8 and the command engine untouched; sealed test never opened; no model trained.

- **Decision:** STOP stays instant, also while the hand moves ([stop_safety_policy.md](stop_safety_policy.md)).
- **Movement analysis corrected:** the old "hit" counted a candidate already running at the window start; frames without a hand were counted as not moving; NaN input could corrupt the detector; `selection_score` crashed without usable videos; path length crossed gaps. Now `no_hand`, `stationary` and `moving` are separate, onset and carry-over are separate, validation is measured once for the chosen setting. See [movement_detection.md](movement_detection.md). Pilot numbers are a code check only.
- **Pipeline:** `complete` needs `run.json`, a ledger row per output and an empty `tmp/`; stored features are recomputed on a sample; datasets are staged and never overwritten; reports are not replaced without `--overwrite-reports`; outputs cannot be written into extraction folders.
- **Plan:** [dynamic_classifier_plan.md](dynamic_classifier_plan.md) (RF, SVM, MLP, participant-grouped evaluation, calibration, threshold, one-time test). Training is **Pending** until the extraction and Task 05 analysis are done.

## Task 06 checklist (2026-12-18)

Decisions approved: metrics set, train-CV / validation checks / freeze / refit on train + validation / one sealed-test run, Random Forest, SVM and MLP only, `class_01` to `class_27`, STOP instant. [task06_checklist.md](task06_checklist.md) lists the gate (nothing is trained until the extraction, Task 05 and the dataset freeze are done) and every implementation and documentation item. All items are **Pending**.

## Task 07 — runtime diagnostics (standalone, uncommitted)

Added `src/gesturecontrol/diagnostics/` (thread-safe `Diagnostics`, `DiagnosticsSnapshot`, `RecognitionMode`) and `tests/test_diagnostics.py`, plus `docs/runtime_diagnostics.md`. Reuses the grabber's frame numbers and `perf_counter` capture stamps; unmeasured values are `None`. Not connected to the backend. No extraction, E8, movement, command-engine or dependency changes.

## Task 08 — architecture audit and graduation documentation (documents only, uncommitted)

Added `docs/architecture_audit.md` (pipeline diagram, component register with integrated / isolated / pending status), `docs/integration_readiness.md` (exact hooks, blockers B1 to B8, order), `docs/report_latex/` (chapters 3 to 5 and an experiment-template appendix as LaTeX-ready sections, plus an evidence index) and `docs/report_templates/` (blank CSV headers). No code, configuration, extraction, E8 or command-engine change; nothing trained; no webcam or sandbox worker started; the existing report did not exist, so nothing was overwritten.

## Task 10 — dynamic feature quality and architecture review (documents and analysis outputs only, uncommitted)

Investigated dyn-v1 on 663 finished training videos (classes 1 to 17). Findings: 61% of segments have fewer than 32 frames; every non-initial zero velocity (4,425 steps, with 663 first-step zeros = 24.06% of steps) is a repeated frame; all 69 extreme velocities (above 20 palm/s) are in short segments and inflated by the step interval, most are real fast motion; the default wrist-speed detector labels only about 20% of frames of classes 13 to 15 as moving. New: `docs/dynamic_feature_quality_review.md`, `docs/dynamic_architecture_recommendations.md`, `docs/task06_experiment_plan.md`; analysis scripts and outputs in `artifacts/results/dynamic_quality/`. dyn-v1, extraction outputs, E8, the command engine and the application were not changed; no model trained; no sealed-test or validation file opened.

## Task 11 — dyn-v2 preparation (experimental, separate, uncommitted)

New package `src/gesturecontrol/dynamic_v2/` (schema, features, activity, scaling, background, evaluation), `configs/dynamic_v2.json` (provisional), tests `tests/test_dynamic_v2_{features,activity,background}.py`, docs `docs/dyn_v2_design.md` and `docs/dynamic_background_data.md`, updates to the experiment plan and recommendations, and a guarded read-only smoke check in `artifacts/results/dynamic_v2_smoke/` (801 finished training videos, 0 failed; short segments: zero-velocity steps 36.4% in dyn-v1, 0% in dyn-v2). dyn-v1, extraction, E8 and the command engine were not changed; nothing trained or tuned; no sealed-test data opened; no worker or webcam started; no recording made.

## Task 12 — dynamic model experimental readiness (framework only, uncommitted)

Added `dynamic_v2/{experiment,readiness,reporting}.py`, `scripts/check_dataset_readiness.py`, `scripts/report_dyn_comparison.py`, `tests/test_dynamic_v2_experiment.py`, `docs/dyn_experiment_framework.md`, `docs/dyn_v2_realtime_requirements.md`, blank templates in `docs/report_templates/` and a guarded metadata-only readiness run in `artifacts/results/dynamic_readiness/` (869 finished training files; stored dyn-v1 features equal recomputed in all; 22 schema checks pass). Defined four conditions (dyn-v1, dyn-v2, without finger, without orientation) x RF/SVM/MLP with identical folds, seed and preprocessing. No model trained; no results; sealed test and validation contents not opened; dyn-v1, extraction, E8, command engine and the application unchanged.

## Task 13 — final dataset preparation readiness (documents only, uncommitted)

Added `docs/dhg_class_names.md` (names NOT verified: the authors' manuscript host refused access, Zenodo gives numbers only; classes stay `class_NN`), `docs/proposed_dynamic_command_mapping.md` (rules and empty table; `configs/dynamic_commands.json` unchanged and empty), `docs/background_consent_template.md` (protocol review and a consent form draft for supervisor review), `docs/dataset_freeze_review.md` (required counts 1,053 / 324 / 324, ten review findings, schema hashes to record) and `docs/task05_final_verification_checklist.md`. No code, data, extraction output, E8, command engine or application was changed; nothing trained; no sealed-test content read.

## Task 05 final audit (read-only, uncommitted)

`scripts/audit_task05.py` and `docs/task05_final_audit.md`: 8 of 10 checks PASS (datasets, participant separation, sealed test untouched by the audit, schema, dyn-v1/dyn-v2 compatibility, manifest and archive MD5, thresholds from train only, locations); 2 FAIL (freeze tool not yet written; background windows lack provenance). No training, no feature file or extraction output modified, no sealed content opened, E8, command engine and application untouched.

## Task 13 (second) — freeze tool, background provenance, preregistration (uncommitted; nothing frozen, trained or run)

Added `dynamic_v2/freeze.py`, `scripts/freeze_dynamic_dataset.py` (`--dry-run`, `--freeze`, `--verify`; refuses overwrite; sealed files listed only), `scripts/build_background_candidates.py` and its output `artifacts/results/dynamic_background/` (544 candidates, all unverified), `apply_review` in `background.py`, `configs/dynamic_models.json` and `docs/dynamic_training_protocol.md` (preregistration), `docs/background_recording_protocol.md`, tests (`test_dynamic_v2_freeze.py` 11, `_background_candidates.py` 2, `_prereg.py` 2). Class names still unverified (authors' repository has none); `docs/dhg_class_names.csv` is an empty template. The real freeze has NOT been written; dry run on the real data passed. No data, extraction output, E8, command engine or application changed.

## Task 14 — final freeze (2026-12-18)

Decisions approved: G3, nested participant-based CV with a 4-fold inner loop, one validation comparison of the 12 configurations, 544 DHG candidates stay unverified, class identifiers stay `class_NN`, no training authorized. Preregistration finalised with dated ceilings (R2 background false-activation <= 0.05, R3 wrong-command <= 0.05, primary rule R2 then R3), validation restrictions documented, plan hash `015fc02bee7243a3` verified.

* Local commit (not pushed): `c68437fd3c51cbb9bfc46eee501d04b136dd84b4`, code and configs hashed by the freeze; full suite 706 passed, 4 skipped.
* Freeze written once, read-only: `data/processed/dynamic/all/dataset_freeze.json`, manifest hash `70a19ea56a825212709ad2e32bacdcb1053e8616dbb28c2150e19d6443c85e2c`; independent `--verify` identical; a second freeze refused; five development files and the datasets cross-checked with `sha256sum`. Sealed test: 324 + 324 files listed by name and size only, contents not opened.
* Schema hashes: dyn-v1 `832f312a7c53bb0d`, dyn-v2 `120b147924d7727c`. Background manifest sha256 starts `ff4ddf6fceb9e65b` (544 unverified candidates; 120-window review sheet kept; no recordings made).
* Caveat: Git may convert line endings on a fresh checkout (autocrlf warnings), which would change source-file hashes; verify on this working copy.

## Task 15 — preflight and benchmark (2026-12-18; no model trained, nothing committed)

Preflight passed (plan hash, freeze verify identical, participant separation, resources). 27-class scope versioned in `configs/dynamic_models_scope27.json` (original plan and freeze unchanged). Benchmark on training participants: full nested schedule about 5.7 h serial, about 3.9 h wall at the measured 1.45x speed-up with 3 workers; RF is 78% of it. Reduced schedule proposed in `docs/dynamic_reduced_schedule_proposal.md` (deviation: RF without inner search; conditions A and B first). Awaiting approval before any training. New: `dynamic_v2/training.py`, `scripts/run_dyn_experiment.py`, outputs in `artifacts/results/dynamic_experiment/`.

## Task 15 — deviations recorded before training (2026-12-18)
Six deviations D1 to D6 are in `docs/dynamic_deviations_task15.md` (27 labels, conditions A and B only, Random Forest fixed, R2 on candidates, inner selection by predict(), threshold needs accepted predictions). Schedule `reduced6-v1` in `configs/dynamic_schedule_reduced6.json`. Written before any model was fitted.

## Task 15 — reduced six-cell experiment completed (2026-12-18)

Cross-validation (78 units), aggregation, one validation comparison and the final refit completed; results in `docs/dynamic_results_reduced6.md`, files in `artifacts/results/dynamic_experiment/run_reduced6/` (not committed). Selected by the preregistered rule: A SVM (dyn-v1), CV macro F1 0.964, validation 0.960, threshold 0.6477; no dyn-v1 vs dyn-v2 difference detected (all paired intervals include 0). Candidate ceiling failed on validation for A RF (0.061) and B MLP (0.051). C and D not run. Sealed test untouched; E8, command engine and application unchanged; freeze verifies identical; nothing committed or pushed. New: `dynamic_v2/runner.py`, `scripts/run_reduced6.py`, `tests/test_dynamic_v2_training.py` (8 tests), `configs/dynamic_schedule_reduced6.json`.

## Task 16 Part A — sealed-test evaluation done (2026-12-18, once)

dyn-v1 + RBF SVM on the 324 sealed videos: accuracy 0.9846, macro F1 0.9847, balanced accuracy 0.9846, coverage 71.6% at threshold 0.647685, 0 errors among 232 accepted, mean latency 6.8 ms. Five errors, all rejected by the threshold. Report: `docs/dynamic_sealed_test_results.md`; script `scripts/evaluate_sealed_test.py`; marker prevents a second run. Only `features/sealed_test` files were opened. The sealed test is now spent; no tuning or model change may use it.


## Task 16 Part B — dynamic recognition in shadow mode (2026-12-18)

* `src/gesturecontrol/realtime/shadow_model.py` loads `final_A_svm.joblib` only after the SHA-256 equals the contract, the contract equals the dyn-v1 layout (schema, source hash, names hash, 32 steps, 104 columns, labels) and the estimator reports classes 1..27; the wrapper is `ScoringClassifier` with the stored threshold 0.647685.
* `backend/app/services/dynamic_shadow.py` runs the existing `RecognitionRouter` (sequence buffer, movement detector) with an empty mapping after E8 and the command engine have acted on the frame. Static masking is only recorded (`would_mask_static`), never applied. Failures are swallowed and counted. Diagnostics feed `GET /api/v1/dynamic/status` and the new `recognition.dynamic` event.
* Frontend: separate "Dynamic gesture" block (Shadow mode badge, route, `Class NN`, confidence, state); the static block is headed "Static gesture (E8)". Classes keep their dataset numbers; no names invented.
* Unchanged: E8, the command engine, the frozen dataset, the model, `configs/dynamic_commands.json` (`mapping: {}`). STOP is decided before the shadow runs.
* Tests: backend 198 passed (11 new), frontend 60 passed (2 new), typecheck and lint clean.
* Freeze check after Part B: `freeze --verify --background-manifest artifacts/results/dynamic_background/dhg_candidates_manifest.csv` identical (70a19ea5...). Without the manifest flag the background section reports as changed; that is a missing argument, not a data change. Root tests 527 passed, 4 skipped.

## Task 16 Part C — live shadow test (2026-12-18)
Real camera, backend and sandbox for two runs (see `docs/live_shadow_results.md`): camera 30.6 FPS, processing 17.9 FPS, latency median 45.8 ms (p95 95.7 ms), shadow cost 0.05 ms median per frame, 0 accepted dynamic classes and 0 dynamic commands, REST stop 5.9 ms. No person performed gestures (hand visible in 1.4% of frames), so live accuracy and the stop gesture on camera are not measured.

## Frontend finalisation and Gesture Testing Lab (2026-12-18)
* Dashboard (Live Studio): camera FPS, processing FPS, capture-to-result latency, dropped frames (per second, from the backend's one-second window; "Not measured" when absent), static E8 block and a separate dynamic shadow block, STOP unchanged. Backend `performance.metrics` gained `camera_fps` and `dropped_percent`.
* Gesture Guide: Static (E8) tab unchanged; new Dynamic tab with all 27 numbered DHG classes. No verified name or movement description exists (Info.docx and the dataset pages give numbers only), so none is invented; each class shows a local filmstrip from a training/validation recording (`scripts/make_class_examples.py`, sealed participants excluded, served from git-ignored `artifacts/` by `GET /api/v1/dynamic/examples/{n}`), with CC BY 4.0 attribution.
* Testing Lab, new "Model test" tab: static E8 or dynamic SVM, expected gesture, instructions, Start/Reset, attempt scoring (correct, incorrect, rejected, no result), history, CSV export. An attempt listens only after its countdown; static ignores the first 300 ms, dynamic waits for a quiet hand and scores only a segment finished after that (segment counter), so stale results are never scored. Dynamic attempts send no request to the robot.
* Dynamic model now loads in a background thread (a 3 s synchronous load made session start slow and broke a start/stop test).
* Tests: backend 200 passed, frontend 71 passed (11 new), tsc and eslint clean, freeze verify identical, no change to src/gesturecontrol or configs.

## Task 17: dynamic gesture identification and command design
* Reviewed all 27 DHG classes from training-participant recordings only (contact sheets of 5 participants per class plus landmark statistics for 39 training videos per class). No sealed-test video or feature was accessed; no retraining; frozen dataset and model unchanged.
* New: `docs/dynamic_gesture_catalogue.md/.csv` (all names "not verified"; labels are project-created), `docs/dynamic_gesture_evidence.csv`, `docs/dynamic_class_reliability_cv.csv`, `docs/dynamic_robot_command_mapping.md` (proposal only; configs untouched), `docs/dynamic_guide_frontend_requirements.md`, scripts `catalogue_contact_sheets.py`, `catalogue_landmark_stats.py`, `build_catalogue.py`.
* Chapters 1-2 are not in the repository; requirements were taken from the other docs. Nothing committed.

## Dynamic gesture identity system
* Centralised validated catalogue `configs/dynamic_gesture_catalogue.json` (27 provisional names, categories, instructions, reliability from CV, mapping state), served read-only at `GET /api/v1/dynamic/catalogue`. Only 12 and 23 are "proposed"; nothing is approved; nothing can execute; STOP cannot be linked.
* Dynamic Guide rebuilt (cards, search, filters, detail, schematic diagrams); Model test dynamic mode shows learn card, expected vs predicted names, feedback, retry and an SVM explainer; live readout shows names.
* Tests: backend 213 passed, frontend 80 passed, tsc/eslint/build clean, freeze verify identical. Docs: `docs/dynamic_gesture_identity_system.md`. Not committed.

## Task 18: functional gesture vocabulary and controlled dynamic commands
* Catalogue v2: functional names (what the robot does) separate from physical names; categories navigation / robot movement / social / system / experimental; `configs/robot_actions.json` lists exactly the 19 real robot actions (test-checked); unified read-only registry `GET /api/v1/gestures/registry`.
* Only dynamic 09 (nod), 12 (greet), 23 (celebrate) are "proposed"; 01/02 held back; 03/10/16/17 have no robot action; the rest experimental. Nothing approved.
* Opt-in `DynamicCommandGate` (off by default, per session, timed test capture only, STOP/busy/duplicate/cooldown/static-conflict checks, source `dynamic_gesture`). E8, command engine, STOP policy unchanged.
* Frontend: new "Robot commands" guide (by action, static vs dynamic, Try gesture), Model test with a third "Robot interaction" mode (command preview, opt-in switch, robot response). Docs: `docs/robot_interaction_vocabulary.md`, `docs/multimodal_interaction_roadmap.md`.
* Tests: see the final run in the Task 18 report. Not committed. Live recognition of the proposed gestures is untested.

## Live Studio recognition view
* Live Studio: "Show: Static + dynamic / Static only / Dynamic only" (display only; recognition and Stop unchanged) and a "Record a dynamic gesture" button (3 s countdown, 2.5 s timed capture classified once by the dynamic SVM, named result, rejection and no-hand messages). Needed because the live movement gate cannot see finger-only gestures. Shadow mode; never moves the robot. Tests: frontend 95 passed.

## Live listening (dynamic gestures without pressing record)
* Dynamic shadow service now classifies the latest ~2.5 s of frames in a background thread every 0.4 s (windows ending within the last 0.5 s), reports a class only after two agreeing results, then ignores the same movement for 2 s. On by default, switchable in Live Studio (`POST /api/v1/dynamic/live`). Shadow only: it never creates a command and does not use the command gate. The camera thread only appends frames.
* Replay of stored training-participant recordings (`scripts/replay_live_listening.py`, no camera, no sealed test): 28 of 36 sampled videos reported the right class, 3 reported a wrong class, 5 nothing; evaluation cost median 31 ms, max 117 ms. Training participants, so optimistic; false reports on non-gesture hands are NOT measured. Not tested live with a camera.

## On-camera status
* The camera picture now carries a status bar: Get ready (countdown), Perform the gesture now, Working out the result, "You performed <name> · %" (4 s, with a "Cooldown" chip for the first 2 s after a live result), "Not recognised" with the reason, and "Listening" otherwise. Backend payload gained `result_seq`. Frontend tests 101 passed.

## Delivery simulator (Live Studio)
* New 2.5D SVG delivery floor (`DeliveryStage`): wheeled robot with a package tray, indoor warehouse with corridor, shelves/plants/cones/crates (decorative, outside the robot's 5x5 area), PICKUP and DELIVERY pads, one package (static; no collection or mission logic). Robot drawn from `robotStore` (position, heading, state); motion by a small rAF loop that writes to the SVG, runs only while moving, and pauses/freezes on Pause/Stop. Live Studio: webcam left, simulator right with manual controls (forward, backward, turn left/right, Start, Pause/Continue, Stop, Reset, speed).
* Reset: `POST /api/v1/robot/reset` and simulator equivalent (centre, facing right, idle); refused while stopped (only Resume releases a stop). Dynamic mappings, E8, command engine, STOP policy unchanged.
* Verified in headless Edge against the real backend (move, turn, pause mid-move, continue, stop, reset); rAF median 16.7 ms (60 fps), 246 SVG nodes, idle script cost ~0. Frontend 106 tests, backend 227 tests.

## Task 19.2: package delivery mission (backend-authoritative)

- `RobotStateService` now owns the mission: new commands `pickup` / `deliver` (button only, no gesture mapping yet), obstacles and edge as collisions (`app/services/delivery_world.py`: 5 crates, pickup zone = cell (-2,2) plus neighbours, delivery = exactly cell (2,-2)), package state (at_pickup / on_robot / delivered), mission states (ready, navigate_to_pickup, package_collected, transporting, delivery_completed), timer, command count, blocked count, `last_event` for UI feedback. Sent as `mission` inside the normal `robot.state` payload.
- STOP, disconnect and reset cancel a movement still in progress (the robot is put back where it started); nothing is queued, so Resume never replays old moves. Pickup/deliver are refused while still moving, twice, or in the wrong place.
- Frontend: obstacles, teal pickup zone / orange delivery cell with a pulsing current objective, package that follows the tray with an arc animation, feedback flash, mission strip (objective, 5 steps, time, commands, blocked), completion summary, Pick up / Deliver / Reset mission buttons.
- Tests: backend 246 passed (19 new in `test_delivery_mission.py`, including a full delivery over `/api/v1/robot/command`); frontend 110 passed; tsc, eslint, build clean; frozen dataset identical.
- Measured (headless Edge, 3 s move+turn): rAF median 16.6 ms, p95 18.2, max 20.2; 23 ms script; 302 SVG nodes; heap 5 MB; idle script 1 ms/3 s.
- Demo: `node artifacts/screens/mission.mjs` drives a whole delivery by clicking the real buttons (25 s, 21 commands, 0 blocked); screenshots `artifacts/screens/m*.png`.

## Task 19.3: hybrid gesture control of the delivery mission
- New `configs/mission_gestures.json` (profile overlay: Fist = pickup, OK = deliver; four experimental dynamic mappings), `app/services/hybrid_control.py` (arbitration, epoch cancellation, outcomes), `POST/GET /api/v1/interaction`, hooks in `CommandService` (profile mapping, motion hold, dynamic-only) and `DynamicShadowService` (motion signal, live result routing, interaction state in the dynamic event). Nothing retrained; defaults unchanged.
- Live Studio: Gesture control panel (status phases, stage-aware guide with STOP always shown, switches). Full details, mapping table, limits, manual test: `docs/hybrid_gesture_control.md`.
- Tests: backend 266 passed (20 new in `test_hybrid_control.py`, including a complete hybrid delivery); frontend 118 passed (8 new); tsc, eslint, build clean. Live webcam results: not run in this session.

## Humanoid Studio hub, Gesture Academy, Teach & Replay, ASL evaluation
- New `/imitation` "Humanoid Studio": three activities, expandable diagnostics, unified recognition events; nav renamed; Overview links to it; delivery simulator unchanged and reachable.
- `experiments/asl_pretrained/`: standalone pretrained ASL evaluation (not integrated; live ASL off; accuracy pending a human test). `GET /api/v1/asl/status` reports provenance.
- Tests: backend 329 passed, frontend 160 passed; typecheck, lint, build clean. No retraining, frozen data untouched, nothing committed or pushed. Details and manual checklist: `docs/gestro_platform_report.md`.

## ASL runtime integration, guided live test
- `asl/` worker (Holistic + TFLite in the same offline AppContainer, own runtime profile), segmenter, `AslService`, `/api/v1/asl/{status,activate,deactivate}`, `recognition.asl` event; ASL replaces the hand detector only while its context is on. Eight approximate, text-based humanoid animations. STOP unchanged.
- `scripts/guided_live_test.py` (5 static, 5 dynamic, 10 ASL; records outcome, confidence, latency, fps, rejected, wrong), `scripts/measure_pipeline.py`, `scripts/verify_asl_worker.py`. Backend 344, frontend 167 passed; build clean. Live accuracy: pending a person. See `docs/asl_runtime_integration.md`.

## Frontend redesign (partial)
Six-item navigation, Live Studio hub with four experiences, Library, Practice Lab, Teach unsaved-guard. See `docs/frontend_transformation_report.md` for status and open items.
