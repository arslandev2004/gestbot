# API contract, version 1

Base address `http://127.0.0.1:8000`. This document replaces the draft in [design/01-architecture.md](design/01-architecture.md).

Authenticated requests carry `Authorization: Bearer <token>`. The machine-readable schema is `GET /api/v1/openapi.json` (token needed). The interactive documentation pages are off, because they load scripts from the internet.

## Endpoints

| Method and path | Token | Answers |
|---|---|---|
| `GET /api/v1/health` | no | 200: the process is alive |
| `GET /api/v1/ready` | no | 200 ready, 503 not ready |
| `GET /api/v1/system/status` | yes | 200 |
| `GET /api/v1/model/info` | yes | 200, also when the model failed to load |
| `GET /api/v1/robot/state` | yes | 200 |
| `POST /api/v1/robot/stop` | yes | 200; safe to repeat |
| `POST /api/v1/robot/resume` | yes | 200, or 409 if there is nothing to resume |

### Examples

```json
GET /api/v1/health          {"status": "alive"}
GET /api/v1/ready           {"ready": true, "checks": {"model": true}}
```

```json
GET /api/v1/system/status
{"application": "running", "backend_ready": true, "model": "loaded",
 "camera": "not_initialized", "recognition": "inactive", "robot": "idle",
 "sandbox": "not_checked", "version": "0.1.0"}
```

| Field | Values |
|---|---|
| model | not_loaded, loaded, unavailable, verification_failed |
| camera | not_initialized, initialized, unavailable (this version only reports not_initialized) |
| recognition | inactive, active (this version only inactive) |
| robot | idle, active, paused, stopped, disconnected |
| sandbox | not_checked, available, unavailable, unsupported_platform (this version does not check) |

```json
GET /api/v1/model/info
{"status": "loaded", "verification": "verified", "name": "random_forest_exp_e8",
 "version": "v1", "trees": 100, "input_features": 96, "class_count": 19,
 "classes": ["call", "dislike", "..."], "threshold": 0.8,
 "score_meaning": "Share of the trees voting for the label. Not a calibrated probability."}
```

If loading failed, `status` and `verification` say so and the model fields are `null`.

```json
POST /api/v1/robot/stop
{"state": "stopped", "latched": true, "reason": "stop_button", "revision": 1,
 "updated_at": "2026-12-10T12:00:00Z", "changed": true}
```

`changed` is false when the robot was already stopped. `revision` goes up by one on each state change.

### Testing Lab (token required)

| Method and path | Purpose |
|---|---|
| `GET /api/v1/lab/guided` | Session state; confirmed trials only |
| `POST /api/v1/lab/guided` | Create a session |
| `POST /api/v1/lab/guided/{trial,pause,resume,skip,end}` | Control it; `trial` needs a running camera |
| `POST /api/v1/lab/guided/confirm` | Record, or exclude with a reason |
| `GET /api/v1/lab/results?purpose=` | Totals for development or evaluation |
| `GET /api/v1/lab/export?data=&format=&purpose=` | CSV or JSON file |
| `GET /api/v1/lab/dataset`, `POST .../run`, `POST .../stop` | Dataset test; `train` or `validation` only |
| `GET /api/v1/lab/verification` | The 18 gesture-action checks |

While a camera session runs, a dataset test is refused, and the other way round. See [testing_lab.md](testing_lab.md).

## Errors

```json
{"error": {"code": "INVALID_STATE_TRANSITION", "message": "There is nothing to resume.",
           "timestamp": "2026-12-10T12:00:00Z", "details": {"state": "idle"}}}
```

| Code | Status |
|---|---|
| AUTHENTICATION_FAILED | 401 |
| NOT_LOCAL, INVALID_HOST, FORBIDDEN_ORIGIN | 403 |
| NOT_FOUND | 404 |
| METHOD_NOT_ALLOWED | 405 |
| INVALID_STATE_TRANSITION | 409 |
| VALIDATION_ERROR | 422 |
| INTERNAL_ERROR | 500 |
| MODEL_UNAVAILABLE, MODEL_VERIFICATION_FAILED | 503 |

RECOGNITION_FAILED, CAMERA_UNAVAILABLE and SANDBOX_UNAVAILABLE arrive as `application.error` events and as the session's `error`. SESSION_ACTIVE (409) is returned by session start. INVALID_COMMAND is not returned yet. The session endpoints and `/ws/video` are listed in [camera_integration.md](camera_integration.md).

## WebSocket `/ws/events`

1. Connect with an allowed `Origin` (browsers send it automatically).
2. Within 5 seconds send `{"type": "auth", "token": "<token>"}`.
3. Receive three events: `system.status`, `model.status`, `robot.state`.
4. Receive further events as things happen.

The client sends nothing else. Commands go through REST.

### Envelope

```json
{"event_id": "9f1c...", "type": "robot.state", "timestamp": "2026-12-10T12:00:00Z",
 "schema_version": 1, "sequence": 4,
 "payload": {"state": "stopped", "latched": true, "reason": "stop_button",
             "revision": 1, "updated_at": "2026-12-10T12:00:00Z"}}
```

`sequence` increases for every event the server makes; gaps are normal.

| Type | Payload | Sent today |
|---|---|---|
| system.status | as `/system/status` | on connecting |
| model.status | as `/model/info` | on connecting |
| robot.state | robot status | on connecting and on change |
| robot.command | `{"command": "stop", "source": "user"}`; a gesture stop adds `source: "gesture"`, `gesture`, `prediction_id` | yes |
| recognition.prediction | `{"predictions": [...]}` | only when frames are processed (tests) |
| application.error | `{"code", "message"}` | on a recognition failure |
| performance.metrics | not defined yet | no |

### Prediction

```json
{"prediction_id": "1a2b...", "timestamp": "2026-12-10T12:00:00Z", "status": "recognized",
 "label": "palm", "score": 0.95, "handedness": "Right", "hand_id": 0,
 "accepted": true, "rejection_reason": null}
```

| status | accepted | label and score | rejection_reason |
|---|---|---|---|
| recognized | yes | yes | none |
| no_gesture | yes | yes | none |
| uncertain | no | yes | below_threshold |
| no_hand | no | no | no_hand |
| not_detected | no | no | detector_failed |
| error | no | no | invalid_landmarks or recognition_failed |

`hand_id` is the position in the frame; hands are not tracked between frames. No landmarks or images are ever sent.

### Close codes

| Code | Meaning |
|---|---|
| 1000 | normal, or the client sent more than 1,024 characters |
| 1001 or 1012 | server shutting down |
| 1008 | authentication failed |
| 1009 | message over 4,096 bytes |
| 1011 | sending to this client failed or took over 5 seconds |
| 1013 | too many clients, or this client fell too far behind |

A wrong `Origin` or `Host` is refused during the handshake (HTTP 403), before the socket opens.

When a client falls behind, older predictions and metrics are dropped first; the newest is kept. When the **last** client disconnects, an active or paused robot becomes `disconnected`. Reconnecting does not resume it.
