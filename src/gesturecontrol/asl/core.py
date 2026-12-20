"""Layout and frame filter of the pretrained model (copied from the original solution, see
experiments/asl_pretrained/PROVENANCE.md). Pure numpy: usable inside the sandbox and in tests.

Input rows per frame: 0..467 face, 468..488 left hand, 489..521 pose, 522..542 right hand; missing parts are NaN.
"""

from __future__ import annotations

import numpy as np

ROWS = 543
LIP = [0, 61, 185, 40, 39, 37, 267, 269, 270, 409, 291, 146, 91, 181, 84, 17, 314, 405, 321, 375, 78, 191, 80, 81, 82,
       13, 312, 311, 310, 415, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]
NOSE = [1, 2, 98, 327]
REYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 246, 161, 160, 159, 158, 157, 173]
LEYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 466, 388, 387, 386, 385, 384, 398]
LHAND = list(range(468, 489))
RHAND = list(range(522, 543))
USED = LIP + LHAND + RHAND + NOSE + REYE + LEYE
MIN_USABLE = 3


def hands_visible(frame: np.ndarray) -> int:
    """How many of the two hands Holistic found in this frame."""
    return int(not np.isnan(frame[LHAND[0]]).any()) + int(not np.isnan(frame[RHAND[0]]).any())


def usable(frames: list[np.ndarray]) -> np.ndarray | None:
    """Drop frames where every landmark the model uses is missing (as in training). None if too little is left."""
    kept = [f for f in frames if not np.isnan(f[USED]).all()]
    return np.stack(kept) if len(kept) >= MIN_USABLE else None


def softmax(logits: np.ndarray) -> np.ndarray:
    logits = np.asarray(logits, np.float64).reshape(-1)
    e = np.exp(logits - logits.max())
    return e / e.sum()
