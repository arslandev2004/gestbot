# STOP safety policy (decided 2026-12-18)

**Decision (final):** STOP stays instant, even while the hand is moving. Nothing in the movement or dynamic path may delay, hold back or override it.

## Rules

1. **STOP executes immediately.** A recognised E8 result whose label is in `instant_stop` of `configs/gesture_commands.json` (today `stop`) is acted on in the frame it appears. The existing command engine already does this (`CommandService.handle`), and it was not changed.
2. **STOP overrides dynamic recognition.** In the router a stop in the frame gives `Route.STOP` before anything else is decided. No dynamic prediction is made for that frame, and no dynamic command is produced.
3. **STOP cancels active temporal sequences.** The sequence buffer is cleared, the segment being collected is dropped without being classified, and movement that continues afterwards is not turned into a gesture until the hand has been still again (`waiting_for_stillness`).
4. **Movement detection cannot suppress STOP.** The movement state decides only whether *other* static results are masked. `mask_static` never alters a recognised stop, and `static_allowed(state, "stop")` is true in every state.
5. **A stop is honoured even when the frame itself is bad:** an out-of-order or non-finite timestamp, a failed detection or no hand in the frame do not hide a stop that E8 reported.
6. **Dynamic gestures can never stop or release the robot.** `load_mapping` refuses `stop`, and a dynamic command goes through `RobotStateService.perform`, which refuses everything but stop while the robot is stopped. Only the Resume button releases a stop (Task 02, unchanged).

## What this costs (accepted)

While the hand moves, a moving hand may be misread by E8 as `stop`. In the Task 04 pilot 4 of 54 videos halted the robot (2 during the gesture), in runs of up to 39 consecutive frames, so a few-frames debounce would not have removed them. This policy accepts those false halts as the price of an unconditional emergency stop. Reducing them is a recognition problem (for example the dynamic classifier, or E8 retraining with moving examples), not a reason to delay STOP.

## Where it is enforced and tested

* `src/gesturecontrol/realtime/router.py`: `RecognitionRouter.process` (stop first, `_discard`, `_wait_for_stillness`), `mask_static`.
* `src/gesturecontrol/movement/detector.py`: `static_allowed`, `instant_stop_labels` (the stop label must be in the command configuration).
* `src/gesturecontrol/realtime/dynamic_classifier.py`: `load_mapping` refuses `stop`.
* Tests in `tests/test_realtime_router.py`: `test_no_movement_setting_can_suppress_stop` (always-moving, default and never-moving detectors), `test_stop_is_routed_in_every_movement_state`, `test_stop_survives_bad_input_of_every_kind`, `test_stop_in_a_frame_with_two_hands_wins_over_the_other_hands_command`, `test_stop_cancels_the_temporal_sequence_and_what_it_collected`, `test_a_stop_during_classification_time_never_reaches_the_classifier`, `test_the_dynamic_path_has_no_way_to_produce_a_stop_command`, `test_masking_is_a_pure_function_that_never_alters_a_stop`; and in `tests/test_movement.py`: `test_stop_is_never_held_back_while_other_labels_wait`.

## Not covered (needs the live app)

The router is not connected to the application yet. When it is, the integration test must show with a webcam that a stop shown during a movement halts the robot in the same frame as without the router, and that the measured stop latency does not increase.
