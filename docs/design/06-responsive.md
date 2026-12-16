# Responsive layout

| Width | Navigation | Live Studio | Other screens |
|---|---|---|---|
| 1440 | sidebar 232 px with labels | camera and robot side by side, readout under them, activity and performance beside each other below | two or three columns |
| 1280 | sidebar 232 px | same; panel height limited so readout stays visible at 720 px tall | two columns |
| 1024 | rail 64 px, labels as tooltips and accessible names | camera and robot side by side, activity below | two columns |
| 768 | drawer behind a menu button | camera full width, robot beside the readout below it | one column |
| 390 | drawer | status, camera, prediction, robot (compact), history collapsed; fixed bottom bar with camera control and Stop robot | one column |
| 320 (400% zoom) | drawer | one column, nothing scrolls sideways | tables scroll inside their own region |

Rules:
- Fluid grid and `minmax(0, 1fr)`; no fixed panel widths.
- The camera keeps its aspect ratio (`aspect-ratio: 4 / 3`, `object-fit: contain`), so it is never stretched or cropped.
- Pages scroll vertically. Content is never clipped to force one screen.
- The bottom bar reserves its own space so it hides no focused control.
- At 200% text size controls wrap instead of truncating.
- Phones get a different order and a bottom bar, not a shrunken desktop. Phone use is for review: the camera is still the laptop's, because the server owns it and only listens locally.
