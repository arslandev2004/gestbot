# DHG extraction: optimization proposal (future work, not implemented)

**Status (2026-12-18):** a proposal only. The full extraction runs with the existing implementation and will finish with it (decision recorded today). No code was written or changed for this document; `scripts/extract_dynamic.py`, `src/gesturecontrol/dynamic/extraction.py` and `src/gesturecontrol/vision/isolation.py` are untouched, no parallel process was started, and the running worker and its provisioned files were not touched. All figures come from the extraction's own ledger (`data/processed/dynamic/all/videos.csv`, first 690 videos) and two short single-thread micro-benchmarks that did not use MediaPipe. **Nothing here has been run as an optimized extraction, so every speed-up is an estimate.**

Use it when a re-extraction is needed (a different frame size, new options, a corrected feature schema, another dataset).

## 1. Measured baseline

Hardware: Intel i5-1135G7 (4 cores, 8 threads), 15.7 GB RAM, Windows 11, Balanced power plan, on AC.

| Stage (per frame, 690 videos x 120 frames) | ms | Share |
|---|---|---|
| Decode plus resize 1920x1080 -> 640x360 (`INTER_AREA`), main process | 19.3 | 32% |
| Pipe, MediaPipe inference, JSON back, sandbox worker | 39.4 | 65% |
| Copy a video out of the ZIP to a temporary file | about 1.2 | 2% |
| Features, compressed save, ledger | about 0.9 | 1.5% |
| **Total** | **60.9 (7.3 s per video)** | |

Facts that shape the design:

* The stages run strictly one after another: `Tracker.process` decodes a frame, sends it, blocks for the reply, then decodes the next. Sampled for 8 s: main process 0.68 core, worker 0.57 core, whole machine 20 to 29% busy. Decode runs on about 2 cores, inference on about 0.9 core (single-threaded).
* Per frame about 76 core-milliseconds of work, so the ceiling on 4 physical cores is roughly 3 to 4 times faster; 2.5 to 3 times is realistic.
* Pipe and JSON cost about 0.7 ms per frame (copy 0.4 ms, JSON 0.3 ms): negligible. ZIP copy, features and saving: about 3.5% together.
* Inference costs about 27 ms per frame without a hand and about 21 ms more with one.
* Memory: main process 41 MB, worker 108 MB (192 MB with two hands). Four workers fit easily.
* Single-thread decode alone took 19 ms per frame and `INTER_AREA` resizing 11 ms per frame; `INTER_LINEAR` 2.4 ms. The running extraction hides part of this through OpenCV's own threads.

## 2. Hazard that governs the design: `provision()` rewrites the sandbox files

`isolation.launch()` calls `provision()` on **every** launch. It removes and re-copies `src/gesturecontrol`, `configs` and `assets/mediapipe` inside the sandbox profile's `runtime/project` folder. Consequences:

