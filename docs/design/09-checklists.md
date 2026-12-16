# Checklists

Unticked: to verify on the built interface. Nothing here is claimed as passed.

## Accessibility (target WCAG 2.2 AA)

Reference: [WCAG 2.2](https://www.w3.org/TR/WCAG22/), Recommendation of 12 December 2024.

- [ ] 1.1.1 Text alternatives for robot, drawings, charts, camera panel
- [ ] 1.3.1 Landmarks, headings in order, labelled tables and forms
- [ ] 1.4.1 Every status has icon or words besides colour
- [ ] 1.4.3 Text contrast 4.5:1 (large text 3:1)
- [ ] 1.4.4 Text at 200% without loss
- [ ] 1.4.10 Reflow at 320 CSS px (video and data tables are exceptions)
- [ ] 1.4.11 Controls, focus and chart marks 3:1
- [ ] 1.4.12 Survives increased text spacing
- [ ] 1.4.13 Tooltips dismissible, hoverable, persistent
- [ ] 2.1.1, 2.1.2 All by keyboard, no trap
- [ ] 2.1.4 No single-character shortcuts
- [ ] 2.2.2 Continuous motion and live updates can be paused
- [ ] 2.3.1 No flashing above three per second
- [ ] 2.4.3, 2.4.7, 2.4.11 Logical focus order, visible, not hidden by the bottom bar
- [ ] 2.5.7 Sliders usable without dragging
- [ ] 2.5.8 Targets at least 24 px (ours: 44 px)
- [ ] 3.2.6 Help link in the same place on every screen
- [ ] 3.3.1 Errors named and described in text
- [ ] 4.1.2, 4.1.3 Names, roles, states; status messages announced without moving focus
- [ ] Reduced motion honoured (2.3.3 is level AAA; we adopt it anyway)
- [ ] Skip link; focus moves to the page heading on navigation
- [ ] Checked with keyboard only and with Windows Narrator or NVDA
- [ ] Checked in light, dark and Windows high-contrast modes

Known limit: making gestures needs hand movement and sight of the camera. Manual simulation and Robot Controls give a keyboard path to every robot action.

## Performance

Targets, not measurements.

| Measure | Target |
|---|---|
| Recognition rate with a hand | 20 FPS (measured so far: about 14 in the replay benchmark, so **not met**) |
| Gesture held to robot starting | at most 500 ms, p95 (includes the stability time) |
| Stop gesture to robot stopped | at most 300 ms, p95 |
| Stop button to robot stopped on screen | at most 100 ms |
| Preview | 15 FPS, never queued |
| Prediction updates to the browser | at most 10 per second |
| React commits in Live Studio | at most 12 per second |
| Robot animation | 60 FPS, transform and opacity only |
| Initial JavaScript | at most 200 KB gzip, charts excluded |
| History | 50 items |

- [ ] Measure server cost of JPEG encoding and its effect on recognition
- [ ] Measure browser CPU and memory over 10 minutes: no growth
- [ ] One camera, one worker, one model load
- [ ] No animation library, no blur effects, no remote asset

Hardware reported by Windows: Intel Core i5-1135G7 (11th gen, 4 cores, 8 logical), 16 GB, CPU only. The browser shares that CPU with recognition.

## Privacy and honesty

- [ ] Camera starts only after a click, never on page load or reconnect
- [ ] "Camera on" visible on every screen, with Stop
- [ ] Camera released on stop, error, shutdown and when no browser is connected
- [ ] MediaPipe only in the AppContainer; diagnostics show the network test
- [ ] Server on 127.0.0.1 with Host, Origin and token checks
- [ ] No analytics, remote fonts, CDN or uploads
- [ ] No frames, photographs or participant identifiers stored or shown
- [ ] Sealed test partition unreachable from the API
- [ ] Simulated and development data labelled on screen
- [ ] "Validation accuracy" never presented as live accuracy
- [ ] Model score labelled as an uncalibrated vote share
- [ ] No figure shown that was not measured; SVM and KNN say "not trained"
