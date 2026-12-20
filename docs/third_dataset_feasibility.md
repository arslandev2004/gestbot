# Third dataset feasibility and gesture vocabulary (2026-12-19)

Investigation only. No model was trained, no frozen dataset or sealed-test data was touched, no dataset archive was downloaded and no login was attempted. Dataset facts come from the public pages and the HoMG paper; "not stated" means the page does not say.

## 1. Recommendation

1. **No third model is needed** for the requested actions. The existing static model, the landmark pointing rule and the dynamic SVM cover everything that can be mapped.
2. **If a third IEEE DataPort dataset is required,** use the [Static Hand Gesture ASL Dataset](https://ieee-dataport.org/open-access/static-hand-gesture-asl-dataset) (10.21227/gzpc-k936) for an **offline robustness evaluation**: how often do unfamiliar hand shapes trigger a robot command? It needs no training and no live change.
3. **HoMG is not suitable.** The synthetic Digits and ASL set is not practical.

## 2. Feasibility

| | HoMG | Synthetic Digits and ASL | 3-D Synthetic ASL Digits | Static Hand Gesture ASL |
|---|---|---|---|---|
| DOI | 10.21227/5byd-gx52 | 10.21227/fje6-1t56 | 10.21227/wcb2-5z38 | 10.21227/gzpc-k936 |
| Access | Listed as Open Access: free login. The page also shows a "requires subscription" notice | Subscription | Subscription | Listed as Open Access: free login (same notice) |
| Licence shown | CC BY | CC BY | CC BY | CC BY |
| Size | 6 files, about 34.9 GB | one zip, 120.14 GB | one zip, 12.38 GB | one zip, 88.58 MB |
| Content | 960 videos, 30,635 images | JPEG; counts and classes not stated | MP4, digits 0-9; counts not stated | PNG 400x400 hand crops; count not stated |
| Participants | 40 | not stated (synthetic) | "three distinct subjects" (synthetic) | 8 |
| Camera | holoscopic 3D camera (Canon 5D with microlens array) | rendered | rendered (Unity) | Logitech Brio webcam |
| Classes | Button, Dial, Slider | folders per class | 0-9 | ASL letters without J and Z |
| Small sample offered | no | no | no | no, but the whole set is small |

Free space on this computer: 32 GB. HoMG (34.9 GB) and the 120 GB set do not fit.

A second HoMG record (10.21227/cjy1-6437) exists and requires a subscription.

### Why HoMG is unsuitable

* Its three classes are thumb-and-finger **micro-gestures** modelled on radar-sensing controls. None corresponds to driving, choosing, picking up or delivering.
* It was recorded with a holoscopic camera through a microlens array, at 45 cm and 95 cm, not with an ordinary webcam. A model trained on those images would not transfer to our input.
* **MediaPipe compatibility is untested.** It was not possible to obtain an image without logging in, and the paper has no usable raw frame.
* The smallest file is 1.39 GB, so there is no small trial download.

## 3. Sample extraction

**Not run for any candidate.** Every file needs an IEEE login.

To run the compatibility check on the ASL set: sign in to IEEE DataPort, download `Dataset ASL Hand Gestures.zip` and put it in `data/raw/asl/` (ignored by Git). The check would report hand detection rate, time per image, and what the static model and pointing rule say for each letter. Tight 400x400 crops may lower MediaPipe's detection rate; that is the first thing to measure.

## 4. Gesture to action mapping

Static figures are F1 on HaGRID validation images (baseline_v1 report; the live model E8 is not worse overall). Dynamic figures are cross-validation on training participants. **None is a webcam measurement of this application.**

| Action | Recommended gesture | Method | Evidence | State now |
|---|---|---|---|---|
| Turn or point left | Index finger pointing to your left | Landmark rule | none on real data | built |
| Turn or point right | Index finger pointing to your right | Landmark rule | none on real data | built |
| Move forward | Thumbs up (hold) | Static `like` | F1 0.97 | built |
| Move backward | Thumbs down (hold) | Static `dislike` | F1 0.98 | built |
| Stop | Open hand | Static `stop`, `palm`; one frame | F1 0.95, 0.96 | built |
| Select destination 1-4 | Show 1 to 4 fingers | Static `one`; `peace`/`two_up`; `three`/`three2`; `four` | F1 0.91-0.97 | not built; there are no destinations yet |
| Start / confirm a choice | OK sign | Static `ok` | F1 0.98 | not built (start is a button) |
| Pick up | Closed fist | Static `fist` | F1 0.98 | built, delivery mission mode |
| Confirm delivery | OK sign | Static `ok` | F1 0.98 | built, delivery mission mode |
| Return to start | "Call me" hand | Static `call` | F1 0.96 | not built; the `home` action exists |

Swipes (dynamic classes 01 and 02) are a possible alternative for turning, but are not recommended: at the threshold only 49% and 56% were accepted, and class 02 had 3 wrong acceptances. Note that class 01 moves to image-right, which is the user's **left**.

Not mapped on purpose: the dynamic set has no verified class names, and classes for raising arms, beckoning or next/previous have no matching robot action.

### Counting and pointing

* **Orientation:** a finger held upright is a number; a finger held sideways is a direction.
* **Context:** numbers act only while the robot is asking for a destination. While driving they do nothing.
* **Five is not available:** an open hand is Stop, in every context.

## 5. Recognition architecture

One webcam, no model selector:

1. MediaPipe landmarks on every frame.
2. Static model on every frame. An open hand stops at once, before anything else.
3. Landmark rule for sideways pointing; it never overrides Stop.
4. Mission context picks which gestures act: driving, choosing a destination, at pickup, at delivery.
5. The dynamic SVM runs only on a detected movement, and only for explicitly enabled commands.
6. One command engine: hold to confirm, release before repeating a one-off action, hold to keep moving, STOP latch released only by Resume, static/dynamic arbitration.

Steps 1-3, 5 and 6 exist. Step 4 exists for pick up and deliver; destination selection is new work.

## 6. ASL evaluation design (if approved)

* Run the unchanged pipeline over the images. No training, no tuning.
* Report **expected matches** separately: letters that look like our commands (for example A or S and `fist`, B and `stop`, V and `peace`, Y and `call`, G and sideways pointing).
* For all other letters, any command is a false activation. Report the rate per letter and per person.
* Limit to state: single still images, so it does not measure the hold and release protection.

## 7. Access and approvals needed

| Who | What |
|---|---|
| You | Free IEEE DataPort login and the 88.6 MB download |
| Supervisor | Whether a dataset used only for evaluation counts as the third dataset |
| Supervisor | Replacing the earlier "Virtual Reality" dataset (on hold, see `vr_dataset_investigation.md`) with it |
| Supervisor | Only if a synthetic set is preferred: acceptance of synthetic data, plus an IEEE subscription |

## 8. Remaining time

Times are estimates for the work done by the coding assistant and exclude downloads and approvals.

| Step | Estimate |
|---|---|
| ASL compatibility check and evaluation, once the zip is in place | about 10-15 minutes, extraction included (assumes a few thousand images at the 30-110 ms per frame measured earlier) |
| Destination selection by finger count (needs destinations in the robot world) | about 15-20 minutes |
| Start and return gestures | about 5 minutes |
