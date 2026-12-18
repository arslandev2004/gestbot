"""Robust scaling fitted on training folds only (EXPERIMENTAL).

dyn-v1 velocity columns are heavy-tailed (excess kurtosis 32.7). `RobustClipper` centres on the
median, divides by the inter-quartile range and clips, using only values that are real
(not masked) in the TRAINING fold. Fitting on anything else is leakage, so `fit` takes the
training rows only and `transform` never changes the fitted values.
"""

from __future__ import annotations

import numpy as np


class RobustClipper:
    def __init__(self, clip: float = 5.0):
        if clip <= 0:
            raise ValueError("clip must be positive")
        self.clip = clip
        self.center_: np.ndarray | None = None
        self.scale_: np.ndarray | None = None

    def fit(self, values: np.ndarray, valid: np.ndarray | None = None) -> "RobustClipper":
        """values (rows, columns); valid (rows,) bool says which rows are real data."""
        x = np.asarray(values, np.float64)
        if x.ndim != 2:
            raise ValueError("values must be 2-D")
        if valid is not None:
            x = x[np.asarray(valid, bool)]
        if len(x) < 2:
            raise ValueError("not enough valid rows to fit")
        q1, med, q3 = np.percentile(x, [25, 50, 75], axis=0)
        iqr = q3 - q1
        self.center_ = med
        self.scale_ = np.where(iqr > 1e-9, iqr, 1.0)       # constant columns are left unscaled
        return self

    def transform(self, values: np.ndarray) -> np.ndarray:
        if self.center_ is None:
            raise RuntimeError("fit first")
        x = (np.asarray(values, np.float64) - self.center_) / self.scale_
        return np.clip(x, -self.clip, self.clip).astype(np.float32)
