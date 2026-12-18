# Task 05 final audit (run 2026-12-18)

Script `scripts/audit_task05.py` (read-only, audit hook refusing any open under `sealed_test`, recorded 0 sealed opens). Output: `artifacts/results/dynamic_task05_audit/audit.json`, console log `artifacts/results/dynamic_task05_audit_run.log`. Nothing trained, no feature file modified, E8, command engine and application untouched, nothing committed.

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Training and validation datasets | **PASS** | train 1,499 rows (1,053 gestures + 446 no_gesture), validation 422 (324 + 98); X (n,32,104) float32, all finite, labels 0..27; per-class counts (39 / 12 per class) and sha256 match `dataset.json`; manifests match arrays row for row |
| 2 | Participant separation | **PASS** | train {1,2,3,4,6,9,10,12,14,16,17,18,19}, validation {5,8,13,21}, no overlap, no test participant in any dataset; ledger subsets agree with the frozen split |
| 3 | No sealed-test contents accessed | **PASS, with a stated limit** | This audit: 324 + 324 sealed files listed by name, 0 opens, none newer than `run.json`. Past access cannot be proven (no reliable Windows access times); it rests on guards: `analyze_dynamic.py` and the pilot report call `splits.block_sealed_test()`, `movement/pipeline.py` refuses sealed paths, earlier analysis scripts used audit hooks |
| 4 | Dimensions and schema | **PASS** | all 1,377 development feature files (32,104); none non-finite; stored features equal recomputation from stored landmarks in all 1,377; feature names identical in code, `dataset.json` and `run.json` |
| 5 | dyn-v1 / dyn-v2 compatibility | **PASS** | dyn-v2 builds (32,144), finite, for all 1,377; dyn-v2 legacy mode reproduces stored dyn-v1 in all 1,377. Hashes: v1 `832f312a7c53bb0d`, v2 `120b147924d7727c`, plan `015fc02bee7243a3` |
| 6 | Extraction manifest and checksums | **PASS** | ledger 1,701 unique rows (1,053 / 324 / 324), every landmark and feature file present with the size the ledger records (all 1,701, sealed by size only), no detector errors, frame counts as expected; archive size and **MD5 `b01233f176d0e8e51643dd3cd8b571d5` recomputed and equal to the recorded value**; sha256 recorded for ledger, `run.json`, timing CSV |
| 7 | Can be frozen without overwriting | **FAIL (not yet performable)** | Data are safe to freeze (`tmp` empty, no freeze file, 34.6 GB free) but `scripts/freeze_dynamic_dataset.py` does not exist |
| 8 | Background provenance sufficient for training | **FAIL** | 544 no_gesture windows, all outside the annotation by at least 300 ms (0 violations), but they carry no per-example provenance record, none reviewed by a person, no consented recordings. 27% have a median wrist speed above 1 palm/s, so they are not "still". Median speed 0.38 against 1.26 for gestures |
| 9 | Thresholds from training data only | **PASS, with caveats** | grid has train columns only; recomputed best train score equals the chosen setting (speed_on 2.0, speed_off 1.0, candidate 250 ms); validation measured once. Caveat recorded by the pipeline: the grid and defaults were set after the 54-video pilot, which included validation participants |
| 10 | Output locations | **PASS** | listed in `audit.json` |

## Remaining blockers
1. **Freeze tool missing** (F1) and the freeze review changes in `docs/dataset_freeze_review.md` (no sealed-content hashing at freeze; schema hashes; dyn-v2 landmarks and builder hashes; commit or file hashes).
2. **Background class not training-grade.** The 544 windows may be used only as labelled "DHG outside-annotation candidates"; write per-example provenance (`dynamic_v2/background.py`), review a sample, and decide on consented recordings (consent form draft awaits your and your supervisor's decisions).
3. **The movement gate is weak, not a failure of the audit.** The chosen setting detects movement in 81% of train and 77% of validation gestures, but 56% to 60% of the "quiet" windows also trigger it and the inside-vs-quiet speed AUC is 0.57 train, 0.51 validation. Part of this is a bound (the dataset has no rest annotation), so the gate must not be used to suppress E8 (consistent with `dyn_v2_design.md`).
4. **Pilot-contaminated grid** (check 9 caveat): disclose in the report.
5. Class names still unverified (paper access), G3 approval of Task 05 corrections, G8 pre-registration before any model.
6. Sealed-test untouched-ness is evidenced by guards, not proof; state this limit in the thesis.
