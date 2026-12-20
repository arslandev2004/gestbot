# Model provenance and verification

| Item | Value |
|---|---|
| Model | `sign/kaggle-asl-signs-1st-place` on Hugging Face, commit `d831c2f58cefbc5110dfbb91cc8e6eb516b4ccfc` |
| Source of the weights | 1st place, Kaggle "Google - Isolated Sign Language Recognition" (hoyso48) |
| Original code | github.com/hoyso48/Google---Isolated-Sign-Language-Recognition-1st-place-solution (MIT, copy of the notebook in `reference/`) |
| License | MIT (Hugging Face model card and GitHub LICENSE) |
| Files | `model/model.tflite` 11,242,036 bytes, SHA-256 `f55a2bb1ebe6d1e912a98e31c6ef3f995c9ae261f408fe115f2008099d3f0bb7` (equals Hugging Face's recorded LFS hash); `model/sign_to_prediction_index_map.json` 3,352 bytes, SHA-256 `1fe747c2f44c68dbb396947e35193c96d363f3dede0be8defa5e08546400bf5d` |
| Training data | Kaggle ASL Signs competition data (PopSign project, Deaf Professional Arts Network and Georgia Tech). **Not an IEEE dataset.** |
| Vocabulary | 250 isolated signs (indices 0 to 249) |
| Runtime | `ai-edge-litert` (Google's TensorFlow Lite runtime) on Python 3.11, Windows, CPU/XNNPACK; no select-TF ops needed |
| Signature | `serving_default`: input `inputs` float32 `[-1, 543, 3]` (any number of frames); output `outputs` float32 `[250]` (logits; softmax applied by the test app) |
| Input contract | per frame 543 MediaPipe Holistic landmarks in the order face 0-467, left hand 468-488, pose 489-521, right hand 522-542; x, y normalised to the image, z depth; missing parts NaN; frames with none of the used landmarks (lips, eyes, nose, both hands) dropped first, as in the original training code; normalisation and resampling happen inside the model |
| Candidate words | hello, bye, thankyou, please, yes, no, wait, go, water, food, happy, sad, sleep, open, close: **all 15 are in the vocabulary** |
| Not verified | sign recognition accuracy on a webcam; whether Holistic x is expected mirrored or not (use `--mirror` to test); Kaggle videos were phone selfie recordings, a laptop webcam differs |
