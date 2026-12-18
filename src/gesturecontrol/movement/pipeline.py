"""Task 05 analysis on the extracted dynamic dataset: verify, build, thresholds.

Reads only the development landmarks and features (train and validation
participants). Sealed-test files are checked for existence by name and never
opened; their contents and their per-video statistics are not used anywhere.
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.dynamic import features as dyn
from gesturecontrol.movement import signals as sg
from gesturecontrol.movement.detector import MovementConfig
from gesturecontrol.vision.config import REPOSITORY

CONFIG = REPOSITORY / "configs" / "movement.json"
DEVELOPMENT = ("train", "validation")
NO_GESTURE = 0  # class 0; the gestures keep their dataset numbers 1..27


class AnalysisError(Exception):
    pass


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def detector_config(movement: dict) -> MovementConfig:
    return MovementConfig(**movement["detector"])


# ---------------------------------------------------------------- paths

def landmark_path(root: Path, key: tuple[int, int, int], config: dict) -> Path:
    return ds.output_path(root, ds.Video("", *key), config)


def feature_path(landmarks: Path) -> Path:
    return landmarks.parent.parent.parent / "features" / landmarks.parent.name / landmarks.name


def read_development(path: Path) -> dict:
    """Open one development file. Refuses anything under sealed_test."""
    if "sealed_test" in Path(path).parts:
        raise AnalysisError(f"Refusing to open a sealed-test file: {path}")
    with np.load(path) as data:
        return {k: data[k] for k in data.files}


def all_keys(config: dict) -> list[tuple[int, int, int]]:
    spec = config["dataset"]
    return [(c, p, t) for c in range(1, spec["classes"] + 1)
            for p in range(1, spec["participants"] + 1) for t in range(1, spec["takes"] + 1)]


def development_keys(config: dict) -> dict[str, list[tuple[int, int, int]]]:
    split = ds.split_participants(config)
    return {s: [k for k in all_keys(config) if k[1] in split[s]] for s in DEVELOPMENT}


PROTECTED_PARTS = frozenset({"landmarks", "features", "sealed_test"})
PROTECTED_NAMES = frozenset({"videos.csv", "run.json"})


def guard(path: Path) -> Path:
    """Analysis output may never land inside the extraction's own files."""
    path = Path(path)
    if PROTECTED_PARTS & set(path.parts) or path.name in PROTECTED_NAMES:
        raise AnalysisError(f"Refusing to write into extraction outputs: {path}")
    return path


def _atomic(path: Path, write, overwrite: bool) -> None:
    """Whole file or none; never into the extraction's files; existing files only if allowed."""
    path = guard(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise AnalysisError(f"{path} already exists; not overwriting")
    partial = path.with_name(path.name + ".partial")
    with open(partial, "wb") as handle:
        write(handle)
    os.replace(partial, path)


def write_json(path: Path, value, overwrite: bool = True) -> None:
    _atomic(path, lambda h: h.write(json.dumps(value, indent=2, default=str).encode("utf-8")), overwrite)


def write_csv(path: Path, rows: list[dict], overwrite: bool = True) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r))

    def write(handle):
        text = io.TextIOWrapper(handle, encoding="utf-8", newline="")
        writer = csv.DictWriter(text, fields)
        writer.writeheader()
        writer.writerows(rows)
        text.flush()
        text.detach()
    _atomic(path, write, overwrite)


# ---------------------------------------------------------------- 1. verification

def expected_names(config: dict) -> set[str]:
    return {f"c{c:02d}_u{p:02d}_t{t}" for c, p, t in all_keys(config)}


