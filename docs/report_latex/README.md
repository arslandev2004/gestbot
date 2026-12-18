# Report sections (LaTeX-ready), Task 08

Written for: the report author, to include in the graduation report. **No university template or existing report chapter exists in the repository** (`docs/progress.md`: "Initialize Overleaf report" is pending), so these are separate, self-contained sections. Nothing existing was overwritten. Adapt the chapter numbers and macros to the template.

| File | Chapter | Content |
|---|---|---|
| `chapter3_materials_methodology.tex` | 3 | datasets, split, MediaPipe, features, RF/MLP/SVM/KNN methodology, dynamic features, movement detection, planned evaluation, environment |
| `chapter4_system_design.tex` | 4 | pipeline, capture, sandbox, command engine, STOP policy, router, classifier interface, diagnostics, application architecture |
| `chapter5_implementation.tex` | 5 | technologies, repository, implementation per part, tests, what is / is not operational, limitations |
| `appendix_experiment_templates.tex` | appendix | blank tables (see also `docs/report_templates/*.csv`) |

## Using them

- Packages: `booktabs`, `longtable`, `graphicx`. Citation key `Kapitanov_2024_WACV` (BibTeX in `docs/dataset.md`). Add a BibTeX entry for the DHG dataset (Fronteddu, Porcu, Floris, Atzori; DOI 10.21227/43mn-bb52).
- `\todo{...}` marks every place that needs a value that does not exist yet (full extraction totals, movement thresholds, dynamic results, live latency, supervisor decision on HaGRID).
- Chapter 3 refers to `chap:results` (a results chapter) and `app:templates`; define the first in the report.
- The figure in chapter 4 is a text box; export the diagram from `docs/architecture_audit.md` (Mermaid) or redraw it.
- The `.tex` files were not compiled (no LaTeX installation was used). Check once in Overleaf.

## Evidence index (claim -> source)

| Claim | Source |
|---|---|
| HaGRID size, counts, licence, cleaning | `docs/dataset.md` |
| Static split sizes, algorithm, seed | `docs/progress.md` (Phase 4 Task 3), `configs/split.json`, `src/gesturecontrol/dataset/splits.py` |
| 63-feature normalisation, `geom-v1`, E8 fingerprint | `src/gesturecontrol/features/*.py`, `docs/model.md`, `configs/live_recognition.json` |
| MediaPipe settings | `configs/hand_landmarker.json`, `requirements.txt` |
| RF baseline and E1-E8 | `configs/random_forest.json`, `configs/experiments.json`, `docs/model.md` |
| MLP, SVM, KNN | `configs/mlp.json`, `configs/svm_knn.json`, `docs/mlp_comparison.md`, `docs/svm_knn_comparison.md` |
| Latency and the forest optimisation | `docs/model.md` (Task 7 and performance investigation) |
| DHG dataset, split | `configs/dynamic_gestures.json`, `docs/dynamic_pilot.md`, `docs/report_content.md` |
| dyn-v1 features | `src/gesturecontrol/dynamic/features.py` |
| Movement detection | `src/gesturecontrol/movement/`, `configs/movement.json`, `docs/movement_detection.md` |
| Router, buffer, interface | `src/gesturecontrol/realtime/`, `docs/realtime_architecture.md`, `configs/realtime_dynamic.json` |
| STOP policy | `docs/stop_safety_policy.md`, `tests/test_realtime_router.py` |
| Command engine, robot | `backend/app/services/command_service.py`, `robot_state_service.py`, `configs/gesture_commands.json` |
| Diagnostics | `src/gesturecontrol/diagnostics/`, `docs/runtime_diagnostics.md` |
| Architecture and status | `docs/architecture_audit.md`, `docs/integration_readiness.md` |
| Test counts | reported run of 2026-12-18 (backend 644 passed / 4 skipped; frontend 58 passed) |

## Statements that must not be written

Dynamic gesture accuracy or F1; any benefit of the movement gate; any comparison with published DHG results; gesture names for `class_01`..`class_27`; that dynamic recognition is operational or integrated; live false-activation rates; that the test partitions were evaluated.
