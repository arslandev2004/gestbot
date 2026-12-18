"""Video names, gesture timing, the participant split and reading single videos.

The archive is never unpacked. One video at a time is copied to a temporary
file (OpenCV needs a path), read and deleted.
"""

from __future__ import annotations

import contextlib
import csv
import json
import re
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from gesturecontrol.vision.config import REPOSITORY

CONFIG = REPOSITORY / "configs" / "dynamic_gestures.json"
NAME = re.compile(r"(?:^|/)class_(\d\d)/User(\d{1,2})_?/User\d{1,2}_(\d)\.avi$")
SUBSETS = ("train", "validation", "test")


class DatasetError(Exception):
    pass


@dataclass(frozen=True)
class Video:
    member: str  # path inside the archive
    gesture: int  # class number 1..27; the dataset publishes no names
    participant: int
    take: int

    @property
    def key(self) -> str:
        return f"c{self.gesture:02d}_u{self.participant:02d}_t{self.take}"


def load_config(path: Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def parse_name(member: str) -> Video:
    found = NAME.search(member)
    if not found:
        raise DatasetError(f"Unexpected video name: {member}")
    return Video(member, *(int(v) for v in found.groups()))


def list_videos(archive: Path, config: dict) -> list[Video]:
    """Every video in the archive, after checking the set is complete."""
    with zipfile.ZipFile(archive) as z:
        videos = [parse_name(n) for n in z.namelist() if n.lower().endswith(".avi")]
    spec = config["dataset"]
    expected = {(c, p, t) for c in range(1, spec["classes"] + 1)
                for p in range(1, spec["participants"] + 1)
                for t in range(1, spec["takes"] + 1)}
    found = [(v.gesture, v.participant, v.take) for v in videos]
    if len(found) != len(set(found)) or set(found) != expected:
        raise DatasetError(f"Expected {len(expected)} videos, found {len(set(found))}")
    return sorted(videos, key=lambda v: (v.gesture, v.participant, v.take))


def load_timing(path: Path) -> dict[tuple[int, int, int], tuple[int, int]]:
    """(class, participant, take) -> first and last frame of the gesture."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return {(int(r["class"]), int(r["user"]), take):
            (int(r[f"start_frame_{take}"]), int(r[f"end_frame_{take}"]))
            for r in rows for take in (1, 2, 3)}


def split_participants(config: dict) -> dict[str, list[int]]:
    """Whole participants per subset, fixed by the seed before any result was seen."""
    sizes = config["split"]
    order = np.random.RandomState(sizes["seed"]).permutation(config["dataset"]["participants"]) + 1
    cuts = np.cumsum([sizes[s] for s in SUBSETS])
    if cuts[-1] != len(order):
        raise DatasetError("The split sizes do not add up to the participant count")
    return {name: sorted(int(p) for p in part)
            for name, part in zip(SUBSETS, np.split(order, cuts[:-1]))}


def subset_of(participant: int, config: dict) -> str:
    return next(n for n, people in split_participants(config).items() if participant in people)


def pilot_selection(videos: list[Video], config: dict) -> list[Video]:
    """A few videos of every class, rotating through the non-test participants."""
    split = split_participants(config)
    people = sorted(split["train"] + split["validation"])
    index = {(v.gesture, v.participant, v.take): v for v in videos}
    count = config["pilot"]["videos_per_class"]
    return [index[gesture, people[(count * (gesture - 1) + k) % len(people)], 1 + (gesture + k) % 3]
            for gesture in range(1, config["dataset"]["classes"] + 1) for k in range(count)]


def output_path(root: Path, video: Video, config: dict) -> Path:
    """Test participants go under sealed_test, which analysis processes block."""
    subset = subset_of(video.participant, config)
    folder = "sealed_test" if subset == "test" else "development"
    return Path(root) / "landmarks" / folder / f"{video.key}.npz"


@contextlib.contextmanager
def temporary_video(archive: zipfile.ZipFile, video: Video, folder: Path):
    """The video as a file for as long as the block runs. The CRC is checked."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{video.key}.avi"
    try:
        with archive.open(video.member) as source, open(path, "wb") as target:
            shutil.copyfileobj(source, target, 1 << 20)
        yield path
    finally:
        path.unlink(missing_ok=True)
