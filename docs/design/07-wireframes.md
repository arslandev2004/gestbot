# Wireframes

Layout sketches. Values shown are placeholders.

## Live Studio, desktop

```
+--------+------------------------------------------------------------------+
| (G)    | Live Studio        [Ready] [Camera off]   [theme] [STOP ROBOT]   |
|        +--------------------------------+---------------------------------+
| Overvw | CAMERA                  (4:3)  | ROBOT STAGE                     |
|>Studio |                                |                                 |
| Lab    |     skeleton over video        |           [ robot ]             |
| Robot  |                                |                                 |
| Perf.  | [Start] [Pause] [Stop camera]  | State: Idle    Speed: 2 of 3    |
| Guide  +--------------------------------+---------------------------------+
|        | GESTURE          MODEL SCORE            HAND    COMMAND          |
|        | peace            0.93 [=====|=>]  .80   Right   Celebrate        |
|        +--------------------------------+---------------------------------+
|        | Recent commands                | Performance                     |
| Settgs | 12:01:08 Celebrate  peace      | FPS --   latency -- ms          |
+--------+--------------------------------+---------------------------------+
```

## Live Studio, phone

```
[menu] Live Studio        [status]
[        camera 4:3             ]
 peace   0.93   Right  -> Celebrate
[   robot, compact              ]
 > Recent commands
---------------------------------
[ Start camera ]   [ STOP ROBOT ]
```

## Live Studio states

| State | Camera panel | Robot | Readout and notice |
|---|---|---|---|
| Camera inactive | off, Start | idle, dim | "Press Start to begin" |
| Camera starting | steps | idle | "Starting camera" |
| Camera unavailable | error, retry | idle | reason and help |
| Model loading | steps | idle | "Loading model" |
| Backend disconnected | message | stopped | banner, reconnecting |
| No hand | live | idle | "No hand detected" |
| One hand | live, skeleton | by command | name, score, hand |
| Two hands | live, two skeletons | by command | two readout rows |
| Recognised | live | unchanged until stable | name and score |
| Uncertain | live | no action | "Uncertain" with best guess and 0.80 mark |
| Stable | live | starts action | check mark, "Held" |
| Conflicting commands | live | no action | "Two hands disagree. Show one command." |
| Executing | live | animating | command name |
| Paused (recognition) | dimmed frame | paused | "Paused" |
| Robot stopped | live | stopped, latched | "Release" button |
| Connection interrupted | message | stopped | "Connection lost" |
| Recovering | steps | stopped until released | "Reconnecting" then "Reconnected" |

After any interruption the robot stays stopped until the user releases it, and the camera is not restarted without a click.

## Overview

```
 Gestro: control a virtual robot with your hand            [Open Live Studio]
 System readiness            Model
  - Model file     --         Random Forest, 100 trees, 96 features
  - Sandbox        --         19 classes, threshold 0.80
  - Camera         --         Validation accuracy 97.47% (not live)
 Getting started: 1 Learn gestures   2 Start camera   3 Hold a gesture
```

## Testing Lab

```
 Testing Lab   [Live | Guided | Development data | Manual]
 +----------------------+  Expected:  fist      [reference]
 | source panel         |  Predicted: fist 0.91
 +----------------------+  Result:    Correct    Robot: Pause (verified)
 Session: correct 0  incorrect 0  rejected 0  missed 0     trial-level
 Trials table: # | expected | predicted | result | action
```

## Robot Controls

```
 Robot Controls                                   [STOP ROBOT]
 +-------------+  Movement   [Forward] [Turn left] [Turn right] [Pause] [Resume]
 | robot stage |  Emotion    [Happy] [Disappointed] [Celebrate] [Dance]
 +-------------+  Functional [Attention] [Confirm] [Mute]   Speed [- 2 +]
 Source: Manual override (gestures ignored while on)  [switch]
 History: time | command | source (manual or gesture) | resulting state
```

## Model Performance

```
 Model Performance            Source: validation set, 4,937 hands. Not live.
 Comparison        accuracy   macro F1
  Random Forest E8  97.47%     97.25%
  RF baseline       96.15%     95.87%
  SVM               not trained yet
  KNN               not trained yet
 [Per class] [Confusion matrix] [Dataset] [Detection] [Latency and resources]
 chart + "show as table"
```

Final test-set figures appear only after that one-time evaluation has been run.

## Gesture Guide

```
 Gesture Guide   [search]  [All | Movement | Emotion | Function]
 [drawing] call      Attention mode     [drawing] dislike   Disappointed
 [drawing] fist      Pause              [drawing] four      Turn left
 Detail: large drawing, how to hold it, which side faces the camera,
         common confusions, robot action, [Practise]
```

Drawings should be original illustrations. The skeletons made from training data are derived from HaGRID and stay private until the licence question is answered.

## Settings

```
 Settings
  Camera         device [select]  backend [select]  mirror [switch]
  Recognition    show skeleton [switch]  stability time [slider]  threshold 0.80 (fixed)
  Appearance     theme [System | Light | Dark]
  Accessibility  reduced motion [switch]  announcements [switch]
  Sound          command sounds [switch, off]  volume
  Privacy        what stays local, what is not saved
  Diagnostics    model checksum, sandbox network test, FPS, versions
```