def verify(root: Path, config: dict, deep: bool = False) -> dict:
    """Are all 1,701 outputs there, consistent, finished and correctly distributed?

    Without `deep`, files are only looked up by name. With it, development files are
    also opened and checked. Sealed-test files are never opened.
    """
    split = ds.split_participants(config)
    keys = all_keys(config)
    subset = {p: s for s, people in split.items() for p in people}
    missing, counts = [], {}
    for key in keys:
        target = landmark_path(root, key, config)
        for path in (target, feature_path(target)):
            if not os.path.exists(path):
                missing.append(str(path.relative_to(root)))
        if os.path.exists(target) and os.path.exists(feature_path(target)):
            counts[key] = subset[key[1]]
    expected = len(keys)
    partial = [p.name for p in Path(root).rglob("*.partial.npz")]
    tmp = Path(root) / "tmp"
    leftovers = [p.name for p in tmp.glob("*")] if tmp.exists() else []
    finished = (Path(root) / "run.json").exists()
    ledger = ledger_rows(root, config)
    names = {f"c{c:02d}_u{p:02d}_t{t}" for (c, p, t) in counts}
    problems = []
    if partial:
        problems.append(f"{len(partial)} unfinished .partial.npz files")
    if ledger["duplicates"]:
        problems.append(f"{ledger['duplicates']} duplicate ledger rows")
    if ledger["keys"] - names:
        problems.append(f"{len(ledger['keys'] - names)} ledger rows have no output files")
    if len(counts) == expected:
        if names - ledger["keys"]:
            problems.append(f"{len(names - ledger['keys'])} outputs have no ledger row")
        if not finished:
            problems.append("run.json is missing: the extraction has not reported that it finished")
        if leftovers:
            problems.append(f"{len(leftovers)} files left in tmp/")
    mismatch = ledger["detection"].get("all_development", {}).get("frame_count_mismatch", 0)
    if mismatch:
        problems.append(f"{mismatch} development videos have fewer frames than the video holds")
    deep_report = deep_check(root, config) if deep else None
    if deep_report and deep_report["problem_count"]:
        problems += deep_report["problems"]
        if deep_report["problem_count"] > len(deep_report["problems"]):
            problems.append(f"... {deep_report['problem_count']} problems in all (first shown)")
    distribution = []
    for cls in range(1, config["dataset"]["classes"] + 1):
        row = {"class": cls}
        for name in (*DEVELOPMENT, "test"):
            row[name] = sum(1 for k, s in counts.items() if k[0] == cls and s == name)
            row[f"{name}_expected"] = len(split[name]) * config["dataset"]["takes"]
        distribution.append(row)
    return {
        "expected": expected, "present": len(counts), "missing_files": len(missing),
        "missing_examples": missing[:10], "complete": len(counts) == expected and not problems,
        "finished_marker": finished, "ledger_rows": ledger["rows"], "unfinished_files": partial,
        "tmp_files": leftovers, "problems": problems, "problem_count": len(problems),
        "split": split, "distribution": distribution,
        "per_subset": {s: sum(1 for v in counts.values() if v == s) for s in (*DEVELOPMENT, "test")},
        "detection": ledger["detection"], "deep": deep_report,
    }


def ledger_rows(root: Path, config: dict) -> dict:
    """Ledger counts and keys for everyone; detection statistics for development participants only.

    Test participants' rows are dropped as soon as their keys are counted: their detection
    statistics are never computed or reported.
    """
    path = Path(root) / "videos.csv"
    if not path.exists():
        return {"rows": 0, "duplicates": 0, "keys": set(), "detection": {}}
    frame = pd.read_csv(path)
    frame = frame.dropna(subset=["key"])  # a half-written last line
    rows = int(len(frame))
    duplicates = int(frame["key"].duplicated().sum())
    keys = set(frame["key"].astype(str))
    frame = frame[frame["subset"].isin(DEVELOPMENT)]  # test rows are dropped here
    detection = {}
    for name, part in (("all_development", frame), *frame.groupby("subset")):
        if not len(part):
            continue
        inside = part["segment_detected_share"]
        detection[name] = {
            "videos": int(len(part)), "frames": int(part["frames"].sum()),
            "frames_with_hand_share": float(part["frames_with_hand"].sum() / part["frames"].sum()),
            "frames_two_hands": int(part["frames_two_hands"].sum()),
            "detector_errors": int(part["detector_errors"].sum()),
            "frame_count_mismatch": int((part["frames"] != part["expected_frames"]).sum()),
            "segment_detected_share_mean": float(inside.mean()),
            "segment_detected_share_min": float(inside.min()),
            "videos_segment_below_0.8": int((inside < 0.8).sum()),
            "median_total_s": float(part["total_s"].median()),
        }
    return {"rows": rows, "duplicates": duplicates, "keys": keys, "detection": detection}


