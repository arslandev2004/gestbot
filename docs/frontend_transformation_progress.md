# Frontend transformation progress (resume point)

Rules: no commits/pushes, no retraining, STOP untouched, old URLs redirect, backups in `artifacts/backups/`.
Tools: screenshots `node artifacts/ui_redesign/shoot.mjs <outDir> WxH <dark|light> <paths...>` (set `MSYS_NO_PATHCONV=1` in Git Bash; backend on :8000 serves `frontend/dist`).
Tests: backend `.venv/Scripts/python.exe -m pytest backend/tests -q`; frontend `powershell -NoProfile -Command "Set-Location 'C:\Users\Admin\Desktop\projects\gestbot\frontend'; npm.cmd test"`; `npm run typecheck|lint|build`.

| Phase | Status |
|---|---|
| 0 audit, backup, before screenshots | done (`docs/frontend_audit.md`) |
| 1 navigation (6 items, redirects, `app/navigation.ts`) | done; tests updated, 184/184 frontend pass |
| 3 Overview redesign | done (hero, experience tiles, real activity); real preview images captured |
| 4 Live Studio hub (2x2, static previews, fits 1366x768) | done |
| 5 workspaces (Mirror Me, Deliver, Signs, Teach) | routes + fixed layouts in place; user-facing wording "Hand poses / Hand movements"; Teach unsaved-guard + timeline still TODO |
| 6 Library, 7 Practice Lab | tabbed pages wired; detail view/summary polish TODO |
| 5 Teach guard + timeline placement | guard done and tested; controls visible at 1366x768 |
| 12/14 screenshots | after/ captured; partial visual review |
| 15 report | `docs/frontend_transformation_report.md` written (honest partial) |
| 2, 8, 9, 10-11 | not done, see report limitations |
