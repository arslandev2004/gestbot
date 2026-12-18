# Background / no-gesture class: provenance rules and consent-based recording protocol (design only)

**Status.** Rules and validation code only (`src/gesturecontrol/dynamic_v2/background.py`, tests in `tests/test_dynamic_v2_background.py`). **No recording tool was written or run, no participant was recorded, and no negative example has been accepted.** Decision approved: genuine negatives from appropriately identified non-gesture observations, plus consent-based recordings where necessary.

## 1. Rule: time outside an annotation is not background by default

In DHG the span outside the annotated gesture can contain the start or end of the movement, the hand being raised or lowered, or a pause. It is therefore **never** assumed stationary or background. A DHG window becomes a *candidate* only if it satisfies the rule below, and it stays `rule_only` until a person has reviewed it.

`select_dhg_candidates`: outside the annotation by at least 300 ms; 300 to 4000 ms long; hand detected in at least 80% of frames; at most 4 per video; **test participants are refused**. A window within 500 ms beyond the margin is labelled `pre_gesture_transition` / `post_gesture_transition`. A farther window is labelled `low_activity_candidate` only if per-frame wrist speed is supplied and its median is below the video's median. **Nothing is labelled "stationary".**

## 2. Provenance record (one row per example)

`example_id, source, participant (number or pseudonym), subset, subtype, start_ms, end_ms, video_key, how_identified (rule id and parameters), evidence (measured values), confirmation, limitations, consent_ref`. `validate_manifest` rejects: unknown source/subtype/confirmation, test subset, bad windows, missing `how_identified`, `limitations`, `video_key` (DHG) or `consent_ref` (recordings), a name or e-mail in `participant`, and duplicate ids. Manifests are written once and never overwritten.

Subtypes: pre/post gesture transition, low activity candidate, everyday movement, idle hand, entering, leaving, static pose held, repositioning.

## 3. Documented limitations (carried in every record and in the report)

* DHG candidates come from gesture sessions: the person was expecting to perform a gesture, so they may not behave as in daily use. Not guaranteed true negatives.
* A rule can pass a window that contains a slow gesture phase; review samples (50 per subtype, in `configs/dynamic_v2.json`) estimate how often.
* Recordings come from few volunteers, one setting, one camera: behaviour may not generalise.
* Negatives drawn from the same participants as gestures must stay in that participant's split; a model that learns "this participant's idle posture" is checked only by participant-separated folds.

## 4. Consent-based recording protocol (to be approved before any recording)

1. **Consent** in writing before recording: purpose (graduation project, hand-gesture recognition), what is stored (hand-landmark coordinates only, no video or image, no face), storage on the project machine only, no upload to any service or repository, and the right to withdraw at any time with deletion of their data. The consent reference goes into `consent_ref`; the signed forms are kept outside the repository.
2. **Pseudonyms** (`bg_p01`...) in all files; the key linking names to pseudonyms is kept separately and never committed.
3. **Whole-participant split assignment**: each volunteer goes entirely to train or validation (never to the sealed test, which belongs to the DHG test participants); fixed before recording.
4. **Categories** to cover, each with a minimum number of minutes set before recording: hand at rest in view, everyday movement (reaching, scratching, typing, holding objects), entering and leaving the frame, repositioning, static poses that resemble gestures (a held fist, an open palm) but are not commands. Quotas per category and per volunteer are decided with the supervisor.
5. **Capture** with the existing sandboxed landmark pipeline only when the DHG extraction has finished; no capture tool is built now.
6. **Review**: a person checks a sample of every category; rejected windows are marked `rejected` and kept in the manifest.

## 5. False-activation analysis (planned)

On background windows from participants held out in each fold: window-level false activation rate of the activity signals and later of the dynamic classifier (at the chosen threshold and over a sweep), per subtype and per participant, activations per minute, participant-cluster bootstrap intervals (`dynamic_v2/evaluation.py`). No numeric acceptance target is set before the results are seen.
