"""Per-run JSONL trace (saw/decided/called/got) + hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Trace:
    """Append-only JSONL trace for one run. Every event is flushed to disk."""

    def __init__(self, trace_dir: str | Path):
        self.run_id = uuid.uuid4().hex[:12]
        self.dir = Path(trace_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / f"trace-{self.run_id}.jsonl"
        self._seq = 0
        self._fh = self.path.open("a", encoding="utf-8")

    def event(self, kind: str, **fields) -> dict:
        if kind not in {"saw", "decided", "called", "got"}:
            raise ValueError(f"unknown trace kind: {kind}")
        self._seq += 1
        rec = {"seq": self._seq, "ts": _now(), "run_id": self.run_id, "kind": kind, **fields}
        self._fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        self._fh.flush()
        return rec

    def close(self) -> None:
        self._fh.close()


class AuditLog:
    """Hash-chained audit log: each record commits to the previous record's hash."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._prev = self._last_hash()

    def _last_hash(self) -> str:
        if not self.path.exists():
            return "GENESIS"
        last = "GENESIS"
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    last = json.loads(line).get("hash", last)
                except json.JSONDecodeError:
                    continue
        return last

    def record(self, run_id: str, action: str, detail: str) -> dict:
        body = {"ts": _now(), "run_id": run_id, "action": action, "detail": detail, "prev": self._prev}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
        rec = {**body, "hash": digest}
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        self._prev = digest
        return rec
