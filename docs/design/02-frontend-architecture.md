# Frontend architecture

## Folders

```
frontend/                      outside src/, so the sandbox never copies it
  index.html
  package.json  vite.config.ts  tsconfig.json  playwright.config.ts
  src/
    main.tsx
    app/          router, AppShell, providers, error boundary
    features/
      overview/  studio/  lab/  robot-controls/  performance/  guide/  settings/
    components/
      ui/         buttons, inputs, tabs, dialog, tooltip, switch (shadcn style)
      status/     StatusIndicator, Metric, EmptyState, ErrorState
      camera/     CameraPanel
      prediction/ PredictionReadout, ScoreMeter
      robot/      RobotStage, RobotFigure, expressions
      history/    CommandHistory
    lib/
      api/        typed REST client
      realtime/   socket client, reconnect, stores
      a11y/       announcer
      format/     numbers and times
    styles/       tokens.css (copied from docs/design), globals.css
    types/        event and API types
  tests/e2e/
```

A feature folder may use `components/` and `lib/`, never another feature.

## State: split by how often it changes

| Store | Changes | Who re-renders |
|---|---|---|
| Video frame | up to 15 per second | nothing in React: drawn straight to a `<canvas>` |
| Prediction | up to 10 per second | `PredictionReadout` only |
| Robot state | on events | `RobotStage`, stop controls |
| Metrics | 1 per second | `Metric` items only |
| Command history | on events, capped at 50 | `CommandHistory` only |
| Session and connection | rare | shell status, controls |
| Preferences | rare | whole app, which is acceptable |

Each store is a small object read with React's `useSyncExternalStore` and a selector, so no state library is needed and a prediction never re-renders the page. Local UI state stays in the component.

## Data flow rules

- One socket client for the whole app, created once.
- REST for actions; the resulting state arrives as events. The UI does not assume success.
- Exception: emergency stop updates the robot on screen immediately and is sent by REST as well as shown from events.
- Messages with an old `seq` are ignored. After reconnecting, fetch `GET /api/session` before trusting events.
- Unknown message versions or types are ignored and logged.

## Loading and size

Routes are loaded on demand. Recharts is only in the Model Performance chunk. Icons are imported one by one. Fonts are system fonts.

## Testing

| Level | Tool | Covers |
|---|---|---|
| Server logic | Pytest | smoother, interpreter, robot state machine, API security |
| Components | Vitest, Testing Library | states, keyboard use, announcements |
| End to end | Playwright | journeys against a server with a **simulated** camera and recogniser |

Playwright downloads its own browsers; it can instead use the installed Edge or Chrome, which avoids that download.