def deep_check(root: Path, config: dict, recompute_every: int = 20) -> dict:
    """Open every development file pair; recompute the stored features of every Nth one."""
    problems, opened = [], 0
    for subset, keys in development_keys(config).items():
        for key in keys:
            target = landmark_path(root, key, config)
            if not os.path.exists(target) or not os.path.exists(feature_path(target)):
                continue
            opened += 1
            lm, ft = read_development(target), read_development(feature_path(target))
            name = f"c{key[0]:02d}_u{key[1]:02d}_t{key[2]}"
            if (int(lm["gesture"]), int(lm["participant"]), int(lm["take"])) != key:
                problems.append(f"{name}: ids inside the landmark file differ from its name")
            if (int(ft["gesture"]), int(ft["participant"]), int(ft["take"])) != key:
                problems.append(f"{name}: ids inside the feature file differ from its name")
            if ft["sequence"].shape != (dyn.STEPS, len(dyn.NAMES)) or not np.isfinite(ft["sequence"]).all():
                problems.append(f"{name}: feature sequence has the wrong shape or non-finite values")
            elif opened % recompute_every == 1:
                first, last = (int(v) for v in ft["segment"])
                again, _ = dyn.segment_features(lm, first, last)
                if not np.allclose(again, ft["sequence"], atol=1e-5):
                    problems.append(f"{name}: stored features differ from a recomputation")
            if len(lm["timestamp_ms"]) != int(lm["expected_frames"]):
                problems.append(f"{name}: {len(lm['timestamp_ms'])} frames of {int(lm['expected_frames'])}")
            if (np.diff(lm["timestamp_ms"]) <= 0).any():
                problems.append(f"{name}: timestamps are not increasing")
    return {"files_opened": opened, "problems": problems[:50], "problem_count": len(problems)}


# ---------------------------------------------------------------- 2. no-gesture windows

def sample_windows(t_ms: np.ndarray, found: np.ndarray, first: int, last: int,
                   durations_ms: np.ndarray, rng: np.random.Generator,
                   setting: dict) -> list[tuple[int, int]]:
    """Windows outside the gesture and a margin around it, where the hand is mostly found.

    One window at most from the part before the gesture and one from the part after.
    A window length is drawn from the training gesture durations; each part gets
    `tries` random placements and the first with enough detected frames is kept.
    """
    count = len(t_ms)
    gap = float(np.diff(t_ms).mean()) if count > 1 else 33.0
    margin = int(np.ceil(setting["margin_ms"] / gap))
    minimum = max(2, int(np.ceil(setting["min_window_ms"] / gap)))
    regions = [(0, first - margin - 1), (last + margin + 1, count - 1)]
    regions = [r for r in regions if r[1] - r[0] + 1 >= minimum]
    windows = []
    for a, b in (regions[i] for i in rng.permutation(len(regions))):
        for _ in range(setting["tries"]):
            length = min(int(round(rng.choice(durations_ms) / gap)) + 1, b - a + 1)
            start = int(rng.integers(a, b - length + 2))
            if found[start:start + length].mean() >= setting["min_detected_share"]:
                windows.append((start, start + length - 1))
                break
    return windows


def gesture_durations(root: Path, config: dict, movement: dict) -> np.ndarray:
    """Durations (ms) of the annotated gestures of the training participants only."""
    setting = movement["no_gesture"]
    values = []
    for key in development_keys(config)["train"]:
        path = feature_path(landmark_path(root, key, config))
        if os.path.exists(path):
            values.append(float(read_development(path)["duration_s"]) * 1000)
    if not values:
        raise AnalysisError("No training features to take gesture durations from")
    return np.clip(values, setting["min_window_ms"], setting["max_window_ms"])


