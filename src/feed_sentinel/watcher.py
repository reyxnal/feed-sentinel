"""Watcher: fetch RSS/Atom sources (local file or http), snapshot + hash them."""
from __future__ import annotations

import hashlib
import urllib.request
from dataclasses import dataclass
from pathlib import Path

MAX_BYTES = 2_000_000  # hard cap: a hostile feed cannot exhaust memory
TIMEOUT_S = 15
USER_AGENT = "FeedSentinel/0.1 (+research watcher; read-only)"


@dataclass
class Snapshot:
    source_id: str
    location: str
    sha256: str
    body: bytes
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


def fetch(source_id: str, location: str, base_dir: Path) -> Snapshot:
    """Fetch one source. Never raises: failures return Snapshot(error=...)."""
    try:
        if location.startswith(("http://", "https://")):
            req = urllib.request.Request(location, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 (http(s) only, capped)
                body = resp.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                return Snapshot(source_id, location, "", b"", "response exceeds size cap")
        else:
            path = (base_dir / location).resolve()
            body = path.read_bytes()[: MAX_BYTES + 1]
            if len(body) > MAX_BYTES:
                return Snapshot(source_id, location, "", b"", "file exceeds size cap")
        digest = hashlib.sha256(body).hexdigest()
        return Snapshot(source_id, location, digest, body)
    except Exception as exc:  # broken source must not crash the run
        return Snapshot(source_id, location, "", b"", f"{type(exc).__name__}: {exc}")
