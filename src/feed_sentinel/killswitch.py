"""Kill switch: one action stops everything, immediately, mid-run.

Checked before every source and every item. Triggered by either:
  - env FEED_SENTINEL_KILL=1 (or true/yes), or
  - a kill file existing (default ./KILL, override with FEED_SENTINEL_KILL_FILE).
"""
from __future__ import annotations

import os
from pathlib import Path


def kill_requested(kill_file: str | Path | None = None) -> tuple[bool, str]:
    env_val = os.environ.get("FEED_SENTINEL_KILL", "").strip().lower()
    if env_val in {"1", "true", "yes", "on"}:
        return True, "env FEED_SENTINEL_KILL"
    path = Path(kill_file or os.environ.get("FEED_SENTINEL_KILL_FILE", "KILL"))
    if path.exists():
        return True, f"kill file {path}"
    return False, ""
