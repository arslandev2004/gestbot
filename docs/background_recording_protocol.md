# Consent-based recording protocol for everyday hand activity (DRAFT, nothing recorded)

Companion to `docs/background_consent_template.md` (form) and `docs/dynamic_background_data.md` (provenance rules). **Not approved; no recording tool exists.** The protocol is carried out only after the supervisor's review, your decisions on the open items, and (if the university requires it) ethics approval.

## 1. Goal and limits
Everyday hand activity that is *not* a control gesture, so the classifier and the activity signals can be tested for false activation on people who were not in DHG. The recordings are negatives for training and evaluation only if reviewed; they do not replace review of the 544 DHG candidates.

## 2. Participants
Adult volunteers, not pressured, none from the DHG study assumed; each is assigned **whole** to train or validation before recording (never to the sealed test), recorded in the consent log. Number of volunteers: **[to decide; suggestion 10 to 12 so participant-level statistics are possible]**.

## 3. Setting and capture
Same camera class as the application, desk setup like the intended use, normal light, 30 fps. Capture by the existing sandboxed landmark pipeline once no extraction runs; camera frames are processed in memory and **never saved**; stored: 21 landmarks, handedness, timestamps, pseudonym `bg_pXX`. A capture tool must be written and tested before use (not part of this task).

## 4. Categories (each volunteer, order randomised; minutes to decide, suggestion about 2 each)
1 hand resting in view; 2 reaching, picking up and putting down objects; 3 typing and mouse use; 4 scratching, rubbing, adjusting glasses or hair; 5 talking with natural hand movement; 6 hand entering and leaving the frame; 7 repositioning the hand; 8 static poses that resemble gestures but are not commands (held fist, open palm, pointing at something). Participants are told which gestures the system uses only after the recording, so the activity is natural.

## 5. Provenance and review
Each segment is a `NegativeExample` (`source consented_recording`, category as subtype, `consent_ref`, pseudonym, rule and times, limitations). Segments start as `rule_only`; a named reviewer inspects a rendered skeleton (no video exists) and records `reviewed` or `rejected` through `apply_review`. At least a sample of every category is reviewed (sample size to decide), and rejections stay in the manifest.

## 6. Data handling and withdrawal
Local project drive only, encrypted if possible, never in Git or any online service; the name-to-pseudonym key is stored separately and deleted at the retention date; a participant can withdraw at any time, their segments are deleted and excluded from later training (choice (a) or (b) in the consent template).

## 7. Open decisions
Number of volunteers; minutes per category; reviewers; withdrawal option; retention date; encryption; ethics approval; compensation; who writes and tests the capture tool.
