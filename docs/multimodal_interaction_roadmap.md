# Multimodal interaction roadmap (not implemented)

Voice, spoken acknowledgements and language models are **not** built. This records how the current design leaves room for them.

## What already exists
- **One action vocabulary:** `configs/robot_actions.json` (ids equal the robot's implemented commands, checked by a test). Gestures, buttons and any future voice command name an action id; none contains robot logic.
- **One place that acts:** `RobotStateService.perform(command, source, gesture)`. Safety (latched stop, busy, pause) lives there, not in the recogniser.
- **Source tracking:** each command carries a source: `gesture` (static), `dynamic_gesture`, `button`. `robot_actions.json` also lists `voice` as a planned source (`command_sources` versus `implemented_sources`).
- **Registry:** `GET /api/v1/gestures/registry` returns actions, static and dynamic gestures together.

## Proposed later steps
1. **Voice commands:** a recogniser (local, no cloud by default) maps phrases to action ids through a phrase table beside `robot_actions.json`; it calls `perform(action, "voice", phrase)`. Stop by voice would need the same instant, never-suppressed path as the stop gesture.
2. **Spoken acknowledgements:** text-to-speech reads the `response` text of the action just performed (already in `robot_actions.json`), respecting the robot's mute state.
3. **Combined voice and gesture:** a short confirmation window, e.g. a gesture selects "Celebrate" and "yes" confirms, or a dynamic gesture only counts if no conflicting voice command arrived. Needs one arbiter that sees all sources before `perform`, extending the gate's rules (duplicate, cooldown, conflict).
4. **Context-aware interaction:** the arbiter reads robot state (paused, busy, position) to explain refusals or choose between meanings (e.g. "again").
5. **Language model (optional):** only to translate free speech into an action id from the fixed vocabulary; it can never create an action the robot lacks, and its output passes the same validation.

## Rules to keep
Stop always wins and is never routed through a model; unapproved or unsupported mappings stay disabled; every source is logged; new modalities start in shadow mode.
