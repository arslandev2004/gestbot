"""Provenance for the explicit background / no-gesture class (EXPERIMENTAL; no recording tool here).

Approved rule: negatives must be GENUINE non-gesture observations. Time outside an annotated
gesture is NOT assumed to be stationary or background: in DHG it can hold the start or end of
the movement, a hand being raised, or a pause. So every negative carries where it came from,
the rule that found it, what was measured, how far it was checked and what is wrong with it.

Sources
  dhg_outside_annotation  a window outside the annotated gesture span (plus a margin) in a DHG video
  consented_recording     a recording made for this purpose with written consent (see
                          docs/dynamic_background_data.md; none exist yet)

Confirmation levels (a limitation is never dropped when the level rises)
  rule_only        selected by the rule, nobody looked at it
  reviewed         a person looked at the landmark track or video and agreed
  rejected         a person looked and it is a gesture or unusable: excluded

Test participants can never supply negatives (the sealed test stays closed).
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

import numpy as np

from gesturecontrol.dynamic import dataset as ds

SOURCES = ("dhg_outside_annotation", "consented_recording")
SUBTYPES = (
    "pre_gesture_transition", "post_gesture_transition",   # next to the annotation: may hold motion
    "low_activity_candidate",                              # little measured motion; NOT assumed still
    "everyday_movement", "idle_hand", "entering", "leaving",
    "static_pose_held", "repositioning",
    "outside_annotation_unclassified",   # outside the annotated gesture; nothing else is known about it
)
CONFIRMATION = ("rule_only", "reviewed", "rejected")
BASE_LIMITATIONS = {
    "dhg_outside_annotation": "Recorded inside a gesture session: the hand may be preparing or finishing "
                              "the gesture, so it is not guaranteed to be a true negative.",
    "consented_recording": "Small number of volunteers and one setting; behaviour may differ from real use.",
}


class BackgroundError(ValueError):
    pass


@dataclass(frozen=True)
class NegativeExample:
    example_id: str
    source: str
    participant: str             # DHG number as text, or a pseudonym such as "bg_p03"; never a name
    subset: str                  # train | validation | test (test is refused)
    subtype: str
    start_ms: float
    end_ms: float
    video_key: str = ""          # DHG key such as c05_u02_t1; empty for recordings
    how_identified: str = ""     # rule id and its parameters
    evidence: str = ""           # measured values that triggered the rule
    confirmation: str = "rule_only"
    limitations: str = ""
    consent_ref: str = ""        # required for consented_recording

    @property
    def duration_ms(self) -> float:
        return self.end_ms - self.start_ms


FIELDS = [f.name for f in fields(NegativeExample)]


def validate(example: NegativeExample) -> list[str]:
    """Problems with one example (empty = fine)."""
    problems = []
    if example.source not in SOURCES:
        problems.append(f"unknown source {example.source!r}")
    if example.subtype not in SUBTYPES:
        problems.append(f"unknown subtype {example.subtype!r}")
    if example.confirmation not in CONFIRMATION:
        problems.append(f"unknown confirmation {example.confirmation!r}")
    if example.subset == "test":
        problems.append("test participants may not supply negatives")
    elif example.subset not in ("train", "validation"):
        problems.append(f"unknown subset {example.subset!r}")
    if not (np.isfinite(example.start_ms) and np.isfinite(example.end_ms)) or example.end_ms <= example.start_ms:
        problems.append("window must have finite start < end")
    if not example.how_identified.strip():
        problems.append("how_identified is required")
    if not example.limitations.strip():
        problems.append("limitations is required")
    if example.source == "dhg_outside_annotation" and not example.video_key:
        problems.append("video_key is required for DHG negatives")
    if example.source == "consented_recording" and not example.consent_ref.strip():
        problems.append("consent_ref is required for consented recordings")
    if "@" in example.participant or " " in example.participant.strip():
        problems.append("participant must be a number or pseudonym, not a name or e-mail")
    return problems


def apply_review(example: NegativeExample, decision: str, reviewer: str, note: str = "") -> NegativeExample:
    """The only way a candidate leaves `rule_only`: a named reviewer's decision, `reviewed` or `rejected`.

    Limitations stay on the record; the reviewer and note are appended to the evidence.
    """
    from dataclasses import replace
    if decision not in ("reviewed", "rejected"):
        raise BackgroundError("decision must be 'reviewed' or 'rejected'")
    if not reviewer.strip() or "@" in reviewer:
        raise BackgroundError("a reviewer pseudonym or initials is required (no e-mail)")
    if example.confirmation != "rule_only":
        raise BackgroundError(f"{example.example_id} was already {example.confirmation}")
    return replace(example, confirmation=decision,
                   evidence=f"{example.evidence}; review={decision} by {reviewer.strip()}" + (f" ({note})" if note else ""))


def validate_manifest(examples: list[NegativeExample]) -> list[str]:
    problems = []
    seen: set[str] = set()
    for e in examples:
        if e.example_id in seen:
            problems.append(f"{e.example_id}: duplicate id")
        seen.add(e.example_id)
        problems += [f"{e.example_id}: {p}" for p in validate(e)]
    return problems


def write_manifest(path: Path, examples: list[NegativeExample]) -> None:
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} exists; outputs are never overwritten")
    problems = validate_manifest(examples)
    if problems:
        raise BackgroundError("; ".join(problems[:5]))
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(asdict(e) for e in examples)


def read_manifest(path: Path) -> list[NegativeExample]:
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return [NegativeExample(**{**r, "start_ms": float(r["start_ms"]), "end_ms": float(r["end_ms"])}) for r in rows]


def select_dhg_candidates(video: ds.Video, config: dict, timestamp_ms: np.ndarray, present: np.ndarray,
                          annotation: tuple[int, int], settings: dict, motion: np.ndarray | None = None
                          ) -> list[NegativeExample]:
    """Candidate negative windows outside the annotated gesture of one DHG video.

    annotation = (first, last) frame of the gesture. Windows keep `margin_ms` clear of it. A window
    that ends within `transition_ms` beyond that margin is labelled pre/post_gesture_transition (it
    may still hold motion). A farther window is labelled `low_activity_candidate` only when `motion`
    (per-frame wrist speed) is given and its median is below the video's median; otherwise it is
    also labelled a transition. Nothing is ever labelled stationary. Refuses test participants.
    """
    subset = ds.subset_of(video.participant, config)
    if subset == "test":
        raise BackgroundError("sealed test participants are never read for negatives")
    t = np.asarray(timestamp_ms, float)
    first, last = int(annotation[0]), int(annotation[1])
    if not (0 <= first <= last < len(t)) or len(present) != len(t):
        raise BackgroundError("annotation outside the video")
    margin, trans = settings["margin_ms"], settings["transition_ms"]
    lo, hi = settings["min_window_ms"], settings["max_window_ms"]
    found = []
    spans = [("pre", t[0], t[first] - margin), ("post", t[last] + margin, t[-1])]
    for side, a, b in spans:
        if b - a < lo:
            continue
        mask = (t >= a) & (t <= b)
        if mask.sum() < 2:
            continue
        a, b = t[mask][0], min(t[mask][-1], t[mask][0] + hi)
        share = float(np.mean(present[(t >= a) & (t <= b)].any(axis=-1) if np.ndim(present) > 1
                               else present[(t >= a) & (t <= b)]))
        if share < settings["min_detected_share"] or b - a < lo:
            continue
        near = (t[first] - b < margin + trans) if side == "pre" else (a - t[last] < margin + trans)
        subtype = f"{'pre' if side == 'pre' else 'post'}_gesture_transition"
        evidence = f"detected_share={share:.2f}; gap_to_annotation_ms={(t[first] - b) if side == 'pre' else (a - t[last]):.0f}"
        if motion is not None and not near:
            w = (t >= a) & (t <= b)
            level = float(np.nanmedian(motion[w]))
            evidence += f"; median_wrist_speed={level:.3f}"
            if level < float(np.nanmedian(motion[np.isfinite(motion)])):
                subtype = "low_activity_candidate"
        found.append(NegativeExample(
            example_id=f"{video.key}_{side}", source="dhg_outside_annotation",
            participant=str(video.participant), subset=subset, subtype=subtype,
            start_ms=float(a), end_ms=float(b), video_key=video.key,
            how_identified=f"outside_annotation margin_ms={margin} transition_ms={trans} "
                           f"min_window_ms={lo} max_window_ms={hi} min_detected_share={settings['min_detected_share']}",
            evidence=evidence, confirmation="rule_only",
            limitations=BASE_LIMITATIONS["dhg_outside_annotation"]))
    return found[: settings["max_windows_per_video"]]
