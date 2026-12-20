# Gestro dynamic gesture specification sheet

Generated from `configs/dynamic_gesture_catalogue.json`. Every name is a **project-defined, provisional** name that says what the hand does (or what the robot does); the DHG dataset publishes class numbers only. Descriptions come from training recordings and are not yet human-verified. Directions follow the camera image (left/right still to be verified against the clips).

## Navigation

| Class | Gestro name | How to perform it | Robot meaning / command | Status | Recognition (cross-validation) |
|---|---|---|---|---|---|
| 01 | **Turn Right (swipe)** (Open-Palm Swipe (image right)) | Hand raised, fingers spread, palm facing the camera. Sweep or tilt the whole hand toward the right side of the image in about 0.7 s, then pause. | Move right (candidate). | No robot command enabled | low; 49% accepted, 0 wrongly accepted |
| 02 | **Turn Left (swipe)** (Open-Palm Swipe (image left)) | Hand raised, fingers spread, palm facing the camera. Sweep or tilt the whole hand toward the left side of the image in about 0.6 s, then pause. | Move left (candidate). | No robot command enabled | low; 56% accepted, 3 wrongly accepted |

## Robot movement

| Class | Gestro name | How to perform it | Robot meaning / command | Status | Recognition (cross-validation) |
|---|---|---|---|---|---|
| 03 | **Raise Arms (palm lift)** (Palm Lift) | Open palm facing the camera at chest height. Lift the open hand upward in about 0.9 s. | Move up (candidate). | No robot command enabled | moderate; 72% accepted, 0 wrongly accepted |
| 10 | **Come Closer (beckon)** (Palm Beckon) | Open palm facing up, roughly horizontal. Swing the hand upward then curl the fingers, about 1.3 s. | Call / attract attention (candidate). | No robot command enabled | moderate; 64% accepted, 0 wrongly accepted |
| 16 | **Lift Palm Up** (Palm-Up Rise) | Palm up, held out in front. Raise and tilt the hand upward in about 0.9 s. | Move up (candidate). | No robot command enabled | good; 87% accepted, 0 wrongly accepted |
| 17 | **Lower Arms (palm lower)** (Palm Lower) | Raised open hand. Lower the hand until it is flat, palm down, in about 1 s. | Move down (candidate). | No robot command enabled | moderate; 92% accepted, 2 wrongly accepted |

## Social interaction

| Class | Gestro name | How to perform it | Robot meaning / command | Status | Recognition (cross-validation) |
|---|---|---|---|---|---|
| 09 | **Confirm (tap)** (Index Tap) | Index finger raised, other fingers curled. Bend the index finger down and back up once in about 0.9 s. | Select / confirm (candidate). (command: confirm) | Proposed (not enabled) | moderate; 62% accepted, 0 wrongly accepted |
| 12 | **Greet (wave)** (Hand Wave) | Open hand raised, palm toward the camera. Rock the hand left and right at the wrist several times, about 3 s. | Greet (proposed). (command: greet) | Proposed (not enabled) | good; 82% accepted, 0 wrongly accepted |
| 23 | **Celebrate (pulse)** (Open-Close Pulse) | Open hand, fingers spread. Close and open the hand about two times in about 1.1 s. | Celebrate (proposed). (command: celebrate) | Proposed (not enabled) | moderate; 64% accepted, 1 wrongly accepted |

## Experimental

