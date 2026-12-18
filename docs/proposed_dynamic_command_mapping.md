# Proposed dynamic class-to-robot-command mapping (PROPOSAL; not activated)

**Status.** `configs/dynamic_commands.json` stays `"mapping": {}`. Nothing here is loaded by any code. **No class can be assigned a command today, because no class has a verified name** (`docs/dhg_class_names.md`) and no dynamic classifier exists. The table below is therefore a set of rules and 27 empty rows, not guesses.

## Rules for the mapping (proposed)
1. **Never `stop`.** `load_mapping` already refuses it; a stop starts only from the static Stop gesture and is instant.
2. Only commands the robot already accepts (the static set in `configs/gesture_commands.json`: forward, backward, rotate, rotate_left, home, pause, resume_pause, faster, slower, attention, mute, confirm, greet, happy, disappointed, celebrate, dance) may be used; `load_mapping(commands=...)` enforces this.
3. **Prefer expressive or low-risk commands** (greet, happy, celebrate, confirm) for dynamic gestures and keep **motion commands** (forward, backward, rotate, home) for a class only when the gesture's meaning matches (for example a directional movement for a direction), judged by a person after the name is verified.
4. **One command per class, a command may serve more than one class only on purpose.** Most of the 27 classes will have **no** command; an unmapped class is accepted as a prediction but does nothing (`no_mapping`).
5. **Background (class 0) never maps.** A rejected, uncertain or insufficient-data prediction never maps.
6. A dynamic command must pass the same safety path as a static one: cooldown 1200 ms, never overrides a stop, and is held until its stop is released.
7. Activation needs: a verified class name, a model that passed the Task 06 gates, a chosen confidence threshold, your written approval, and the false-command-activation result for the class (a class with a high false-activation rate is not mapped).

## Table (to be filled only after names are verified)
| Class | Verified name | Source | Proposed command | Reason | Approved |
|---|---|---|---|---|---|
| class_01 to class_27 | none yet | none | none | not decidable | no |

## Suggested process
After the names are known: list each class's meaning, choose the subset worth mapping (the number of commands, not 27), write the proposal as one row per mapped class with its reason, review the per-class false-activation rate from the experiment, then you approve and `configs/dynamic_commands.json` is filled in one commit separate from any code.