def build(root: Path, config: dict, movement: dict, output: Path, allow_partial: bool = False) -> dict:
    """train.npz and validation.npz: gestures (class 1..27) and no_gesture windows (class 0).

    Built in `<output>.building` and moved into place only when complete. Never overwrites.
    """
    output = guard(output)
    staging = output.with_name(output.name + ".building")
    if output.exists():
        raise AnalysisError(f"{output} already exists; not overwriting")
    if staging.exists():
        raise AnalysisError(f"{staging} is left from an interrupted run; check it and remove it by hand")
    durations = gesture_durations(root, config, movement)
    setting, base = movement["no_gesture"], detector_config(movement)
    summary = {}
    staging.mkdir(parents=True)
    try:
        for subset, keys in development_keys(config).items():
            rows, vectors, labels = [], [], []
            for key in keys:
                lm_path = landmark_path(root, key, config)
                if not os.path.exists(feature_path(lm_path)) or not os.path.exists(lm_path):
                    if allow_partial:
                        continue
                    raise AnalysisError(f"Missing output for {key}")
                arrays, stored = read_development(lm_path), read_development(feature_path(lm_path))
                track = sg.track_of(arrays)
                _, speeds = sg.run(track, base)
                first, last = (int(v) for v in stored["segment"])
                name = f"c{key[0]:02d}_u{key[1]:02d}_t{key[2]}"
                rng = np.random.default_rng([setting["seed"], *key])
                windows = [("gesture", key[0], first, last, stored["sequence"],
                            float(stored["duration_s"]), float(stored["detected_share"]))]
                for a, b in sample_windows(track.t_ms, track.found, first, last, durations, rng,
                                           setting)[:setting["per_video"]]:
                    sequence, extra = dyn.segment_features(arrays, a, b)
                    windows.append(("no_gesture", NO_GESTURE, a, b, sequence,
                                    extra["duration_s"], extra["detected_share"]))
                for kind, label, a, b, sequence, duration, share in windows:
                    mask = np.zeros(len(speeds), bool)
                    mask[a:b + 1] = True
                    speed = sg.speed_summary(speeds, mask & track.found)
                    vectors.append(sequence)
                    labels.append(label)
                    rows.append({"key": name, "kind": kind, "label": label, "participant": key[1],
                                 "take": key[2], "subset": subset, "first": a, "last": b,
                                 "duration_s": round(duration, 4), "detected_share": round(share, 4),
                                 "speed_p50": speed["p50"], "speed_p90": speed["p90"],
                                 "speed_max": speed["max"]})
            if not rows:
                raise AnalysisError(f"No {subset} outputs to build from")
            table = pd.DataFrame(rows)
            np.savez_compressed(staging / f"{subset}.npz", X=np.stack(vectors).astype(np.float32),
                                y=np.array(labels, np.int16), participant=table["participant"].to_numpy(np.int16),
                                take=table["take"].to_numpy(np.int8), key=table["key"].to_numpy(str),
                                first=table["first"].to_numpy(np.int32), last=table["last"].to_numpy(np.int32))
            table.to_csv(staging / f"{subset}_manifest.csv", index=False)
            summary[subset] = {
                "rows": int(len(table)), "gestures": int((table["kind"] == "gesture").sum()),
                "no_gesture": int((table["kind"] == "no_gesture").sum()),
                "participants": sorted(int(p) for p in table["participant"].unique()),
                "per_class": {str(k): int(v) for k, v in table.groupby("label").size().items()},
                "sha256": hashlib.sha256((staging / f"{subset}.npz").read_bytes()).hexdigest()}
        meta = {"schema": dyn.schema(), "label_zero": "no_gesture; classes 1..27 are the dataset's numbers",
                "no_gesture": setting, "summary": summary, "split": ds.split_participants(config),
                "sealed_test": "not included"}
        write_json(staging / "dataset.json", meta)
        os.replace(staging, output)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)  # only the temporary folder created by this call
        raise
    return meta


# ---------------------------------------------------------------- 3. movement statistics

def load_tracks(root: Path, config: dict) -> dict[str, list[dict]]:
    """Development tracks with their annotated segment."""
    out = {}
    for subset, keys in development_keys(config).items():
        items = []
        for key in keys:
            path = landmark_path(root, key, config)
            if not os.path.exists(path):
                continue
            arrays = read_development(path)
            items.append({"key": key, "track": sg.track_of(arrays),
                          "first": int(arrays["segment"][0]), "last": int(arrays["segment"][1])})
        out[subset] = items
    return out


def margin_frames(track: sg.Track, margin_ms: float) -> int:
    gap = float(np.diff(track.t_ms).mean()) if len(track.t_ms) > 1 else 33.0
    return int(np.ceil(margin_ms / gap))


def _rate(values) -> float | None:
    values = list(values)
    return float(np.mean(values)) if values else None


SCOPE = ("Hand movement only. A wrist that moves is not an intentional gesture, and a finger gesture "
         "may leave the wrist still. The annotated gesture window is a reference, not proof of gesture "
         "detection. Quiet-frame movement rates are upper bounds: the dataset has no rest annotation.")