1. Launching any worker while another is running deletes files under the running worker. Nothing may launch a worker (a benchmark, `verify_isolation.py`, `run_tests_isolated.py`, the backend's camera session) while an extraction is running.
2. Several workers started at once race on the same delete and copy.
3. The sandbox always runs a snapshot of the project code taken at launch.

Design rule: the parent provisions **once**, and the parallel workers replace the module attribute `isolation.provision` with a function that returns the existing folder (`launch()` looks `provision` up by name at call time), so no edit to `isolation.py` is needed. A test must show that a worker launched this way never changes the provisioned files (hash the folder before and after).

## 3. Proposed architecture (three pieces, all new files)

### 3.1 Read-ahead decoding: `src/gesturecontrol/dynamic/extraction_fast.py`

`PipelinedTracker(Tracker)` overrides `process`:

* The same checks on the video as the original (`fps`, size, `expected_frames`).
* A reader thread decodes and resizes frames into a bounded `queue.Queue` (8 frames) while the main thread sends frames to the worker. OpenCV releases the GIL in `read` and `resize`, and the main thread spends most of its time blocked on the pipe.
* **Order of detector calls identical to the original:** `self.reset()` (the black frames) first, then frame 0, 1, 2, ... one at a time, with `stamp = index * 1000 / fps` and the same rounded `step_ms`. Only the decoding is moved ahead.
* The reader stops (an event), joins and releases the capture in a `finally`, also when the detector raises; an exception in the reader is passed through the queue and re-raised in the main thread.
* `decode_s` in the ledger then means "reader time" and overlaps with `detect_s`; document the change or add a separate column, never reuse the old meaning silently.
* Expected: 61 down to about 42 ms per frame (1.45 times).

### 3.2 Parallel videos: `scripts/extract_dynamic_parallel.py`

* One **parent** that: takes an exclusive lock file in the output root (refuses to run if one exists, so two extractions can never mix); provisions the sandbox once; lists the videos with the existing `dynamic.dataset` code; builds the pending list (videos whose landmark file does not exist); runs `ProcessPoolExecutor(max_workers=3)`.
* A pool **initializer** per worker process: `cv2.setNumThreads(1)`; patch `isolation.provision`; open its own `IsolatedVideoLandmarker` and check `verify_network_blocked()`; build its own `PipelinedTracker` with the same width, height and reset frames; open its own `zipfile.ZipFile` of the verified archive.
* A function `work(video)` with exactly the per-video body of the existing loop (`temporary_video`, `tracker.process`, `features.segment_features`, the same identity arrays, `save()` of the features first and of the landmarks **last**), using a per-process temporary folder, returning the ledger row. A video whose landmark file already exists is skipped, as now.
* The parent is the **only** ledger writer: it appends rows to `videos.csv` as results arrive (so rows are no longer in class order; every consumer uses the key, and `verify` checks the key set), flushes after each, and writes `run.json` when the pending list is done.
* Resume stays valid: the landmark file is the "done" marker and is written whole (`.partial.npz` then rename). A killed run loses at most the videos in flight; leftover `.partial.npz` files are reported by `verify`.
* Sealed-test participants are written to `sealed_test` exactly as now, by the same `ds.output_path`.
* The number of workers is a parameter, default 3; 4 only after measuring (hyper-threads share cores).

### 3.3 Equivalence check: `scripts/compare_extraction.py`

Section 5.

## 4. Estimated gain (to be replaced by measurements)

| Variant | Estimate | Condition |
|---|---|---|
| 3.1 alone | about 1.45 times | none beyond bit-exactness |
| 3.2 alone (3 workers, single-thread OpenCV) | 2.5 to 3 times | videos are independent (section 5) |
| 3.1 + 3.2 | about 3 times | CPU-bound ceiling near 3 to 4 times |
| Full run from scratch (1,701 videos) | 3.5 h down to about 1.2 h | |

Rejected because they change the output: `INTER_LINEAR` or any resize change, `num_hands=1`, skipping frames, a smaller input, lowering the model's confidence settings. Not worth it (under 2%): uncompressed `savez`, fewer array copies. Not possible here: a GPU delegate (the project allows the CPU delegate only), more inference threads (not exposed).

## 5. Bit-exact validation requirements (all must pass before any real use)

Reference: the 54 pilot videos already extracted by the existing code (`data/processed/dynamic/pilot`, from `data/raw/dhg/videos`, CRC-checked), so the original never has to be run again. Run the new code on the same 54 videos into a **temporary folder outside every active output**, then compare.

| # | Requirement | Pass condition |
|---|---|---|
| V1 | Frame count and order | `len(timestamp_ms)` equal to the frames read; `expected_frames` equal; timestamps identical bit for bit |
| V2 | Detection arrays | `failed`, `present`, `handedness`, `handedness_score`, `landmarks`, `world` equal with `np.array_equal` (no tolerance) for all 54 videos |
| V3 | Metadata | `width`, `height`, `source_width`, `source_height`, `fps` equal |
| V4 | Features | the stored `sequence` (32 x 104), `duration_s`, `detected_share`, `segment`, `gesture`, `participant`, `take` equal bit for bit; dtype and shape equal |
| V5 | Ledger | every column except the timing and memory ones equal: `frames`, `expected_frames`, `frames_with_hand`, `frames_two_hands`, `detector_errors`, `segment_*`, `subset`, sizes of the feature file |
| V6 | Independence of processing order | the same 54 videos in a different order and with 1, 2 and 3 workers give identical arrays (a worker keeps no state from a previous video) |
| V7 | Pipelining alone | `PipelinedTracker` in one process equals the original `Tracker` (separates the two changes) |
| V8 | Failure handling | a corrupt video and a detector error leave no partial output, no leftover temporary file and no orphan thread; the run continues or stops as the original does |
| V9 | Resume | kill the run mid-way (outside the active output), restart, and the result equals an uninterrupted run |
| V10 | Split separation | every test participant lands under `sealed_test`; `verify` passes on the temporary output layout |
| V11 | Sandbox untouched | the provisioned folder (hash of all files) is identical before and after parallel workers start; each worker proves `network_blocked` |
| V12 | Resources | measured seconds per video, peak memory of parent and workers, CPU use, with 1, 2, 3, 4 workers; the claimed speed-up is the measured one |

Any difference in V1 to V6 means the optimization is **rejected** for that dataset (or fixed), never accepted with a tolerance. If it passes, store the comparison report with the extraction's run manifest. The comparison itself can only run while no other extraction or inference worker is active, or with provisioning disabled as in section 2.

## 6. Rollout rules

1. Run V1 to V12 on a temporary folder after the current extraction has finished.
2. Use the optimized path only for a **new** output root; never mix two methods inside one root.
3. Keep the existing script as the reference implementation, unchanged.
4. Record in the run manifest which implementation, worker count, code revision and library versions produced the data.
5. No commit or push without approval.

## 7. Risks

* MediaPipe VIDEO mode keeps tracking state; independence between videos rests on the black reset frames. The pilot showed identical results on 4 videos; V6 must show it on all 54.
* Parallel workers contend for the same 4 physical cores; more than 3 workers may not help.
* The AppContainer profile is shared by all workers; concurrent launches must follow section 2.
* Ledger rows out of order: any tool reading `videos.csv` by position must change (none known; the analysis uses keys).
* Thermal limits and the power plan (Balanced, about 0.9 GHz under light load) may cap the gain; measure with the plan used for the real run.
