# Information architecture

## Map

```mermaid
flowchart TD
  SHELL[App shell: navigation, system status, emergency stop] --> O[Overview /]
  SHELL --> S[Live Studio /studio]
  SHELL --> L[Testing Lab /lab]
  SHELL --> R[Robot Controls /robot]
  SHELL --> P[Model Performance /performance]
  SHELL --> G[Gesture Guide /guide]
  SHELL --> T[Settings /settings]
  G --> GD[Gesture detail /guide/:gesture]
  O --> S
  O --> G
  GD -->|Practise| S
  L -->|Open guide| GD
  S -->|Which gesture?| G
  P -->|Weak class| GD
```

Navigation order: Overview, **Live Studio** (visually emphasised), Testing Lab, Robot Controls, Model Performance, Gesture Guide, then Settings at the bottom.

## What each screen answers

| Screen | The user's question | Primary action |
|---|---|---|
| Overview | Is it ready, and what do I do first? | Open Live Studio |
| Live Studio | Does the robot react to my hand? | Start recognition |
| Testing Lab | How often is it right? | Start a test |
| Robot Controls | Can I drive the robot without gestures? | Press a command |
| Model Performance | How good is the model, and how do we know? | Read and compare |
| Gesture Guide | How do I make this gesture and what does it do? | Practise |
| Settings | How do I change camera, look and sound? | Save a preference |

## Journeys

1. **First visit:** Overview, check readiness, read three setup steps, open Gesture Guide, open Live Studio, Start, allow time for initialisation, make a gesture, see the robot act, Stop.
2. **Demonstration:** Live Studio, Start, perform gestures, trigger emergency stop, release it, Stop. No navigation needed.
3. **Testing:** Testing Lab, choose guided test, perform trials, confirm each, read the summary.
4. **No camera:** Testing Lab, Manual simulation or Development data; Robot Controls. Both are labelled as not live.
5. **Problem:** a status badge in the header opens Settings, Diagnostics.

Navigating away from Live Studio while recognising keeps the session running, with a persistent "Camera on" indicator and Stop in the header on every screen.

## Testing Lab modes

| Mode | Source | Label shown | Counts as live accuracy |
|---|---|---|---|
| Live test | camera | Live | only confirmed trials |
| Guided test | camera, predefined plan | Live, guided | only confirmed trials |
| Development data | training or validation landmarks, drawn as skeletons | Development data, not live | no |
| Manual simulation | user picks a gesture | Simulated | no |

Development data uses `splits.load_partition` only, with the sealed test blocked on the server. It shows no photographs and no participant or image identifiers.

## Gesture to action (revised by the owner, 2026-12-10)

The current table, rules and the changes from the first version are in [robot_interaction.md](../robot_interaction.md). The machine-readable mapping is `configs/gesture_commands.json`.