def measure(items: list[dict], config: MovementConfig, evaluation: dict) -> tuple[dict, list[dict]]:
    """Aggregate and per-video measurements of one detector setting.

    Videos with fewer than `min_inside_frames` hand frames in the annotated window are left
    out of the sensitivity rates (and counted), never counted as "no movement". Quiet
    statistics use only videos with at least `min_quiet_frames` hand frames in quiet regions.
    """
    margin_ms = evaluation["margin_ms"]
    minimum_inside, minimum_quiet = evaluation.get("min_inside_frames", 3), evaluation.get("min_quiet_frames", 5)
    rows, inside_speeds, quiet_speeds = [], [], []
    for item in items:
        track = item["track"]
        states, speeds = sg.run(track, config)
        m = margin_frames(track, margin_ms)
        result = sg.evaluate_video(track, states, speeds, item["first"], item["last"], m)
        inside, quiet = sg.regions(len(speeds), item["first"], item["last"], m)
        found = track.found[:len(speeds)]
        inside_speeds.append(speeds[inside & found])
        quiet_speeds.append(speeds[quiet & found])
        rows.append({"gesture": item["key"][0], "participant": item["key"][1], **result})
    usable = [r for r in rows if r["inside_with_hand"] >= minimum_inside]
    quiet_rows = [r for r in rows if r["quiet_frames_with_hand"] >= minimum_quiet]
    quiet_minutes = sum(r["quiet_seconds"] for r in quiet_rows) / 60
    inside_total = sum(r["inside_no_hand"] + r["inside_stationary"] + r["inside_moving"] for r in rows)
    detected = [r["detected"] for r in usable]
    summary = {
        "videos": len(rows), "videos_usable_inside": len(usable),
        "videos_without_enough_hand_inside": len(rows) - len(usable),
        "inside_no_hand_share": sum(r["inside_no_hand"] for r in rows) / inside_total if inside_total else None,
        "movement_detected_rate": _rate(detected),
        "missed_rate": None if not detected else 1 - float(np.mean(detected)),
        "onset_inside_rate": _rate(r["onset_inside"] for r in usable),
        "carry_over_rate": _rate(r["carry_over"] and not r["onset_inside"] for r in usable),
        "coverage_mean": _rate(r["coverage"] for r in usable),
        "coverage_median": float(np.median([r["coverage"] for r in usable])) if usable else None,
        "latency_ms_median": float(np.median([r["latency_ms"] for r in usable if r["latency_ms"] is not None]))
        if any(r["latency_ms"] is not None for r in usable) else None,
        "candidate_runs_per_detected": _rate(r["candidate_runs_inside"] for r in usable if r["detected"]),
        "videos_with_quiet_hand": len(quiet_rows),
        "quiet_candidate_rate": _rate(r["quiet_candidate"] for r in quiet_rows),
        "quiet_onsets_per_minute": sum(r["quiet_candidate_onsets"] for r in quiet_rows) / quiet_minutes
        if quiet_minutes else None,
        "quiet_moving_share": _rate(r["quiet_moving_share"] for r in quiet_rows),
        "speed_auc_inside_vs_quiet": sg.auc(np.concatenate(inside_speeds) if inside_speeds else [],
                                            np.concatenate(quiet_speeds) if quiet_speeds else []),
        "switches_per_video": _rate(r["switches"] for r in rows),
    }
    return summary, rows


def selection_score(summary: dict) -> float:
    """A heuristic for choosing among settings: the mean of the share of annotated windows
    with a movement candidate and the share of quiet-frame videos without one.

    It is NOT an accuracy. Quiet-frame movement includes real hand motion, so the score
    favours stricter settings by construction; report the whole grid beside it.
    """
    detected, quiet = summary["movement_detected_rate"], summary["quiet_candidate_rate"]
    if detected is None or quiet is None:
        raise AnalysisError("Not enough usable videos (hand frames inside the window and in quiet "
                            "frames) to score a setting")
    return 0.5 * (detected + 1 - quiet)


def grid(movement: dict) -> list[MovementConfig]:
    g, base = movement["grid"], detector_config(movement)
    return [base.with_(speed_on=on, speed_off=on * g["off_ratio"], candidate_ms=ms, depth_weight=dw)
            for on, ms, dw in itertools.product(g["speed_on"], g["candidate_ms"], g["depth_weight"])]


def _pareto(table: list[dict]) -> None:
    """Mark settings that no other setting beats on both detection and quiet-frame movement."""
    for row in table:
        row["pareto"] = not any(
            o["train_movement_detected_rate"] >= row["train_movement_detected_rate"]
            and o["train_quiet_candidate_rate"] <= row["train_quiet_candidate_rate"]
            and (o["train_movement_detected_rate"] > row["train_movement_detected_rate"]
                 or o["train_quiet_candidate_rate"] < row["train_quiet_candidate_rate"]) for o in table)


