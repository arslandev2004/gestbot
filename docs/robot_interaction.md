# Virtual robot: gestures, commands and states (Week 2, Task 5)

The backend decides everything Joint does. The web app only draws the state it is sent.

## Gesture to command

Source of truth: [`configs/gesture_commands.json`](../configs/gesture_commands.json).

18 gestures, 18 different actions.

| Gesture | Action | Acts after |
|---|---|---|
| `stop` | Emergency stop | **one frame** |
| `one` | Go forward | a short hold |
| `peace_inverted` | Go backward | a short hold |
| `two_up` | Turn right | a short hold |
| `two_up_inverted` | Turn left | a short hold |
| `stop_inverted` | Return to the centre | a short hold |
| `fist` | Pause | a short hold |
| `ok` | Continue after a pause | a short hold |
| `four` | Speed up | a short hold |
| `three` | Slow down | a short hold |
| `call` | Pay attention | a short hold |
| `mute` | Mute or unmute | a short hold |
| `three2` | Nod yes | a short hold |
| `palm` | Say hello and wave | a short hold |
| `like` | Happy | a short hold |
| `dislike` | Sad | a short hold |
| `peace` | Celebrate | a short hold |
| `rock` | Dance | a short hold |
| `no_gesture` | nothing | never |

Start is a button only.

## Rules

| Rule | Value (configurable) |
|---|---|
| Threshold | 0.80, from the E8 settings; below it: "Uncertain" |
| Hold | at least 3 frames in a row **and** 350 ms |
| No repeat | the same gesture runs once; take the hand away or show something else (5 neutral frames) |
| Cooldown | 1.2 s before the same command can run again |
| Two hands | the Stop gesture on either hand stops; two different commands do nothing |
| Idle | 5 s without a valid gesture (after any action ends) returns to idle |
| Movement | one step per command on a 5 × 5 area; at the edge, rotate first |
| Step time | 2.4 s, 1.6 s, 1.0 s at speed 1, 2, 3 |

Stop cannot be removed from the one-frame list: the config is rejected.

## States

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> active: Start button
  idle --> acting: command
  active --> acting: command
  acting --> active: action ends
  active --> idle: no gesture for 5 s
  acting --> paused: fist, or Pause
  paused --> acting: OK, or Continue
  idle --> stopped: stop gesture or button
  active --> stopped
  acting --> stopped
  paused --> stopped
  stopped --> idle: Resume button only
  acting --> disconnected: browser lost
  disconnected --> idle: Resume button only
```

"acting" stands for moving, rotating, greeting, happy, disappointed, celebrating, dancing and attention. Nod yes uses `active` with the `confirm` animation.

## Where the code is

| Part | File |
|---|---|
| Mapping and timings | `configs/gesture_commands.json`, `backend/app/core/behaviour.py` |
| Hold, cooldown, release, conflicts | `backend/app/services/command_service.py` |
| State machine, position, speed, mute | `backend/app/services/robot_state_service.py` |
| Buttons | `POST /api/v1/robot/command`, `/stop`, `/resume` |
| Events | `robot.state` (full status), `recognition.prediction` (with `decision`) |
| Drawing and motion | `frontend/src/components/robot/`, `styles/globals.css` |
| Offline simulation | `frontend/src/lib/mock/` (a copy of the rules, without hold or cooldown) |

## Safety change approved by the owner (2026-12-10)

Only the Stop gesture and the red button stop the robot. Palm (now: say hello) and Fist (now: pause) no longer do, after Fist latched six accidental stops in the first webcam trial. A stop made by the Stop gesture is released by the next command gesture or by Resume; a stop made by the button only by Resume.

## Results (2026-12-10)

- Each of the 19 labels was driven with a real E8 result on validation-split landmarks through the command engine: every command ran as in the table; `no_gesture` did nothing. This checks the logic, not live accuracy.
- Screenshots of each behaviour: [screenshots/interaction](screenshots/interaction). They use the simulated controls.
- A camera-session reaction in the browser: `screenshots/integration/studio-gesture-reaction-1280.png` (synthetic hand, stand-in recognizer).

## Limitations

- Hold time and cooldown are untuned with real hands.
- `two_up_inverted`, `peace_inverted`, `stop_inverted` and `three2` have no natural meaning; the Gesture Guide teaches them.
- The model confuses some pairs (`two_up`/`peace`, `three`/`four`, the inverted pair). All of these actions are harmless.
- No sound exists yet, so Mute only shows an indicator.
