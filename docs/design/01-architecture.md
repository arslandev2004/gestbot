# Application architecture

## Shape

One local application (a modular monolith): a FastAPI process that serves the built React app and its API on `127.0.0.1`, plus the existing sandboxed MediaPipe worker.

```mermaid
flowchart LR
  subgraph browser[Browser: presentation only]
    UI[React app]
  end
  subgraph server[FastAPI process on 127.0.0.1, never loads MediaPipe]
    API[API and WebSockets]
    SESSION[Session service: sole camera owner]
    CAM[vision.camera]
    REC[models.recognizer]
    SMOOTH[Smoother]
    CMD[Command interpreter]
    ROBOT[Robot state machine]
  end
  subgraph box[Windows AppContainer, no network]
    MP[MediaPipe worker]
  end
  UI <-->|REST, events, preview frames| API
  API --> SESSION
  SESSION --> CAM
  SESSION <-->|unnamed pipes| MP
  SESSION --> REC --> SMOOTH --> CMD --> ROBOT --> API
```

## Boundaries

| Responsibility | Module | Status | Input to output |
|---|---|---|---|
| Computer vision | `vision/` | exists | frame to 21 landmarks and handedness |
| Feature engineering | `features/`, `models/experiments.apply` | exists | landmarks to 96 numbers |
| Model inference | `models/recognizer.Recognizer` | exists | hands to `Recognition` (label, score, status) |
| Prediction smoothing | `control/smoothing.py` | to build | per-frame results to stable gesture |
| Command interpretation | `control/commands.py` | to build | stable gesture to command or rejection |
| Robot state | `control/robot.py` | to build | command to new state |
| API | `api/` | to build | state and events to JSON and JPEG |
| Presentation | `frontend/` | to build | events to pixels |

Rules:
- `control/` is pure Python: no camera, web or model imports, so it is testable with made-up inputs.
- The frontend never sees features or the model, and never decides whether a prediction is accepted. It displays what the server decided.
- The server is the authority on robot state. The browser animates it.
- Existing scripts keep working; the server reuses their parts and does not replace them.

## Reuse

| Existing | Used for |
|---|---|
| `Camera`, `load_camera_settings` | open, read, release |
| `IsolatedVideoLandmarker` | sandboxed detection |
| `HandPipeline.process`, `next_timestamp_ms` | detection step and timestamps |
| `Recognizer` | pinned model, batched hands, 0.80 rejection |
| `drawing.draw_hands` | skeleton on the preview |
| `netcheck.watch_sockets` | privacy diagnostics |
| `guided.build_plan`, `score_trial`, `summarize_trials` | Testing Lab guided mode |
| `splits.load_partition`, `block_sealed_test` | development-data testing |

`RecognitionPipeline` mixes recognition with OpenCV drawing for the preview window. The server needs a headless loop built from the same parts, not a copy of the mathematics.

## Camera ownership

The **server** owns the camera. The browser never calls `getUserMedia`, so there is one camera owner and one inference session.

- One `SessionService`, one lock, at most one session. A second start returns "busy".
- The capture loop runs in its own thread. Only that thread talks to the worker, because the pipe protocol is not thread-safe.
- Between the thread and the async server sits a one-item "latest value" slot, so a slow browser cannot build up a queue.
- The camera is released on stop, on error, on server shutdown and a few seconds after the last browser disconnects.

## API contract (draft)

**Superseded for what is built** by [backend_api_contract.md](../backend_api_contract.md): paths start with `/api/v1`, the event envelope and names differ, and `/ws/events` authenticates with its first message. The rest below is still a plan.

REST (commands and slow data):

| Method and path | Purpose |
|---|---|
| `GET /api/health`, `/api/model`, `/api/session` | readiness, model facts, current state |
| `POST /api/session/start`, `pause`, `resume`, `stop` | camera and recognition lifecycle |
| `POST /api/robot/stop`, `reset`, `command` | emergency stop, release, manual control |
| `GET /api/evaluation/summary`, `/api/gestures` | stored results, gesture and action list |
| `GET`, `PUT /api/settings` | preferences |
| `POST /api/lab/sample` | recognise one training or validation sample |

