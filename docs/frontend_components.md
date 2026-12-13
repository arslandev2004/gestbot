# Frontend components

| Component | Where | Responsibility |
|---|---|---|
| AppShell | components/layout | sidebar (labels from 1280 px, icons from 1024), drawer below that, header, phone bottom bar, `Ctrl+.`, focus on page change |
| Navigation | components/layout | the seven destinations, `aria-current` |
| Button, ButtonLink | components/ui | primary, secondary, quiet, danger; 44 px high; loading state |
| Panel | components/ui | a titled region |
| StatusBadge | components/ui | icon, words and colour together |
| Facts, EmptyState | components/ui | label and value lists; "nothing here" with a next step |
| ConfirmDialog, Switch, Tabs, Tooltip | components/ui | Radix primitives with our styling |
| Select | components/ui | native select with a label |
| Announcer, Toasts, RouteError | components/feedback | live regions, notifications, error and not-found screens |
| RobotFigure, RobotStage, useRobotPose | components/robot | the robot "Joint", its state in words, speed |
| StopButton, ReleaseNotice | components/robot | stop (never disabled) and the one way to release it |
| HandDrawing, handShape | components/hand | original 21-point placeholder drawings for the 19 labels |
| ScoreMeter | components/prediction | model score with the 0.80 mark |
| CommandHistory, PredictionHistory | components/history | newest first, bounded |
| CameraPanel, Readout, SimulatorPanel | features/studio | camera placeholder, current prediction, simulated input |
| ManualSimulation, trials | features/lab | simulated test trials and summary |

## Rules

- A status is never shown by colour alone.
- Stop has no confirmation and is never disabled. Resume is always a deliberate press.
- A missing measurement reads "Not measured", never 0.
- Anything simulated is labelled.
