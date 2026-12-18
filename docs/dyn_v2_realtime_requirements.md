# What must change to run dyn-v2 (144 features) in real time (nothing was changed)

Inspected: `realtime/sequence.py`, `realtime/router.py`, `realtime/dynamic_classifier.py`. The live application and these files are untouched.

## Current behaviour (dyn-v1 only)
* `SequenceBuffer` follows one hand and stores per-frame `Observation`s. `Sequence.arrays()` rebuilds the extractor's landmark layout (`timestamp_ms, present, handedness, landmarks, width, height ...`), so the live features equal the offline ones by construction.
* `Sequence.features()` calls `dynamic.features.segment_features` (hard-coded dyn-v1, 32 x 104).
* `Router._finish` calls `sequence.features(...)`, tags the input `"dyn-v1"` and builds a `DynamicInput`.
* `DynamicInput.validate` hard-codes shape `(32, len(dyn.NAMES))` and the schema string; it rejects anything else with `InvalidInput`.
* `ScoringClassifier` wraps any scorer with the shared acceptance rule.

## Required changes (by component)
1. **Feature builder selection.** `Sequence.features` needs a `builder` (dyn-v1 or dyn-v2), chosen by the loaded model's contract, not hard-coded. dyn-v2's `build_sequence(arrays, first, last)` takes the same `arrays`, so the buffer itself needs no new data: the arrays already hold timestamps, presence and landmarks. dyn-v2 also needs `hand_series`' choice of hand, which comes from `primary_hand` on the same arrays.
2. **Input contract.** `DynamicInput` must carry the contract (schema version, source hash, names hash, width, steps), and `validate` must compare against the loaded model's contract (`experiment.check_model_compatible`) instead of dyn-v1 constants. Without this, a 144-column sequence is rejected as `InvalidInput`.
3. **Router.** `Router._finish` passes `"dyn-v1"` literally; it must pass the builder's version. The extra scalars differ (dyn-v2 has more); the router only needs `detected_share` and `duration_s`, which both builders provide.
4. **Model artefact.** Must store the contract and the preprocessing (`RobustClipper` fit, scaler), and apply the same flattening and the condition's column selection (arms B, C, D select from the 144).
5. **Windowing.** Training windows are annotation spans; live windows come from the movement detector plus `preroll_ms`. dyn-v2 features depend on duration and boundaries, so boundary-robustness (`shift_boundaries`) must be evaluated before enabling, and the live window rules must be frozen with the model.
6. **Activity signals.** `ActivityTracker` is per frame and stateful: it must be fed every frame the buffer sees (the same frame loop as the movement detector) and reset with the buffer. It is advisory; `static_mask` stays off until thresholds are tuned. It must never be consulted for instant STOP (the router already checks STOP first).
7. **Cost.** Measured on this machine (synthetic 120-frame clip, one call): dyn-v1 about 12 ms, dyn-v2 about 25 ms per sequence, and about 3.7 ms per frame for the activity tracker (it recomputes the previous frame's geometry each time; caching it would roughly halve this). One dyn-v2 sequence per completed movement, so per-sequence cost is acceptable; the per-frame cost should be re-measured on the target camera loop with the tracker, detector and E8 together.
8. **Diagnostics.** The runtime diagnostics module should record the schema hash of the active dynamic model, so a mismatch is visible.
9. **Tests to add when integrating**: contract mismatch refused; a dyn-v2 model rejected by a v1 buffer and vice versa; sequence from `Sequence.arrays()` gives the same 144 columns as the offline builder on the same clip.

## Not changed / must stay true
STOP stays instant and first; E8 and the command engine are not modified; dyn-v1 continues to work unchanged; no dynamic classifier is connected until one exists and has passed the Task 06 gates.
