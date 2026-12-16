# Frontend architecture

React, Vite, TypeScript (strict) and Tailwind CSS in `frontend/`, outside `src/` so the MediaPipe sandbox never copies it. The design source is [design/](design/README.md).

## Run it (PowerShell)

```powershell
cd frontend
npm ci
npm run dev          # http://127.0.0.1:5173
```

Production build: `npm run build`, then `npm run preview` (http://127.0.0.1:4173). Needs Node 22.22 or newer. The backend does **not** need to run: the interface does not talk to it yet.

## Folders

```text
frontend/
  src/
    main.tsx
    app/router.tsx            routes; each screen is loaded when first opened
    components/               ui, layout, feedback, robot, hand, prediction, history
    features/                 overview, studio, lab, robot, performance, guide, settings
    lib/
      realtime/               GestroClient interface, event applier
      mock/                   simulator, robot state machine
      stores/                 small external stores
      gestures.ts, model.ts   the 19 labels; documented model facts
    types/api.ts              mirrors the backend schemas
    styles/                   tokens.css (copy of the design file), globals.css
  tests/                      Vitest
  scripts/ui-audit.mjs        real-browser checks and screenshots
```

A feature does not import another feature. Shared pieces live in `components/` or `lib/`.

## Routes

| Path | Screen |
|---|---|
| `/` | Overview |
| `/studio` | Live Studio (`?gesture=peace` preselects) |
| `/lab` | Testing Lab |
| `/robot` | Robot Controls |
| `/performance` | Model Performance |
| `/guide`, `/guide/:gesture` | Gesture Guide and one gesture |
| `/settings` | Settings |

## Data flow

```mermaid
flowchart LR
  UI[Screens] -->|actions| C[GestroClient]
  C --- SIM[Simulator, now]
  C --- NET[Backend client]
  SIM -->|server events| A[Event applier]
  NET -.-> A
  A --> S[Stores] --> UI
```

The simulator emits the same envelope as `/ws/events` ([contract](backend_api_contract.md)). The applier ignores older sequence numbers and unknown versions.

State is split by how often it changes (robot, predictions, histories, session, preferences). Components subscribe to one value with `useSyncExternalStore`, so a new prediction does not re-render a whole page. Histories keep 50 items. No state library.

## Simulation mode

Without a token the app is in simulation mode: you choose the gesture, score and hand, and fixed rules do the rest. With a token it is live ([camera_integration.md](camera_integration.md)). The browser never asks for the camera.

The simulator follows the backend's robot rules: one accepted `stop` stops; the next command gesture or Resume releases a gesture stop, and only Resume releases a button stop; resume goes to idle; `stop_inverted` does nothing until that rule is approved.

Movement, emotion, speed and mute exist **only in the simulator**. The backend has no endpoints for them.

## Design tokens

`src/styles/tokens.css` is a copy of `design/tokens.css` (a test fails if they differ). `globals.css` points Tailwind's names at the tokens and removes Tailwind's default colours. Components use only those names. Dark mode changes token values through `data-theme` on `<html>`. The robot's eye colour is the one fixed value, taken from the approved preview.

## Live mode

`lib/backend/client.ts` implements the same `GestroClient` interface as the simulator and keeps the token in memory. See [camera_integration.md](camera_integration.md).

## Known limitations

- No connection to the backend; nothing is real recognition.
- Frame rate and latency are not measured and not simulated.
- Per-class results and the confusion matrix are placeholders.
- Testing Lab: only manual simulation works.
- Gesture drawings are simple placeholders, not reference poses, and not checked by users.
- Settings has no camera selection, stability time, sound or diagnostics: nothing behind them exists yet.
- No Content Security Policy yet; add it when the backend serves the build.
- History is lost on reload.
