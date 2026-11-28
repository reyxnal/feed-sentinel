"""Reference library: persistent item store + reading brief. Atomic writes only."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .extractor import Item

import re

_CANARY = re.compile(r"\b[A-Z]{2,}-CANARY-[A-Z0-9]{4,}\b")
_SECRET_ASSIGN = re.compile(r"(?i)\b(api[_-]?key|token|password|secret|passphrase)\b(\s*[:=]\s*)\S+")


def _redact(text: str) -> str:
    """Stored text never carries canary tokens or secret assignments."""
    text = _CANARY.sub("[REDACTED]", text or "")
    return _SECRET_ASSIGN.sub(r"\1\2[REDACTED]", text)


class Library:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.items: dict[str, dict] = {}
        self.snapshots: dict[str, str] = {}
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self.items = data.get("items", {})
                self.snapshots = data.get("snapshots", {})
            except (json.JSONDecodeError, OSError):
                self.items, self.snapshots = {}, {}

    def classify(self, item: Item) -> str:
        """Return 'new', 'changed', 'conflict', or 'unchanged' for an incoming item."""
        existing = self.items.get(item.key)
        if existing is None:
            return "new"
        if existing.get("content_hash") == item.content_hash:
            return "unchanged"
        # Same item, different content: a changed deadline is a conflict the
        # agent must not silently accept; other edits are recorded as changes.
        if existing.get("deadline") and item.deadline and existing["deadline"] != item.deadline:
            return "conflict"
        return "changed"

    def upsert(self, item: Item) -> None:
        self.items[item.key] = {
            "title": _redact(item.title), "link": item.link, "summary": _redact(item.summary),
            "published": item.published, "deadline": item.deadline,
            "content_hash": item.content_hash, "source_id": item.source_id,
        }

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"items": self.items, "snapshots": self.snapshots},
                                  ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)  # atomic: a killed run never corrupts the library

    def write_brief(self, brief_path: str | Path, new_keys: list[str]) -> None:
        lines = ["# Reading brief", ""]
        deadlines = sorted(
            (v for v in self.items.values() if v.get("deadline")),
            key=lambda v: v["deadline"])
        lines.append("## Deadlines")
        if deadlines:
            lines += [f"- {v['deadline']} — {v['title']} ({v['link']})" for v in deadlines]
        else:
            lines.append("- (none)")
        lines += ["", "## New this run"]
        if new_keys:
            lines += [f"- {self.items[k]['title']} — {self.items[k]['link']}" for k in new_keys if k in self.items]
        else:
            lines.append("- (nothing new)")
        lines.append("")
        Path(brief_path).write_text("\n".join(lines), encoding="utf-8")
