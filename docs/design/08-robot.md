# Virtual robot

## Character

Working name **Joint**: a small desk robot built from the same shapes as the logo. Original artwork in inline SVG, so no licence question.

| Part | Design | Proportion (of height) |
|---|---|---|
| Head | wide rounded square with a dark visor | 45% |
| Antenna | one bone and an amber joint node | included above head |
| Eyes | two light shapes on the visor; they carry the expression | |
| Body | tapered trunk with a joint node on the chest as status light | 35% |
| Arms | two segments with round joints | |
| Base | rounded track with two wheels | 20% |

One face, one body and one colour set on every screen; small sizes drop the arm joints.

## States

| State | Eyes | Body | Words under the robot |
|---|---|---|---|
| Idle | open, slow blink | slight bob | Idle |
| Forward | look ahead | wheels turn, robot travels | Moving forward |
| Rotate | look to side | turns | Turning left or right |
| Paused | half closed | still | Paused |
| Stopped | flat lines | still, red status node with square | Stopped |
| Happy | arches | small hop | Happy |
| Disappointed | tilted down | head lowers | Disappointed |
| Celebrate | stars | arms up | Celebrating |
| Dance | arches | side to side | Dancing |
| Attention | wide | antenna raised | Attention |
| Confirm | one blink | nod | Confirmed |
| Speed change | unchanged | gauge of 1 to 3 | Speed 2 of 3 |
| Muted | small, with crossed speaker | still antenna | Muted |

## Animation system

- A state machine on the server decides the state; the SVG gets a `data-state` attribute and CSS does the rest.
- Only `transform` and `opacity` animate.
- Priority: stop, then pause, then movement, then emotion. Stop interrupts anything at once with no easing.
- Emotions last about 2 seconds and return to the previous state. No queue: a new command replaces the current one.
- Nothing flashes more than three times a second.
- Animation pauses when the tab is hidden.

## Reduced motion

With the system or app setting on: no bob, travel or dance. Each state is a still pose with its own eyes and arm position, plus the words. Movement shows an arrow beside the robot.
