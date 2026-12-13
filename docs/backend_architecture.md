# Backend architecture

## Picture

```mermaid
flowchart LR
  UI[Browser, later] -->|REST commands| API[FastAPI routes]
  API --> ROBOT[Robot state]
  API --> MODEL[Model service]
  MODEL --> ADAPTER[Adapter] --> REC[Existing Recognizer, E8]
  WORKER[Sandboxed MediaPipe, started by the camera session] --> RECS[Recognition service]
  RECS --> MODEL
  RECS --> CMD[Command service: safety stop] --> ROBOT
  RECS --> EV[Event manager]
  ROBOT --> EV
  CMD --> EV
  EV -->|WebSocket events| UI
```

## Folders

```text
backend/
  run.py                    start the server
  app/
    main.py                 create_app(): builds the application
    dependencies.py         the services, created once
    core/                   config, security, lifecycle, exceptions, logging
    api/routes/             health, system, model, robot
    api/websocket/          events (endpoint), manager (queues)
    schemas/                shapes of every message
    services/               model, recognition, command, robot state, system
    adapters/               recognizer_adapter: the only door to the AI code
  tests/
```

The server code is outside `src/gesturecontrol` on purpose: the sandbox copies that package for MediaPipe, which must not need web libraries.

## What happens at startup

1. Settings are read and checked. Bad settings stop the program.
2. `create_app()` builds the routes and services. Nothing heavy happens yet.
3. The lifespan loads the model once, in a thread, and verifies it (checksum, transformation fingerprint, class order, feature count, tree count).
4. If that fails, the server still runs and reports why. It never uses an unverified model.

Startup opens no camera and starts no sandbox; they start on request ([camera_integration.md](camera_integration.md)). Shutdown releases them and closes the WebSockets.

## One frame, once the camera is connected

`RecognitionService.process_hands(hands, width, height)`:

1. classify each hand with the existing `Recognizer` (same preprocessing, threshold 0.80),
2. turn each result into a `Prediction`,
3. apply the safety stop **first**,
4. publish the event. Publishing only queues, so it cannot delay anything.

Tests call this today with a stand-in recognizer.

## Robot states

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> active
  active --> paused
  paused --> active: resume
  active --> disconnected: last client gone
  paused --> disconnected: last client gone
  idle --> stopped: stop
  active --> stopped: stop
  paused --> stopped: stop
  disconnected --> stopped: stop
  stopped --> idle: resume
  disconnected --> idle: resume
```

- `stopped` and `disconnected` are left only by Resume, and Resume goes to `idle`, so nothing moves by itself.
- One accepted `stop` or `palm` frame stops the robot. There is no smoothing.
- A recognition failure stops a moving or paused robot.
- No endpoint moves the robot yet; `activate` and `pause` are used by tests until the command engine exists.

**Open decision:** the design also maps `stop_inverted` to Stop, but the one-frame rule was approved for `stop` and `palm` only. So `stop_inverted` currently does **not** stop. Decide this with the command engine.

## Terms for the viva

| Term | Plain meaning |
|---|---|
| FastAPI | the Python library that turns functions into web endpoints |
| Endpoint | one address the browser can call, such as "stop the robot" |
| Pydantic schema | a checked description of a message; wrong data is refused |
| Application factory | a function that builds the app, so tests can build their own |
| Lifespan | code that runs once at start and once at shutdown |
| Dependency injection | the app is given its recognizer, so a test can give it a fake one |
| Adapter | a thin layer so the server does not depend on AI code details |
| WebSocket | a connection that stays open, so the server can send news at once |
| Bounded queue | a waiting line with a maximum length, so memory cannot grow without limit |
| Latched stop | once stopped, it stays stopped until a person releases it |

## Limitations

- Camera, detector and preview are described in [camera_integration.md](camera_integration.md).
- Robot state and events live in memory and reset on restart.
- One user on one computer; no accounts.
- Frame rate and latency through the server are **not measured**, because no frames flow through it. The 20 FPS and 100 ms targets stay open.

## Frontend, later

The React app will get the token, call REST for commands, listen on `/ws/events` and show the snapshot it receives on connecting. How the app receives the token without the user copying it is still to be designed. The browser never opens the camera.