WebSocket `/ws/events` (JSON): `{"v":1,"type":"...","seq":0,"ts":0,"data":{}}`

| Type | When | Rate limit |
|---|---|---|
| `hello`, `camera.state`, `system.status` | on change | none |
| `recognition.frame` | latest prediction, for readouts | at most 10 per second |
| `recognition.stable` | smoothed gesture changed | none |
| `command.accepted`, `command.rejected`, `robot.state` | on change | **never throttled** |
| `metrics` | FPS and latency | 1 per second |
| `error` | on failure | none |

WebSocket `/ws/video`: binary JPEG preview, at most 15 per second, latest frame only; the browser acknowledges each frame before the next is sent. The skeleton is drawn on the server, so it always matches its frame.

Why not MJPEG over `<img>`: it is simpler, but gives no backpressure or stall detection and is harder to protect with a token. JPEG encoding cost is **not yet measured**.

## Safety behaviour

- **Smoothing (proposal, to be tuned on live trials):** a gesture is stable when the same label is accepted for at least 350 ms and 3 frames. The 0.80 threshold is unchanged. A discrete action does not repeat until a neutral or different state is seen.
- **Stop is asymmetric (approved):** one accepted `stop` or `palm` frame stops the robot. A false stop is harmless; a late stop is not. (Since 2026-12-10 only `stop` does.)
- **Release is deliberate:** an emergency stop is latched and released only by an on-screen button, never by a gesture.
- **Two hands:** if either shows stop, stop. Otherwise two different commands are a conflict and nothing runs.
- **Disconnects:** the server stops the robot when the last browser disconnects; the browser shows it stopped when it loses the server.

## Privacy and local security

- MediaPipe stays in the AppContainer. No unrestricted fallback.
- Bind to `127.0.0.1` only. Binding is not enough, because any web page open in the browser can try to reach localhost, so also: check the `Host` and `Origin` headers, require a random per-run token on every request and socket, send no permissive CORS headers.
- Serve all scripts, styles and icons locally; set a Content Security Policy that blocks other origins.
- No frame is written to disk. Logs hold events and numbers only.
- The server process has network access (it must serve the browser). Only MediaPipe is network-blocked.
- The sandbox copies `src/gesturecontrol` and `configs` on every start, so `frontend/` stays outside both.
- FastAPI 0.167 depends on `opentelemetry-api`. By itself it exports nothing; do not install an OpenTelemetry SDK or exporter, and check this when installing.

## Dependencies (checked 2026-12-10, nothing installed)

| Backend | Version | Frontend | Version |
|---|---|---|---|
| fastapi | 0.167.0 | react, react-dom | 19.3.1 |
| uvicorn | 0.56.0 | vite, @vitejs/plugin-react | 8.4.2, 6.3.1 |
| websockets | 17.4 | typescript | **6.0.3**, not 7: typescript-eslint supports below 6.1 |
| pydantic (via fastapi) | 2.14.4 | tailwindcss, @tailwindcss/vite | 4.3.5 |
| httpx (tests) | 0.29.0 | react-router | 8.5.4 (needs Node 22.22+) |
| | | lucide-react, radix-ui | 1.89.0, 1.8.4 |
| | | recharts | 3.11.3 |
| | | vitest, @testing-library/react, jsdom | 5.1.2, 16.3.3, 31.1.0 |
| | | @playwright/test | 1.66.0 |

The backend set resolved with `pip install --dry-run` against `requirements.lock.txt`. Starlette 1.10 also names `httpx2` for its optional extras, so confirm the test client's needs on install. Frontend versions come from the npm registry with Node 24.20; they are compatible on paper and not yet installed or built.

Left out on purpose: a state library, a data-fetching library, an animation library, a CSS-in-JS library, a database, Docker.
