# Live shadow-mode test (Task 16 Part C), 2026-12-18

Setup: real backend (`backend/run.py`), real webcam (index 0), real sandbox worker, browser stand-in WebSocket client (`scripts/live_shadow_test.py`). Dynamic model: dyn-v1 + RBF SVM (SHA-256 `1741c781...`), threshold 0.647685, shadow mode (empty mapping). Raw output: `artifacts/results/live_shadow/` (git-ignored).

**Limit of this test: nobody performed gestures.** A hand was visible in only 1.4% of the frames of the long run (24% in the 40 s run, mostly while the session started). So these figures describe speed, availability and false activations on an almost empty scene. They say nothing about live dynamic accuracy, live static accuracy with deliberate gestures, or the stop gesture on the camera.

| Measure | Result (run 2: 90 s requested, 1,498 frames) |
|---|---|
| Camera FPS | 30.6 |
| Processing FPS (frames analysed per second) | 17.9 (per-second samples: mean 18.9, range 15.1 to 20.8) |
| Frames skipped by the newest-frame policy | 37.1% (884 of 2,382) |
| Latency capture to result | median 45.8 ms, p95 95.7 ms, max 188.6 ms (per-second medians 31.5 to 73.1 ms) |
| Sandbox hand inference | per-second median 20.4 to 53.4 ms, mean 31.3 ms (this is the main cost) |
| Shadow cost per frame | median 0.05 ms, p95 0.10 ms; one frame with a classification: 24.9 ms (run 1: 29.5 ms) |
| Dynamic model availability | loaded and verified in both runs; `recognition.dynamic` published for every state change |
| Segments classified | 1 (run 2), result `low_confidence`: no class accepted |
| False activations (accepted dynamic class with no gesture) | 0 in 1,498 frames; 0 in run 1 |
| Robot commands from dynamic classes | 0 (`commands_created` = 0; the only command was the REST stop button) |
| Static results | 603 no-hand, 30 uncertain; none recognised, so no static command |
| REST stop button | 5.9 ms round trip (30.5 ms in run 1), robot state `stopped` |
| Errors / shadow failures | 0 |

Static regression (automated, no camera): `backend/tests/test_dynamic_shadow.py::test_static_results_and_decisions_are_identical_with_and_without_shadow` replays moving and stationary sequences with a "like", "fist" and "stop" label and compares E8 output, command decisions and robot state with and without the shadow: identical. The stop gesture stops the robot on its first frame while the hand moves, with shadow on.

Not measured, still to do with a person at the camera: dynamic gestures performed on purpose (accepted rate, wrong class), static gestures held for commands, the stop gesture on the camera, false activations while a person moves their hand without gesturing. Run `python scripts/live_shadow_test.py 120` while performing them, and read `/api/v1/dynamic/status`.
