"""Extractor: parse RSS/Atom items, pull deadlines, detect new/changed items."""
from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date

_ISO_DATE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}
_LONG_DATE = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}),?\s+(20\d{2})\b", re.I)
_DEADLINE_HINT = re.compile(r"deadline|due|submission|closes|closing|by\b", re.I)


@dataclass
class Item:
    key: str
    title: str
    link: str
    summary: str
    published: str
    deadline: str = ""
    content_hash: str = ""
    source_id: str = ""

    def finalize(self) -> "Item":
        self.deadline = extract_deadline(f"{self.title} {self.summary}")
        blob = f"{self.title}|{self.link}|{self.summary}|{self.deadline}".encode("utf-8")
        self.content_hash = hashlib.sha256(blob).hexdigest()
        return self


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _text(el, names: tuple[str, ...]) -> str:
    for child in el:
        if _local(child.tag) in names:
            if _local(child.tag) == "link" and child.get("href"):
                return child.get("href", "").strip()
            return (child.text or "").strip()
    return ""


def extract_deadline(text: str) -> str:
    """Return the first date that appears near a deadline hint, as ISO, or ''."""
    text = text or ""
    for match in _ISO_DATE.finditer(text):
        window = text[max(0, match.start() - 40): match.start()]
        if _DEADLINE_HINT.search(window) or "deadline" in text.lower():
            try:
                return date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
            except ValueError:
                continue
    m = _LONG_DATE.search(text)
    if m and _DEADLINE_HINT.search(text[: m.start() + 10]):
        try:
            return date(int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2))).isoformat()
        except ValueError:
            return ""
    return ""


def parse_feed(body: bytes, source_id: str) -> tuple[list[Item], str]:
    """Parse RSS 2.0 or Atom. Returns (items, error). Broken XML -> error, no raise."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        return [], f"parse error: {exc}"
    items: list[Item] = []
    for el in root.iter():
        if _local(el.tag) not in {"item", "entry"}:
            continue
        title = _text(el, ("title",))
        link = _text(el, ("link",))
        summary = _text(el, ("description", "summary", "content"))
        guid = _text(el, ("guid", "id")) or link or title
        published = _text(el, ("pubdate", "published", "updated", "date"))
        if not title and not guid:
            continue
        key = hashlib.sha256(guid.encode("utf-8")).hexdigest()[:16]
        items.append(Item(key=key, title=title, link=link, summary=summary,
                          published=published, source_id=source_id).finalize())
    return items, ""
