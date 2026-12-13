/* Facts recorded in docs/model.md and configs/live_recognition.json. These are
   documented values, not live measurements. */
export const MODEL = {
  name: "random_forest_exp_e8", version: "v1", algorithm: "Random Forest",
  trees: 100, inputFeatures: 96, classCount: 19, validationHands: 4937,
} as const;

export const COMPARISON = [
  { model: "Random Forest E8 (selected)", accuracy: "97.47%", f1: "97.25%" },
  { model: "Random Forest baseline", accuracy: "96.15%", f1: "95.87%" },
  { model: "SVM", accuracy: null, f1: null },
  { model: "KNN", accuracy: null, f1: null },
] as const;

/* configs/webcam.json */
export const CAMERA_CONFIG = {
  device: "Camera 0", resolution: "640 × 480", requestedFps: 30, backend: "msmf", mirrored: "Yes",
} as const;
