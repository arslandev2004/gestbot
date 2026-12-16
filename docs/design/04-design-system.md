# Design system

## Direction: "calm instrument"

Gestro measures a hand and moves a robot, so it should look like a well-made instrument that is friendly to use: warm paper surfaces, ink text, one teal for actions, amber only for the robot's character and the thumb in skeletons. Structure comes from space, alignment and thin rules rather than boxes inside boxes.

| Choice | Reason |
|---|---|
| Teal primary | distinct from the default blue or purple of AI products; holds contrast in both themes |
| Amber secondary | ties the robot to the landmark drawing, where the thumb is orange |
| Warm neutrals | calmer than pure white or blue-black for long sessions |
| Camera well always dark | video looks the same in both themes |
| Red reserved | only stop and destructive actions, so stop is found instantly |
| No gradients, glow or glass | they carry no information and cost rendering time |

## Logo

An open ring, like a "G", whose crossbar is one bone ending in a joint node: a hand landmark turned into a letter. One colour, legible at 16 px, with the word "Gestro" in semibold beside it. It is drawn in the preview and is original artwork.

## Tokens

[tokens.css](tokens.css) is the source of truth. Components use semantic names only; dark mode changes token values, never component styles.

| Group | Values |
|---|---|
| Space | 4, 8, 12, 16, 24, 32, 48, 64 px |
| Radius | 4 (inputs), 8 (buttons), 12 (panels), full (pills) |
| Type sizes | 12, 14, 16, 20, 24, 32 px, in rem |
| Weights | 400 body, 500 labels, 600 headings |
| Line height | 1.25 headings, 1.5 text |
| Shadows | two levels: raised, floating. Panels use borders, not shadows |
| Motion | 100 ms press, 200 ms change, 360 ms robot or panel; 0 with reduced motion |
| Layers | sticky 100, navigation 200, popover 300, dialog 400, toast 500 |
| Breakpoints | 480, 768, 1024, 1280, 1440 px |

Contrast of 49 foreground and background pairs per theme was computed from the token values: all meet 4.5:1 for text and 3:1 for control outlines and focus. This checks the tokens, not a finished interface.

Theme choice: System (default), Light, Dark.

## Typography and layout

- Fonts: Segoe UI Variable with system fallbacks; Cascadia Code or Consolas for technical values. Nothing is downloaded.
- One `h1` per page (24 px), section `h2` (20 px), subsection `h3` (16 px). Nothing larger than 32 px, which is kept for the current gesture name.
- Body 16 px, secondary 14 px, 12 px only for short labels. Text lines at most 68 characters.
- Scores, FPS and latency use `font-variant-numeric: tabular-nums` and fixed minimum widths, so digits do not make the layout jump.
- Related items 8 px apart, groups 16 px, sections 32 px.
- A panel (border, radius) is for a distinct tool such as camera or robot. Lists of facts use headings and dividers.

## Icons

Lucide, 20 px, 1.75 stroke, one style. An icon never replaces a word on a primary or safety control.

## Voice

Plain and specific: "No hand detected. Hold your hand inside the frame." Say "model score", never "confidence" or "accuracy" for a single prediction. Mark simulated values "Simulated".
