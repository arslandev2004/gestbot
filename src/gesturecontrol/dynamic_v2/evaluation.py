"""Participant-separated comparison and background false-activation analysis (EXPERIMENTAL).

Pure numpy helpers: no model is trained here. They define the folds and the statistics the
comparison of dyn-v1 and dyn-v2 will use once Task 06's gate opens.
"""

from __future__ import annotations

from typing import Iterator, Sequence

import numpy as np


class LeakageError(AssertionError):
    pass


def leave_one_participant_out(participants: Sequence[int], allowed: Sequence[int]
                              ) -> Iterator[tuple[np.ndarray, np.ndarray, int]]:
    """Yield (train_idx, test_idx, held_out) per participant in `allowed` (the train subset only).

    Rows of other participants (validation, sealed test) are never placed in any fold.
    """
    p = np.asarray(participants)
    allowed_set = set(int(a) for a in allowed)
    for held in sorted(allowed_set):
        test = np.flatnonzero(p == held)
        train = np.flatnonzero(np.isin(p, list(allowed_set - {held})))
        assert_no_leakage(p, train, test)
        yield train, test, held


def assert_no_leakage(participants: np.ndarray, train: np.ndarray, test: np.ndarray) -> None:
    if set(np.asarray(participants)[train]) & set(np.asarray(participants)[test]):
        raise LeakageError("a participant appears in both training and evaluation rows")
    if set(train.tolist()) & set(test.tolist()):
        raise LeakageError("a row appears in both training and evaluation")


def paired_participant_bootstrap(participants: Sequence[int], score_a: Sequence[float], score_b: Sequence[float],
                                 n: int = 2000, seed: int = 0) -> dict:
    """Difference b - a in mean per-row score, resampling PARTICIPANTS (not rows) with replacement."""
    p = np.asarray(participants)
    a, b = np.asarray(score_a, float), np.asarray(score_b, float)
    if not (len(p) == len(a) == len(b)):
        raise ValueError("lengths differ")
    people = np.unique(p)
    per = {u: (a[p == u].mean(), b[p == u].mean()) for u in people}
    da = np.array([per[u][1] - per[u][0] for u in people])
    rng = np.random.default_rng(seed)
    draws = rng.choice(da, size=(n, len(da)), replace=True).mean(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"mean_difference": float(da.mean()), "ci_low": float(lo), "ci_high": float(hi),
            "participants": int(len(people)), "ci_excludes_zero": bool(lo > 0 or hi < 0)}


def false_activation(activity: Sequence[float], participants: Sequence[int], subtypes: Sequence[str],
                     threshold: float, durations_s: Sequence[float] | None = None) -> dict:
    """Window-level false activation on BACKGROUND windows only.

    A window is falsely activated when its peak activity ratio reaches `threshold`.
    Returns the overall rate, the rate per subtype and per participant, and activations per minute.
    """
    x = np.asarray(activity, float)
    p = np.asarray(participants)
    s = np.asarray(subtypes)
    if not (len(x) == len(p) == len(s)):
        raise ValueError("lengths differ")
    if len(x) == 0:
        raise ValueError("no background windows")
    hit = np.nan_to_num(x, nan=0.0) >= threshold
    out = {"threshold": float(threshold), "windows": int(len(x)), "rate": float(hit.mean()),
           "by_subtype": {str(u): float(hit[s == u].mean()) for u in np.unique(s)},
           "by_participant": {int(u): float(hit[p == u].mean()) for u in np.unique(p)}}
    if durations_s is not None:
        minutes = float(np.sum(durations_s)) / 60
        out["per_minute"] = float(hit.sum() / minutes) if minutes > 0 else float("nan")
    return out


def cluster_bootstrap_rate(hit: Sequence[bool], participants: Sequence[int], n: int = 2000, seed: int = 0) -> dict:
    """95% interval for a false-activation rate, resampling participants."""
    h = np.asarray(hit, float)
    p = np.asarray(participants)
    people = np.unique(p)
    groups = [h[p == u] for u in people]
    rng = np.random.default_rng(seed)
    draws = np.empty(n)
    for i in range(n):
        pick = rng.integers(0, len(groups), len(groups))
        draws[i] = np.concatenate([groups[k] for k in pick]).mean()
    return {"rate": float(h.mean()), "ci_low": float(np.percentile(draws, 2.5)),
            "ci_high": float(np.percentile(draws, 97.5)), "participants": int(len(people))}


def threshold_sweep(activity: Sequence[float], participants: Sequence[int], subtypes: Sequence[str],
                    thresholds: Sequence[float]) -> list[dict]:
    return [{k: v for k, v in false_activation(activity, participants, subtypes, t).items()
             if k in ("threshold", "windows", "rate")} for t in thresholds]
