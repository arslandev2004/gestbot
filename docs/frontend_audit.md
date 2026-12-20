# Frontend audit (before the redesign, 2026-12-20)

Start state: commit `b4dc72e` plus 169 uncommitted paths (kept). Backup: `artifacts/backups/pre_redesign_20261220.zip` (frontend src/tests, backend app, progress doc).
Before screenshots (1366x768 dark): `artifacts/ui_redesign/before/`.

## Routes and what they hold
| Route | Content | Notes |
|---|---|---|
| `/` Overview | status table, model facts, activity counters, history | developer-facing: model contract, simulated counters, five status badges |
| `/studio` Live Studio | camera + gesture-driven delivery robot, mission, gesture control, dynamic readout, simulator | the delivery experience |
| `/imitation` Humanoid Studio | 4 internal tabs: Live Imitation, Gesture Academy, Teach & Replay, ASL Test | tabs inside the page, a second camera panel |
| `/lab` Testing Lab | live test, guided test, dataset test, model test, results, manual simulation | research-grade, several tabs |
| `/robot` Robot Controls | manual control of the delivery robot | |
| `/performance` Model Performance | offline metrics, confusion matrices | |
| `/guide`, `/guide/:g` Gesture Guide | control + dynamic gesture guide, detail | duplicates the Academy browser |
| `/settings` | appearance, camera, simulation | |

## Problems found
- Eight sidebar items for what are four experiences; "Humanoid Studio" and "Live Studio" are easy to confuse.
- Gesture learning lives in two places (Guide and Academy tab) with different vocabularies.
- Camera/connection controls and badges repeat on every page (header chips, panel badges, Connect panel, Overview status table).
- Technical wording on ordinary pages (model names, thresholds, simulated counters, API/contract text).
- ASL Test, Teach & Replay and Academy are tabs inside a page; no way to reach them from the sidebar.

## Reusable
AppShell, Panel, Button, StatusBadge, Tabs, Switch, Select, ConfirmDialog, EmptyState; ImitationPage/ImitationView (3D), Teach, AslTest, Academy Browser, GuidePage, LabPage sections, PerformancePage, SettingsPage, DeliveryStage, all stores and the realtime client.

## Route migration (old URLs keep working)
`/imitation` -> `/studio/mirror`; `?activity=teach` -> `/studio/teach`; `?activity=asl` -> `/studio/signs`; `?activity=academy` -> `/library`;
`/studio` -> hub (delivery moves to `/studio/deliver`); `/guide(/:g)` -> `/library(/:g)`; `/lab` -> `/practice`; `/performance` -> `/practice/advanced`.

## Regression risks
Tests that open `/studio` and `/imitation` and click the old tabs; camera lifecycle when moving between workspaces (one session, cleanup on leaving); ASL switch must turn off when leaving Signs; STOP must stay in the shell on every page.
