# Frontend testing

From `frontend/`:

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm run audit:ui     # after build; uses the installed Microsoft Edge
```

To check the development server (React warnings show only there): run `npm run dev`, then in a second window
`$env:AUDIT_URL = "http://127.0.0.1:5173"; npm run audit:ui`.

## What is covered

| Check | Covers |
|---|---|
| `tests/contract.test.ts` | the 19 labels, threshold and stop gestures match the Python side; tokens match the design |
| `tests/robot.test.ts` | state machine, latched stop, no gesture release, conflicts, bounded history, old events ignored |
| `tests/app.test.tsx` | all routes, navigation focus, keyboard stop, simulated session, lab, guide, theme |
| `scripts/ui-audit.mjs` | 8 pages × 6 widths × 2 themes: overflow, layout, 24 px targets, axe rules (WCAG 2.2 AA tags, at 320, 1024, 1440), console, outside requests; 200% text, text spacing, drawer focus, Tab order, focus visibility, reduced motion |

## Results (2026-12-10, Windows 11, Edge headless)

Type check and lint clean; 34 tests passed; production build passed (first JavaScript file 138 kB gzip, target 200 kB); audit of 96 page checks: no findings on the production build or the development server. Screenshots: [screenshots/frontend/](screenshots/frontend/).

## Not verified

- No test with Windows Narrator or NVDA, and no test by a person using only a keyboard.
- Windows high-contrast mode, real touch devices and browsers other than Edge.
- Automated checks find only part of the WCAG criteria; this is not a conformance claim.
- Performance under frequent live updates, since none exist yet.

Since Week 2 Task 5 the audit also screenshots each robot behaviour (`docs/screenshots/interaction`) and checks that the robot moves and stays inside the stage.
