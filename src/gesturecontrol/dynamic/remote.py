"""Read single videos from the published archive with HTTP range requests.

Used to fetch the pilot's videos before (or without) the full download.
zipfile checks every video's CRC as it is read.
"""

from __future__ import annotations

import io
import time
import urllib.request


class RemoteFile(io.RawIOBase):
    """A seekable, read-only view of a file on a server that honours ranges."""

    def __init__(self, url: str, size: int, attempts: int = 30):
        self.url, self.size, self.attempts, self.position = url, size, attempts, 0

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = 0) -> int:
        self.position = offset + (0, self.position, self.size)[whence]
        return self.position

    def read(self, n: int = -1) -> bytes:
        n = self.size - self.position if n < 0 else min(n, self.size - self.position)
        body, failures = b"", 0
        while len(body) < n:
            headers = {"User-Agent": "dataset-download", "Range":
                       f"bytes={self.position + len(body)}-{self.position + n - 1}"}
            try:
                with urllib.request.urlopen(
                        urllib.request.Request(self.url, headers=headers), timeout=90) as reply:
                    if reply.status != 206:
                        raise OSError(f"range not honoured: {reply.status}")
                    while block := reply.read(1 << 18):
                        body += block
            except Exception:
                failures += 1
                if failures > self.attempts:
                    raise
                time.sleep(min(120, 5 * failures))
        self.position += len(body)
        return body
