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
| No repeat | the same gesture runs once until released (see [Repeating a command](#repeating-a-command)) |
| Release | no hand or `no_gesture` for at least 5 frames **and** 500 ms without a break |
| Cooldown | 1.2 s before the same command can run again |
| Two hands | the Stop gesture on either hand stops; two different commands do nothing |
| Idle | 5 s without a valid gesture (after any action ends) returns to idle |
| Movement | one step per command on a 5 × 5 area; at the edge, rotate first |
| Step time | 2.4 s, 1.6 s, 1.0 s at speed 1, 2, 3 |

Stop cannot be removed from the one-frame list: the config is rejected.

## Repeating a command

Every command runs once. There is no continuous action: holding `one` moves one step.

```mermaid
stateDiagram-v2
  [*] --> ready
  ready --> holding: command gesture
  holding --> ready: gesture lost or changed
  holding --> done: 3 frames, 350 ms, cooldown over (command runs)
  done --> ready: release
  done --> holding: a different command gesture
  ready --> waiting: Resume
  done --> waiting: Resume
  waiting --> ready: release
```

| What the camera sees after a command ran | Effect |
|---|---|
| The same gesture | nothing |
| Uncertain, detection failed, recognition error | nothing, however long; a release in progress starts again |
| No hand or `no_gesture`, shorter than a release | nothing |
| No hand or `no_gesture`, for a full release | the gesture can run again |
| A different command gesture, held long enough to run | it runs, and the earlier one can run again |

## Stop and Resume

- One accepted `stop` frame, on either hand, halts the robot at once, in every state.
- Only the **Resume** button releases a stop, however it was made. No gesture, uncertain frame, missing hand or timeout does. Resume goes to `idle`.
- After Resume, no command runs until a release has been seen, so a hand already in view cannot move the robot. The screen says "lower your hand first". This also applies after Resume from a lost browser connection, and starting a new camera session does not skip it.
- The `stop` gesture still works during that wait. Holding it through Resume stops the robot again.
- The Resume and Continue buttons are unrelated to the `ok` gesture, which only continues after a pause.

## Why this changed (2026-12-16)

| Problem | Root cause | Fix |
|---|---|---|
| A held gesture ran again (Mute toggled back, a second step) | the engine re-armed after any 5 frames without a command, including uncertain and failed ones: about 0.17 s at 30 FPS | only no hand or `no_gesture` counts, for a minimum time as well as a frame count |
| Another gesture released a stop | gesture release had been added on purpose to the robot's state machine and the simulator | removed; only Resume releases |
| A gesture held during Resume ran straight away | the engine did not know the robot had been stopped | it now waits for a release after Resume |

Configuration: `release_ms` (500) was added next to `release_frames` (5) in [`configs/gesture_commands.json`](../configs/gesture_commands.json). Both must be met. 500 ms is the value proposed in [testing_lab.md](testing_lab.md); a frame count alone depends on the frame rate. It is provisional until development trials with real hands.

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
| Offline simulation | `frontend/src/lib/mock/` (a copy of the robot's rules, without hold, cooldown or release: each simulated send is one deliberate gesture) |

## Safety change approved by the owner (2026-12-10)

Only the Stop gesture and the red button stop the robot. Palm (now: say hello) and Fist (now: pause) no longer do, after Fist latched six accidental stops in the first webcam trial. Only Resume releases a stop.

## Results (2026-12-10)

- Each of the 19 labels was driven with a real E8 result on validation-split landmarks through the command engine: every command ran as in the table; `no_gesture` did nothing. This checks the logic, not live accuracy.
- Screenshots of each behaviour: [screenshots/interaction](screenshots/interaction). They use the simulated controls.
- A camera-session reaction in the browser: `screenshots/integration/studio-gesture-reaction-1280.png` (synthetic hand, stand-in recognizer).

## Limitations

- Hold, release and cooldown times are untuned with real hands, and the 2026-12-16 changes are tested with scripted frames only.
- A wrong command held for 350 ms counts as a different gesture, so the original can then run again.
- After a command or Resume, scores that stay uncertain do not count as a release: the hand must leave the view, or show `no_gesture`.
- `two_up_inverted`, `peace_inverted`, `stop_inverted` and `three2` have no natural meaning; the Gesture Guide teaches them.
- The model confuses some pairs (`two_up`/`peace`, `three`/`four`, the inverted pair). All of these actions are harmless.
- No sound exists yet, so Mute only shows an indicator.