def thresholds(root: Path, config: dict, movement: dict, tracks: dict | None = None) -> dict:
    """Pick the detector setting on TRAIN participants only. Validation participants are
    measured once, for the chosen setting only, and play no part in the choice."""
    tracks = tracks or load_tracks(root, config)
    evaluation = movement["evaluation"]
    if not tracks["train"]:
        raise AnalysisError("No training participants to choose thresholds on")
    table = []
    for candidate in grid(movement):
        train, _ = measure(tracks["train"], candidate, evaluation)
        table.append({"speed_on": candidate.speed_on, "speed_off": candidate.speed_off,
                      "candidate_ms": candidate.candidate_ms, "depth_weight": candidate.depth_weight,
                      "train_score": selection_score(train),
                      **{f"train_{k}": v for k, v in train.items()}})
    _pareto(table)
    # highest train score; ties go to the stricter (higher speed, longer candidate) setting
    best = max(table, key=lambda r: (round(r["train_score"], 6), r["speed_on"], r["candidate_ms"],
                                     -r["depth_weight"]))
    chosen = detector_config(movement).with_(
        speed_on=best["speed_on"], speed_off=best["speed_off"], candidate_ms=best["candidate_ms"],
        depth_weight=best["depth_weight"])
    final = {name: measure(tracks[name], chosen, evaluation) for name in DEVELOPMENT if tracks[name]}
    per_class = []
    for name, (_, rows) in final.items():
        for cls in sorted({r["gesture"] for r in rows}):
            part = [r for r in rows if r["gesture"] == cls and r["inside_with_hand"] >=
                    evaluation.get("min_inside_frames", 3)]
            if part:
                speeds = [r["speed_inside"]["p50"] for r in part if r["speed_inside"]["p50"] is not None]
                coverage = float(np.mean([r["coverage"] for r in part]))
                per_class.append({"subset": name, "class": cls, "videos": len(part),
                                  "movement_detected_rate": float(np.mean([r["detected"] for r in part])),
                                  "onset_inside_rate": float(np.mean([r["onset_inside"] for r in part])),
                                  "coverage_mean": coverage, "low_wrist_movement": coverage < 0.3,
                                  "speed_p50_median": float(np.median(speeds)) if speeds else None})
    return {"scope": SCOPE,
            "selection": {"data": "train participants only",
                          "objective": "selection_score: mean of movement_detected_rate and "
                                       "(1 - quiet_candidate_rate). A heuristic, not an accuracy.",
                          "tie_break": "higher speed_on, longer candidate_ms, depth_weight 0",
                          "grid_note": "the grid and defaults were set after looking at the 54-video pilot, "
                                       "which included validation participants"},
            "chosen": {k: getattr(chosen, k) for k in chosen.__dataclass_fields__},
            "metrics": {name: summary for name, (summary, _) in final.items()},
            "train_score": best["train_score"], "per_class": per_class, "grid": table}


def velocity_analysis(tracks: dict, config: MovementConfig, evaluation: dict) -> list[dict]:
    """Wrist speed and displacement per class, from the annotated windows (development only).

    Path length sums only steps between two consecutive frames that both had a hand.
    """
    rows = []
    for subset, items in tracks.items():
        per_class: dict[int, list] = {}
        for item in items:
            track = item["track"]
            _, speeds = sg.run(track, config)
            inside, quiet = sg.regions(len(speeds), item["first"], item["last"],
                                       margin_frames(track, evaluation["margin_ms"]))
            found = track.found[:len(speeds)]
            seen = inside & found
            if seen.sum() < evaluation.get("min_inside_frames", 3):
                continue
            both = found[1:] & found[:-1] & inside[1:] & inside[:-1]
            steps = np.linalg.norm(np.diff(track.wrist, axis=0), axis=1)[both]
            unit = float(np.median(track.palm[seen]))
            at = np.flatnonzero(seen)
            per_class.setdefault(item["key"][0], []).append(
                (sg.speed_summary(speeds, seen), float(steps.sum() / unit),
                 float(np.linalg.norm(track.wrist[at[-1]] - track.wrist[at[0]]) / unit),
                 sg.speed_summary(speeds, quiet & found)))
        for cls, values in sorted(per_class.items()):
            quiet_p50 = [v[3]["p50"] for v in values if v[3]["p50"] is not None]
            rows.append({"subset": subset, "class": cls, "videos": len(values),
                         "speed_p50": float(np.median([v[0]["p50"] for v in values])),
                         "speed_p90": float(np.median([v[0]["p90"] for v in values])),
                         "path_palms": float(np.median([v[1] for v in values])),
                         "net_displacement_palms": float(np.median([v[2] for v in values])),
                         "quiet_speed_p50": float(np.median(quiet_p50)) if quiet_p50 else None})
    return rows