| Class | Gestro name | How to perform it | Robot meaning / command | Status | Recognition (cross-validation) |
|---|---|---|---|---|---|
| 04 | **Fold Palm Down** (Palm Fold Down) | Upright open palm. Pivot the hand at the wrist until the palm faces down while moving down, about 0.8 s. | Distinctive movement (no action proposed). | No robot command enabled | experimental; 77% accepted, 0 wrongly accepted |
| 05 | **Point Right (two fingers)** (Two-Finger Point Right) | Index and middle fingers together, upright; other fingers curled. Rotate the two fingers from vertical to horizontal, pointing toward the right of the image, in about 0.7 s. | Rotation right (candidate). | No robot command enabled | experimental; 72% accepted, 0 wrongly accepted |
| 06 | **Point Left (two fingers)** (Two-Finger Point Left) | Fingers curled or pinched, then index and middle together. End with the two fingers pointing toward the left of the image, in about 0.6 s. | Rotation left (candidate). | No robot command enabled | experimental; 74% accepted, 0 wrongly accepted |
| 07 | **Show Two Fingers** (Fist to Two Fingers) | Closed fist. Raise index and middle fingers together in about 0.5 s. | None yet. | No robot command enabled | low; 49% accepted, 0 wrongly accepted |
| 08 | **Hide Two Fingers** (Two Fingers to Fist) | Index and middle fingers raised. Curl the fingers back toward a fist in about 0.5 s. | None yet. | No robot command enabled | low; 44% accepted, 0 wrongly accepted |
| 11 | **Spread Fingers** (Fist Opens Wide) | Closed fist. Open all fingers wide, palm to the camera, in about 0.5 s. | None yet. | No robot command enabled | experimental; 69% accepted, 0 wrongly accepted |
| 13 | **Hold Index Up** (Index Up Hold) | Fist or relaxed hand. Raise the index finger and keep it still for about 3 s. | None: overlaps the static 'one' gesture. | No robot command enabled | experimental; 67% accepted, 0 wrongly accepted |
| 14 | **Hold V-Sign** (V-Sign Hold) | Relaxed hand. Make a V and keep it still for about 3 s. | None: overlaps the static 'peace' gesture. | No robot command enabled | low; 46% accepted, 0 wrongly accepted |
| 15 | **Hold Three Fingers** (Three-Finger Hold) | Relaxed hand. Raise index, middle and ring fingers and hold about 3 s. | None: overlaps a static three-finger gesture. | No robot command enabled | experimental; 59% accepted, 0 wrongly accepted |
| 18 | **Push Palm Forward** (Palm Push) | Open palm (some people start from a fist). Push the open hand toward the camera in about 1.1 s. | None yet. | No robot command enabled | experimental; 74% accepted, 0 wrongly accepted |
| 19 | **Flip Palm Upright** (Palm Flip Upright) | Low hand, palm up. Rotate the hand to upright while lifting it, about 0.7 s. | Distinctive movement (no action proposed). | No robot command enabled | experimental; 74% accepted, 1 wrongly accepted |
| 20 | **Shake Two Fingers (A)** (Two-Finger Oscillation A) | Index and middle together. Move the two fingers back and forth for about 3 s. | None yet. | No robot command enabled | experimental; 72% accepted, 0 wrongly accepted |
| 21 | **Shake Two Fingers (B)** (Two-Finger Oscillation B) | Index and middle together. Move the two fingers back and forth for about 3 s. | None yet. | No robot command enabled | experimental; 82% accepted, 1 wrongly accepted |
| 22 | **Fold Fingers Forward** (Two-Finger Fold) | Two raised fingers (a fist for some people). Fold the fingers forward toward the camera in about 0.9 s. | None yet. | No robot command enabled | experimental; 56% accepted, 0 wrongly accepted |
| 24 | **Hold Thumbs-Up** (Thumbs-Up Hold) | Fist. Raise the thumb and hold about 3 s. | None: overlaps the static 'like' gesture. | No robot command enabled | experimental; 72% accepted, 0 wrongly accepted |
| 25 | **Hold OK Sign** (OK-Sign Hold) | Relaxed hand. Form the ring and hold about 3 s. | None: overlaps the static 'ok' gesture. | No robot command enabled | experimental; 74% accepted, 0 wrongly accepted |
| 26 | **Next (thumb swipe right)** (Thumb-Out Swipe (image right)) | Open hand closing to a fist. Close the fist, thumb out, and move it toward the right of the image, about 1.1 s. | Move right (candidate). | No robot command enabled | experimental; 62% accepted, 0 wrongly accepted |
| 27 | **Previous (thumb swipe left)** (Thumb-Out Swipe (image left)) | Open hand closing to a fist. Close the fist, thumb out, and move it toward the left of the image, about 1.1 s. | Move left (candidate). | No robot command enabled | low; 44% accepted, 0 wrongly accepted |

## How to explain it

- Class numbers come from the dataset and never change; names are ours.
- A name either states the robot's response (e.g. *Greet (wave)*) or plainly states the hand action (e.g. *Hold OK Sign*).
- Only a few gestures have a robot meaning because the robot has no arms and cannot slide sideways; the others stay experimental and are used to test the model.
