# Dynamic Gesture Guide: frontend requirements (27 classes)

Builds on what exists: `features/guide/DynamicGuide.tsx`, `lib/dynamicClasses.ts`, `features/lab/ModelTest.tsx`, endpoints `GET /api/v1/dynamic/status|examples|examples/{n}|videos/{n}`, `POST /dynamic/capture`. Nothing here changes the model, E8, or command config.

## Data source

A static JSON catalogue `frontend/src/data/dynamicCatalogue.json` generated from `docs/dynamic_gesture_catalogue.csv`, one entry per class:

`id (1..27), classKey, officialName (null until verified), nameStatus, label (project-created, flagged), startPosition, movementDirection, fingers, duration, verificationStatus ("not verified" | "verified"), confidence, ambiguityNotes, ambiguousWith[], videoUrl, filmstripUrl, expectedPrediction (class_NN), robotCommand (null | {action, status: "proposed"|"approved"}), cvReliability {recall, acceptedShare}, testResults {correct, incorrect, rejected}`.

## UI requirements

1. **Class selector:** grid/list of all 27 with number, label, a badge "Name not verified" and "Description not verified"; filter by category (sweep, vertical, finger, periodic, held pose) and "ambiguous".
2. **Detail panel:** verified/unverified description, start position, movement instruction (direction in image coordinates, with a note on mirroring), finger articulation, duration, tips; ambiguity warning with links to the confusable class.
3. **Demo video:** the existing training/validation clips with 1x, 0.5x, 0.25x speed, filmstrip fallback, CC BY attribution. Never sealed-test videos; keep participants local.
4. **Expected SVM prediction:** shows `class_NN`, the acceptance threshold (0.647685), and a one-click "Test this class" that opens Model test with the class preselected.
5. **Robot-command info:** "No command (shadow mode)" by default; a proposed mapping only shown with a "proposed, not enabled" label; STOP never shown for a dynamic class.
6. **Testing results:** per-class attempt tally from the Model test history (local) plus the static CV reliability (recall, accepted share, accepted-wrong) labelled as cross-validation, not live accuracy.
7. **Honesty rules:** unverified name/description always badged; the verified flag flips only from the catalogue file after human review; no claim of background rejection.
8. **Accessibility/tests:** keyboard-navigable selector, video captions or text alternative, vitest for selector, badges, and "no command" state.

## Open items

Human verification of descriptions; official names (paper); decision on left/right wording under camera mirroring; one-hand-only dynamic test option.
