# Why live recognition differs from offline: measured diagnosis

Method: `scripts/diagnose_live_gap.py` (training participants only; sealed test never opened; nothing trained; no threshold changed).
Each variant changes ONE thing a live camera changes on stored landmarks of 108 training clips (4 per class) and classifies with the frozen
dyn-v1 SVM (threshold 0.6477). The model was fitted on these clips, so only the DROP from baseline is meaningful. Raw output: `live_gap_diagnosis.json`.

| What changed | accepted and correct |
|---|---|
| nothing (exact annotated segment, 30 fps) | 100% |
| 15 fps / 10 fps / 7.5 fps | 96% / 90% / 83% |
| irregular ~15 fps | 89% |
| window starts 300 ms late / ends 300 ms early | 46% / 55% |
| window starts 300 ms early / ends 300 ms late | 43% / 64% |
| window 1.3x too long | 65% |
| image mirrored (x flipped, handedness swapped) | 0% |

Live listener replayed on the same stored landmarks (the application's own window search and 2-in-a-row rule):
right 81% / wrong 3% / nothing 17% at 30 fps; 78% / 4% / 19% at 15 fps; 69% / 6% / 26% at 10 fps.
A finer window search (7 lengths, 100 ms stride, 81 clips) raised "right" from 89% to 94% but "wrong" from 2.5% to 6.2%: a trade-off, not applied.

## Root cause analysis (ranked by measured effect)
1. **Segmentation** (largest, proven): the model was trained on exactly annotated segments. A 300 ms boundary error costs 35 to 57 points; the live
   search misses about 17% of gestures even with perfect 30 fps data. A person's own timing and start/stop make this worse.
2. **Processing frame rate** (moderate, proven): 30 -> 15 fps costs ~4 points, -> 7.5 fps ~17 points offline, and ~12 more points through the listener at 10 fps.
   Live measured 11 to 19 fps without a browser contention problem.
3. **Mirroring/orientation** (catastrophic if present, not proven): detection runs on the unmirrored frame (only the preview is flipped), the same convention as
   the training videos, so it should not occur. It cannot be proven without live data: the diagnostic page now shows handedness and wrist direction.
4. **Model generalisation to a webcam and new people**: NOT measurable offline (the SVM was fitted on these clips). Needs live captures.
5. **Confidence rejection**: working as designed; it turns uncertain results into silence. Thresholds were not changed.
6. **Static/dynamic routing**: open-palm movements are also read as "palm"/"stop" by the Random Forest; the imitation page ignores palm during a movement and the delivery robot is not driven in imitation mode.

## Recommendation
No retraining or new dataset is justified yet: the measured losses come from segmentation, frame rate and unmeasured live conditions, not from model
capacity. First collect consented, controlled captures with the Model test (Lab, Model test, Dynamic SVM) and read the diagnosis panel. Retraining or an
added dataset becomes justified only if controlled recordings at 15+ fps with the hand fully visible are still rejected or misclassified for several people.
Such results must not be reused as independent accuracy once used for tuning.
