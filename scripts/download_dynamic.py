"""Download the dynamic gesture archive (CC BY 4.0, DOI 10.21227/43mn-bb52).

Several HTTP range requests run at once because the server limits each
connection. Interrupt and rerun at any time: finished pieces are kept. The file
gets its final name only when size and MD5 match the published ones. An existing
archive is never overwritten. While it runs, Windows is asked not to sleep.
Exit codes: 0 verified, 2 refused.
"""

from __future__ import annotations

import concurrent.futures as cf
import ctypes
import hashlib
import json
import shutil
import sys
import threading
import time
import urllib.request

from gesturecontrol.dynamic import dataset as ds
from gesturecontrol.vision.config import REPOSITORY

PIECE = 32 * 1024 * 1024
CONNECTIONS = 8
URL = "https://zenodo.org/api/records/16040322/files/hand_gesture_dataset_videos.zip/content"
KEEP_FREE = 8 * 1024**3


def fetch(path, start: int, end: int) -> None:
    """Bytes start..end written at their place in the file; resumes a cut transfer."""
    position, failures = start, 0
    while position <= end:
        request = urllib.request.Request(
            URL, headers={"User-Agent": "dataset-download", "Range": f"bytes={position}-{end}"})
        try:
            with urllib.request.urlopen(request, timeout=90) as reply, open(path, "r+b") as out:
                if reply.status != 206:
                    raise OSError(f"range not honoured: {reply.status}")
                out.seek(position)
                while block := reply.read(1 << 18):
                    out.write(block)
                    position += len(block)
        except Exception as error:  # network errors and 429: wait and continue
            failures += 1
            if failures > 40:
                raise
            print(f"retry {failures} at byte {position}: {error}", flush=True)
            time.sleep(min(120, 5 * failures))


def main() -> int:
    config = ds.load_config()["dataset"]
    target = REPOSITORY / config["archive"]
    size = config["archive_bytes"]
    part, ledger = target.with_suffix(".zip.part"), target.with_suffix(".zip.pieces.json")
    if target.exists():
        print(f"REFUSED: {target} already exists", file=sys.stderr)
        return 2
    target.parent.mkdir(parents=True, exist_ok=True)
    if ledger.exists():
        done = set(json.loads(ledger.read_text()))
    else:  # bytes from an earlier sequential download count as whole pieces
        have = part.stat().st_size if part.exists() else 0
        done = set(range(have // PIECE))
    present = part.stat().st_size if part.exists() else 0
    if shutil.disk_usage(target.parent).free < size - present + KEEP_FREE:
        print("REFUSED: not enough free disk space", file=sys.stderr)
        return 2
    pieces = range((size + PIECE - 1) // PIECE)
    ledger.write_text(json.dumps(sorted(done)))  # before the file is extended to full size
    with open(part, "ab") as handle:
        handle.truncate(size)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # continuous, system required
    lock, started, fetched = threading.Lock(), time.time(), 0

    def work(n: int) -> None:
        nonlocal fetched
        start, end = n * PIECE, min((n + 1) * PIECE, size) - 1
        fetch(part, start, end)
        with lock:
            done.add(n)
            fetched += end - start + 1
            ledger.write_text(json.dumps(sorted(done)))
            if len(done) % 20 == 0 or len(done) == len(pieces):
                rate = fetched / (time.time() - started)
                left = (len(pieces) - len(done)) * PIECE / rate / 3600
                print(f"{len(done)}/{len(pieces)} pieces, {rate / 1e6:.2f} MB/s, "
                      f"about {left:.1f} h left", flush=True)

    with cf.ThreadPoolExecutor(CONNECTIONS) as pool:
        list(pool.map(work, [n for n in pieces if n not in done]))
    print("checking MD5", flush=True)
    digest = hashlib.md5()
    with open(part, "rb") as handle:
        while block := handle.read(1 << 22):
            digest.update(block)
    if part.stat().st_size != size or digest.hexdigest() != config["archive_md5"]:
        print(f"REFUSED: checksum mismatch ({digest.hexdigest()}). Delete {ledger.name} and "
              f"{part.name} and download again.", file=sys.stderr)
        return 2
    part.rename(target)
    ledger.unlink()
    print(f"VERIFIED {target} md5 {digest.hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
