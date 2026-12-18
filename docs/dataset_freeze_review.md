# Final dataset freeze: procedure review, required counts and schema hashes (Task 13; proposals only)

Reviewed: gate G1 to G9 and F1 in `docs/task06_checklist.md`, `docs/task05_commands.md`, `configs/dynamic_gestures.json`. Nothing was built, frozen or trained.

## 1. Required counts (computed from the frozen split in `configs/dynamic_gestures.json` and the authors' timing file)

27 classes x 21 participants x 3 takes = **1,701 videos**; the timing file has 567 rows (27 x 21) plus a header.

| Subset | Participants | Videos | Per class | Landmark files | Feature files |
|---|---|---|---|---|---|
| train | 13 (1, 2, 3, 4, 6, 9, 10, 12, 14, 16, 17, 18, 19) | **1,053** | 39 | 1,053 | 1,053 |
| validation | 4 (5, 8, 13, 21) | **324** | 12 | 324 | 324 |
| sealed test | 4 (7, 11, 15, 20) | **324** | 12 | 324 | 324 |
| development (train + validation) | 17 | 1,377 | 51 | 1,377 | 1,377 |
| total | 21 | 1,701 | 63 | 1,701 | 1,701 |

Also expected at completion: `run.json` written, a ledger row per video, `tmp/` empty, no `.partial` files. Task 05 datasets add `no_gesture` windows (class 0) for train and validation only; their number is not known until `build` has run (target to be checked in G5, not invented here). Snapshot at the last check: 869 train files finished and 264 validation and 264 sealed-test files present by name (extraction still running).

## 2. Review of the freeze procedure: findings

1. **The sealed-test hash step conflicts with the sealed-test rule.** G9 says "hashes of the sealed folder taken at freeze time". Hashing file contents reads the sealed files. **Proposal:** at freeze, record only a listing (names, sizes, modification times) of `sealed_test`; hash contents only at the single final evaluation, and compare the listing then. The freeze script must install the same audit guard as the analysis scripts.
2. **Schema hashes must be in the manifest** (section 3). dyn-v1 has none of its own and the stored feature files carry no hash; the freeze script must compute and store them and the names hash of every experiment condition.
3. **dyn-v2 data are not in the freeze yet.** The freeze must either record the landmark files (from which v2 is built deterministically) with their hash and the v2 builder's file hash, or generate and hash dyn-v2 feature files. Proposal: freeze the landmarks and builder hashes, and generate v2 features from them for train and validation only.
4. **Code revision.** Almost all of the work is uncommitted, so a "code revision" does not identify it. Decision for you: commit the work locally (not pushed) before freezing so a commit id can be recorded, or record the sha256 of each relevant source file (list in section 3). The second is weaker; the first needs your approval.
5. **Background examples.** If any are used, the freeze must record the manifest hash, the consent log's anonymised count, and the split of volunteers. If none exist at freeze, the manifest says so, and the report says background examples came from DHG only.
6. **Experiment plan hash** (`experiment.plan()`), `configs/dynamic_v2.json`, `configs/movement.json` and the pre-registration file (G8) go in the manifest, and the number of allowed validation looks is written there and counted.
7. **Read-only.** Mark datasets, manifests and the freeze file read-only and refuse a second freeze (F1). Also keep the archive md5 (`b01233f176d0e8e51643dd3cd8b571d5`) and the sha256 of the timing CSV.
8. **Ledger.** `videos.csv` is read only after `run.json` exists and the extraction has exited; row count must equal 1,701.
9. **Library versions** (numpy, scikit-learn, MediaPipe, Python) recorded; a retrain with different versions is a new freeze.
10. **Order.** verify --deep (G2) -> build (G4) -> G5 check -> thresholds (G6) -> your review of Task 05 -> pre-registration (G8) -> freeze (G7) -> any model. No step may run while the extraction is running.

## 3. Hashes to record in the frozen manifest (values at 2026-12-18; **recompute at freeze, do not copy**)

| Item | Value now | How it is computed |
|---|---|---|
| dyn-v1 schema hash | `832f312a7c53bb0d` | `experiment.v1_schema_hash()` (sha256 of `dynamic.features.schema()` as JSON, 16 hex) |
| dyn-v1 schema hash at 16 steps (sensitivity only) | `e53fdd638c3da66b` | same with `steps=16` |
| dyn-v2 schema hash | `120b147924d7727c` | `dynamic_v2.schema.schema_hash()` |
| Condition A names hash (104 columns) | `ac189dea28b5830c` | `contract()["names_hash"]` |
| Condition B (144) | `0f0d6a57a908cce2` | same |
| Condition C (106) | `3e418dc95caa6c91` | same |
| Condition D (141) | `3f8877ca60ca74ed` | same |
| Experiment plan hash | `015fc02bee7243a3` | `experiment.plan()["plan_hash"]` |
| Source files (sha256, first 16) | dyn-v1 `features.py` `050cafc694b87268`; v2 `schema.py` `6b5f42f2edc222d2`; v2 `features.py` `d24515f890afda75`; `experiment.py` `2a88082788549cdf`; `configs/dynamic_gestures.json` `5a7966a4c840b16c`; `configs/dynamic_v2.json` `c958c364f4c8a5be`; timing CSV `d0a845d4defef951` | file sha256; v1 `features.py` must not change |

Notes: the schema hash covers the *published description* (names, groups, text of the rules), so editing a description string changes the hash even if the numbers do not; any change after freeze is a new schema version. The file hashes are the stronger guarantee of the code, and the v1-equals-recomputed check (869 of 869 matched) should be repeated on all development files at freeze.
