# Components

## States every interactive component defines

| State | Rule |
|---|---|
| Default | outline or fill with 3:1 against its background where the shape is needed to find it |
| Hover | fill or underline change; never the only cue; no movement of layout |
| Focus-visible | 2 px `--color-focus` outline, 2 px offset, never removed |
| Active | `--color-primary-active` or sunken fill |
| Disabled | muted, not clickable, with the reason visible or in a description |
| Loading | spinner plus verb ("Starting"), width unchanged, `aria-busy` |
| Error | icon, message in text, linked with `aria-describedby` |

## Catalogue

| Component | Variants | Primitive | Extra states and notes |
|---|---|---|---|
| Button | primary, secondary, quiet, danger | native `button` | loading; one primary per view |
| Icon button | quiet, outlined | native `button` | 44 px target, `aria-label`, tooltip |
| Input | text, number, slider | native `input` | error, hint; slider has a number beside it |
| Select | single | native `select` | error |
| Switch | on, off | Radix Switch | label states what is on |
| Tabs | line | Radix Tabs | arrow keys |
| Dialog | confirm, information | Radix Dialog | focus trapped and returned; not used while the robot is running |
| Tooltip | text only | Radix Tooltip | hover and focus, dismiss with Esc, never essential |
| Navigation item | sidebar, drawer | router link | `aria-current="page"` |
| Status indicator | ok, busy, warning, error, off | custom | icon shape, word and colour |
| Metric | value, unit, label | custom | "not measured" instead of 0 |
| Progress | determinate, steps | native `progress` | initialisation steps |
| Data table | plain, comparison | native `table` | caption, header scopes, scrolls inside its own region |
| Chart container | bar, matrix | Recharts | title, summary sentence, "show table", "validation" tag |
| Camera panel | off, starting, live, paused, error | canvas | see below |
| Prediction readout | recognised, uncertain, none, no hand, invalid | custom | name, score against 0.80 mark, hand |
| Robot stage | see [robot](08-robot.md) | SVG | state in words under the robot |
| Command history | list | ordered list | newest first, 50 items |
| Empty state | | custom | what is missing and one action |
| Loading state | skeleton, steps | custom | after 300 ms; says what is loading |
| Error state | inline, panel | custom | what happened, what to do, retry |
| Notification | info, success, warning, error | live region | errors stay until dismissed |

## Emergency stop

A red filled button labelled "Stop robot" with a stop icon, in the header on every screen and in the bottom bar on phones. Never disabled, never in a menu, never covered. Keyboard: `Ctrl+.` (not a single-character shortcut). It stops the **virtual robot**; "Stop camera" is a separate control. When latched it becomes "Stopped. Release" beside the robot.

## Camera panel

| State | Shows |
|---|---|
| Off | camera-off icon, "Camera is off", Start button, privacy sentence |
| Starting | steps: model, secure sandbox, camera |
| Live | video, "Camera on" badge, hand count |
| Paused | last frame dimmed, "Paused. Camera still on" |
| Unavailable | reason, troubleshooting, retry |
| Stalled or disconnected | video replaced by message; no stale frame presented as live |

## Announcements

One polite live region and one assertive one, both visually hidden. Announce only changes: camera started or stopped, a **stable** gesture and its command, conflicts, connection lost or restored. Not frames, scores, FPS or "no hand" flicker. The same message is not repeated within 2 seconds. Stop and errors are assertive.
