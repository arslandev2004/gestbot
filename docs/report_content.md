# Verified technical content for the university report

Written for: you, to adapt into the report. **No report skeleton exists in the repository** (progress item 12, "Initialize Overleaf report", is still Pending), so the chapter order below is a proposal; match it to the university template. Every statement points to a source. **Nothing here is an experimental result** unless it cites a file; accuracy, F1 and latency must be copied from the stored results, not from this page.

## 1. System architecture (sources: docs/backend_architecture.md, docs/frontend_architecture.md, docs/camera_integration.md)

Webcam frames are read in a background worker. MediaPipe hand landmarks (21 points per hand) are computed in a sandboxed, network-blocked process. Landmarks become a 96-input vector (63 normalized coordinates plus 33 geometry features; the left hand is mirrored). Random Forest E8 predicts a static gesture; predictions under 0.80 confidence are treated as uncertain. A command engine turns stable predictions into robot commands (hold 3 frames and 350 ms; release after 5 empty frames and 500 ms; `stop` acts at once and is released only by Resume). A FastAPI backend streams events to a React/TypeScript frontend with a virtual robot. Check the exact thresholds in `configs/gesture_commands.json` before quoting.

## 2. Dataset methodology

* **Static (HaGRID substitute):** documented in docs/dataset.md, with a custom licence the report must discuss; splits are by `split_group`, not participant ID (progress.md, Task 6).
* **Dynamic (DHG, DOI 10.21227/43mn-bb52, CC BY 4.0, Zenodo 16040322):** 1,701 videos = 27 classes x 21 participants x 3 takes; archive 22,909,383,561 bytes, MD5 b01233f176d0e8e51643dd3cd8b571d5 verified. Classes are numbered; **no gesture names are published, do not invent them** (check the authors' paper). Participant-level split, seed 42: 13 train, 4 validation, 4 sealed test; no participant appears in two subsets. Source: docs/dynamic_pilot.md, configs/dynamic_gestures.json.
* **VR dataset:** not usable (docs/vr_dataset_investigation.md); report as a considered and rejected source.
* Cite the dataset authors (Fronteddu, Porcu, Floris, Atzori) as the licence requires.

## 3. Dynamic feature extraction

Videos are read sequentially, resized to 640x360, and processed by the sandboxed VIDEO-mode landmarker with black reset frames between videos. Each annotated gesture segment is resampled by timestamp to 32 steps of 104 features (dyn-v1): 63 shape + 33 geometry + wrist movement x/y, palm log-ratio, three velocities, a detected flag and a right-hand flag; missing frames are zero; nothing is mirrored. Defined in `src/gesturecontrol/dynamic/features.py` and `features.schema()`. Pilot measurements (54 videos): hand found in 99.9% of gesture frames, 0 detector errors, about 10.7 s per video (docs/dynamic_pilot.md).

## 4. Movement detection methodology

See docs/movement_detection.md: wrist speed in palm sizes per second, 100 ms moving average, hysteresis, four states, instant-STOP exception, thresholds chosen on train participants only. Limitations to state: the detector measures hand movement, not gestures (wrist speed alone does not identify intentional gestures); no rest annotation, so quiet-frame movement is an upper bound on false movement; gestures with a still wrist are invisible to it. STOP stays instant (docs/stop_safety_policy.md). Classifier plan: docs/dynamic_classifier_plan.md.

## 5. Experimental design (all proposed, none run)

1. Verify the full extraction (`analyze_dynamic.py verify`).
2. Choose movement thresholds on train; report validation once.
3. Dynamic classifier (Task 06) trained on train, tuned on validation; the four test participants opened once, at the end.
4. E8 interference: static false positives during movement, with and without the movement gate (pilot baseline in docs/dynamic_pilot.md: 16/54 videos produced a command during a gesture).
5. Metrics to plan, none computed yet: per-class and macro F1, confusion matrix, per-participant spread, latency.

## 6. Do not claim

Live accuracy of dynamic gestures, any benefit of the movement gate, any comparison with published DHG results, or gesture names for classes 1 to 27.
