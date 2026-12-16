# Camera integration (Week 2, Task 4)

The web app now shows the real webcam with live recognition. The browser never opens the camera; the Python backend does.

## Run it

```powershell
cd frontend; npm run build; cd ..
.\.venv\Scripts\python.exe backend\run.py
```

Open `http://127.0.0.1:8000/studio`, paste the token printed in the terminal, press **Connect**, then **Start camera**. Show Stop or Palm to stop the robot; only **Resume robot** releases it.

For frontend development (`npm run dev`), start the backend with `$env:GESTRO_ALLOWED_ORIGINS = "http://127.0.0.1:5173"` first.

## How one frame travels

```mermaid
flowchart LR
  CAM[Webcam] --> GRAB[Camera thread: newest frame only]
  GRAB --> WORK[Session thread]
  WORK <--> MP[MediaPipe in the no-network sandbox]
  WORK --> REC[Existing normalization and E8]
  REC --> STOP[Safety stop]
  REC --> EV[/ws/events/]
  WORK --> JPG[Skeleton drawn, JPEG] --> VID[/ws/video/]
```

- No second pipeline: the session reuses `Camera`, `IsolatedVideoLandmarker`, `draw_hands` and `RecognitionService` (which uses the E8 `Recognizer`).
- Old frames cannot pile up: the camera thread keeps one frame, and the browser asks for the next preview only after showing the last.
- The sandbox starts first, then the camera. If the sandbox cannot start, the camera is never opened. There is no unsandboxed fallback.
- Frames stay in memory. Nothing is saved.

## API added

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/session` | State: off, starting (`stage` sandbox or camera), running, stopping, error |
| `POST /api/v1/session/start` | Body `{"skeleton": true}`, answers 202; 409 `SESSION_ACTIVE` if one runs |
| `POST /api/v1/session/stop` | Releases camera and worker; safe to repeat |
| `/ws/video` | First message `{"type":"auth","token":…}`, then `{"type":"next"}` for one binary JPEG (or `{"type":"idle"}`), at most 15 a second |

`system.status` now includes `session`. `performance.metrics` (once a second) carries `fps`, `inference_ms`, `processing_ms`, `latency_ms`, `preview_encode_ms`, `frames_processed`, `frames_skipped`. Predictions are published at most 10 a second, plus immediately when the result changes.

## Safety and lifecycle

- A failed session (sandbox, camera, recognition) always stops the robot. A normal end stops it if it was moving. A latched stop is never released by the session.
- The camera is released on Stop camera, error, server shutdown, and 5 seconds after the last browser disconnects (for example a closed or reloaded tab).
- If the browser loses the backend it shows the robot as stopped and reconnects. A restarted backend has a new token, so the app asks for it again.
- The token is kept in the page's memory only: not in storage, cookies or addresses.

## Measured results (2026-12-10, Windows 11, i5-1135G7, CPU only)

| | Real webcam, 40 s | Validation images replayed at 30 FPS |
|---|---|---|
| Frames processed per second (median) | 29.8 | 29.4 |
| MediaPipe detection | 13.6 ms | 22.3 ms |
| Processing one frame | 16.1 ms | 27.8 ms |
| Capture to result | 17.8 ms | 28.5 ms |
| Frames skipped | 35 of about 1190 | 0 of 896 processed |
| Preview in the client | 13.2 FPS, about 19 kB a frame | not measured |

- Medians of one-second windows. Whether a hand was visible in the webcam run was **not recorded**; the replay column does contain hands.
- Start to running: 4.4 and 4.7 s. Stop camera: 0.6 s. Robot stop request: 5–6 ms. Camera released 5.7 s after the last client left. No Python process remained after the sessions.
- The replay starts from dataset validation images, so it says nothing about live accuracy.

## Checks

- **Same predictions as E8:** 460 validation-image frames (none, one and two hands) through the real sandbox and the new session: 409 hand results compared with direct `Recognizer` calls, 0 differences; all 19 labels appeared. The sealed test set was blocked in that process.
- **Automated:** backend session tests with a fake camera and detector (`backend/tests/test_session.py`), frontend live-mode tests with a stand-in backend (`frontend/tests/live.test.tsx`).
- **Browser:** live screens in headless Edge against the real backend and E8 with a **synthetic** camera and hand: six widths, both themes, axe, overflow, stop and resume, restart, disconnect, wrong token. Screenshots in [screenshots/integration](screenshots/integration).

## Limitations

- Gesture control of the robot is described in [robot_interaction.md](robot_interaction.md).
- `stop_inverted` stops only when held, not on one frame.
- Not yet tried by a person: gestures in front of the webcam with the web app, and unplugging the camera physically (tested with a fake camera only).
- A real browser together with the real webcam has not been run; the two were checked separately.
- No live accuracy has been measured. HaGRID licensing and supervisor approval are still unresolved.
