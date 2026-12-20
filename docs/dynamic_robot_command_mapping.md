# Dynamic gesture to robot command: proposal (not enabled)

**Status: recommendation only.** `configs/dynamic_commands.json` stays `"mapping": {}` and `configs/gesture_commands.json` is untouched. Nothing here executes. Every row needs human approval and a real-time evaluation first.

## Inputs and a gap

- **Chapters 1 and 2 are not in the repository** (only `docs/report_latex/chapter3-5.tex`). Requirements below come from `docs/robot_interaction.md`, `docs/task05_commands.md`, `docs/report_content.md`, `docs/stop_safety_policy.md` and `docs/proposed_dynamic_command_mapping.md`. Please supply Chapters 1-2 so the functional and dynamic-interaction requirements can be checked against this proposal.
- Class descriptions: `docs/dynamic_gesture_catalogue.md` (labels are project-created, names unverified).
- Reliability: `docs/dynamic_class_reliability_cv.csv` (training cross-validation, not the sealed test).

## What the robot already does (static E8, 18 gestures)

stop (instant), forward (one), backward (peace_inverted), turn right (two_up), turn left (two_up_inverted), home (stop_inverted), pause (fist), resume (ok), faster (four), slower (three), attention (call), mute, confirm/nod (three2), greet (palm), happy (like), disappointed (dislike), celebrate (peace), dance (rock). Rules: threshold 0.80, hold 3 frames and 350 ms, cooldown 1.2 s, one step per command, 5x5 grid. Movement, rotation and expressive actions are already covered by static poses, so dynamic gestures should **add** something, not duplicate it.

## Principles

1. STOP is never assigned to a dynamic class; STOP stays instant and wins over any dynamic result.
2. No unique action per class is required; most of the 27 stay unmapped.
3. Prefer gestures whose motion is intrinsically directional or periodic (not a held pose that copies a static gesture).
4. Prefer classes with high CV acceptance and zero accepted-wrong cases; avoid classes confused with another.
5. Dynamic commands must be low consequence (expressive or one-step, undoable). Anything that moves the robot needs extra confirmation.
6. Live caveat: the wrist-speed gate cannot see finger-only gestures, and the timed-capture window search is a permissive test aid. A live command path would need its own calibrated segmentation and evaluation before enabling.

## Recommended subset (candidates)

| Class | Candidate action | Why | Evidence | Risk / reservation |
|---|---|---|---|---|
| 12 wave (open hand side to side) | greet | Natural wave meaning; palm already greets statically, so this offers a more natural alternative | Long periodic motion (~2.9 s), CV accepted 0.82, 0 accepted-wrong | Greeting is low consequence; best first candidate |
| 23 open-close cycles | attention or celebrate | Periodic, distinctive, hand-shape only | CV accepted ~0.7+, 1 accepted-wrong | Needs finger-aware gate |
| 26 / 27 thumb out, moves right / left | optional: step right / step left (grid) | Directional pair, complements static turn gestures | 100% rightward / leftward; CV recall high | 27 has lowest CV acceptance (0.44); motion commands need confirmation |
| 01 / 02 palm sweep right / left | optional: step right / left | Intuitive swipe | Direction 95% / 100% | 01 acceptance 0.49; 02 has 3 accepted-wrong (recall 0.795): **do not map 02 first** |
| 03 palm lifts up / 17 palm lowers | optional: up / down in grid or faster / slower | Intuitive vertical axis | 03 100% up; 17 acceptance 0.92 | 17 has 2 accepted-wrong and is confused with 04 |
| 09 index tap | confirm (nod) | Click-like meaning | Distinct finger flex | Finger-only; gate cannot see it live |

Suggested **first pilot (smallest, safest):** 12 -> greet and 23 -> celebrate (expressive only, no movement). Movement pairs (26/27, 01/02, 03/17) only after a live evaluation with a calibrated gate and explicit approval.

## Not recommended

- **13, 14, 15, 24, 25:** held static poses, duplicate E8 (one, peace, three, like, ok); no benefit and they would conflict with static commands.
- **20, 21:** mutually confusable (9 and 5 CV confusions).
- **04 vs 17, 05 vs 06, 11 vs 18, 22:** start pose or direction ambiguity; wait for human verification.
- **07, 08:** reverse pair with low CV acceptance (0.49, 0.44).
- **Any class -> stop.** Forbidden by policy; `load_mapping` refuses it.

## Safety and process

- Confidence threshold 0.647685 stays; do not lower it to raise acceptance (sealed test is spent).
- Dynamic commands only through `RobotStateService.perform`, with the E8 cooldown shared so a static and dynamic command cannot fire together.
- Required before enabling anything: human verification of the catalogue, live evaluation of the segmentation, user approval of the table, then a config change in a separate approved step.

## Decisions for the owner

1. Approve or reject each candidate row (suggest starting with 12 and 23).
2. Approve movement mappings at all, or keep dynamic expressive-only.
3. Provide Chapters 1-2 to cross-check requirements.
4. Decide whether finger-only classes need a new gate (design work) or stay test-only.
