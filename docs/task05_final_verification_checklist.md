# Task 05 final verification checklist (after the extraction finishes)

Run only when `1701/1701` is shown, the extraction has exited and `run.json` exists. Commands: `docs/task05_commands.md`. Tick each item with its evidence; stop at the first failure and report.

## A. Before anything runs
- [ ] No extraction process is running; no `.partial` file exists; `tmp/` is empty
- [ ] Task 05 corrections reviewed and approved by you (G3)
- [ ] Audit guard present in every script that touches `data/processed/dynamic`; sealed-test files are listed by name only
- [ ] Output folders are new; nothing is overwritten

## B. Completeness (`analyze_dynamic.py verify --deep`, G2)
- [ ] 1,701 landmark and 1,701 feature files; train 1,053, validation 324, sealed 324 (`docs/dataset_freeze_review.md` section 1)
- [ ] Each class has 63 videos, 39 / 12 / 12 per subset; each participant 81 videos
- [ ] Ledger has 1,701 rows; `run.json` is consistent with it
- [ ] Every 20th development feature file recomputes bit for bit; extend to **all** development files for the freeze
- [ ] No participant in two subsets; split equals `configs/dynamic_gestures.json`
- [ ] Sealed-test: names, sizes and times only

## C. Data quality (train and validation only)
- [ ] Detected-share distribution per class and participant; videos below 0.8 listed (3 of 869 so far)
- [ ] Segment lengths per class (58% of segments are under 32 frames so far); no class empty
- [ ] No non-finite values; undetected steps all zero (0 problems so far)

## D. Build (G4, G5)
- [ ] `build` completes in `datasets.building`, moved only when complete; X is (n, 32, 104), y in 0..27
- [ ] `no_gesture` windows exist for every participant of train and validation; count per participant, class and subset tabulated; if too few or too uneven, change `configs/movement.json`, rebuild and say so
- [ ] `no_gesture` windows are described as *movement-detector negatives*, not as verified background (`docs/dynamic_background_data.md`)

## E. Movement thresholds (G6)
- [ ] Settings chosen on train only; validation measured **once**; the grid and the chosen setting recorded
- [ ] Per-class detection and coverage reported, with classes 13 to 15 and 4, 10, 12, 17 inspected (wrist-poor classes)
- [ ] STOP is never suppressed (tests pass; instant stop checked in the router path)
- [ ] The false-trigger rate on `no_gesture` windows reported per participant

## F. Tests and non-interference
- [ ] `pytest tests backend/tests` passes; `tests/test_movement.py`, `tests/test_dynamic.py` pass
- [ ] E8, the command engine, dyn-v1 files unchanged (modification times and hashes)
- [ ] No sealed-test file opened (audit log)

## G. Approvals and hand-off
- [ ] Your approval of thresholds and the build report
- [ ] Freeze (G7) as in `docs/dataset_freeze_review.md`; then pre-registration (G8) before any model
