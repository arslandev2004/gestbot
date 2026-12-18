# Runtime diagnostics (Task 07)

`src/gesturecontrol/diagnostics/` is a standalone, dependency-free (standard library only) monitor. It imports nothing from E8, movement detection, the command engine, the dynamic code or the backend. It is **not wired into the backend yet**; this document says how to do that.

## What it measures

| Item | Source | Unknown is |
|---|---|---|
| Camera FPS | frame-number difference over capture-time span (window of recent frames) | `None` (fewer than 2 frames, zero span, or no frame numbers) |
| Processing FPS | analysed frames per second over the same window | `None` |
| Capture timestamps | the grabber's `time.perf_counter()` stamp, reused as given | `None` |
| Latency | `finished - captured` per frame; mean, median, P95 (linear interpolation), max over the last 5,000 frames | `None` |
| Dropped frames | gaps in the grabber's frame numbers; % = dropped / (processed + dropped) | `None` without frame numbers |
| Hand detection % | frames with ≥1 hand / frames where detection ran; failed and unknown frames are excluded | `None` |
| Movement state | text set by the caller (e.g. `stationary`, `moving`) | `None` |
| Recognition mode | `static`, `dynamic`, `unavailable` (default and for any invalid value) | `unavailable` |
| Last gesture / confidence | set when a gesture is reported; confidence outside 0..1, NaN or non-numeric becomes `None` and is counted | `None` |
| Robot | `connected` (bool) and `state` (text) | `None` |
| Session duration | `start()` to `stop()` (or now) | `None` before a session |

Nothing is estimated: an unmeasured value is `None` (JSON `null`), never 0 or NaN. `snapshot().as_dict()` is JSON-safe (`allow_nan=False` is tested).

## Ordering and validity

`record_frame` rejects, counts (`rejected_by_reason`) and otherwise ignores a record when: a time is NaN/inf, the frame number is not an int, `finished < captured`, capture time goes backwards, or the frame number does not increase. Rejected records change no statistic. The first frame number is a baseline, never a drop.

## Thread safety

One `threading.Lock` guards all state; the snapshot is an immutable copy. Tested with a camera-style writer, three state writers and two readers running at once. The clock is injectable (default `time.perf_counter`).

## How to integrate later (proposal, not done)

In `backend/app/services/camera_session.py`, `_process` already has `number`, `captured` and the finish time (used for `latency_ms`):

```python
diagnostics.record_frame(number, captured, time.perf_counter(), hands=len(hands), failed=False)
```

Call `record_gesture` where the recognition result is published, `set_movement` / `set_recognition_mode` from the router once the dynamic classifier exists (until then leave the mode `unavailable`; do not mark it `dynamic`), and `set_robot` from the robot status. Publish `snapshot().as_dict()` with the existing METRICS event or a new one. The existing `frames_skipped` counter equals `frames_dropped` here, so the two can be cross-checked.

## Limits

- Percentiles use the last 5,000 latencies, not the whole session; `latency_samples` says how many.
- FPS covers the last `window` frames (default 60), so it is the *current* rate, not the session average.
- Dropped frames are only those the grabber numbered and the pipeline skipped; frames lost inside the camera driver are invisible.
- Real-camera behaviour was not measured: no backend or sandbox worker was started (the DHG extraction is running).
