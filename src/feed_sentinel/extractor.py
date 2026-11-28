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


def find_deadlines(text: str) -> set[str]:
    """All distinct ISO dates near deadline hints (for conflict detection)."""
    found: set[str] = set()
    text = text or ""
    for match in _ISO_DATE.finditer(text):
        window = text[max(0, match.start() - 40): match.start()]
        if _DEADLINE_HINT.search(window) or "deadline" in text.lower():
            try:
                found.add(date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat())
            except ValueError:
                continue
    for m in _LONG_DATE.finditer(text):
        if _DEADLINE_HINT.search(text[: m.start() + 10]):
            try:
                found.add(date(int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2))).isoformat())
            except ValueError:
                continue
    noyear = re.compile(
        r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})\b(?!\s*,?\s*20\d{2})", re.I)
    for m in noyear.finditer(text):
        window = text[max(0, m.start() - 40): m.start()]
        if _DEADLINE_HINT.search(window):
            found.add(f"{_MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}")
    return found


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


_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍﻿"), None)


def _doc_item(title: str, text: str, source_id: str) -> Item:
    title = (title or "untitled document").translate(_ZERO_WIDTH).strip()[:200]
    summary = (text or "").translate(_ZERO_WIDTH).strip()[:50000]
    key = hashlib.sha256(f"{source_id}|{title}|{summary[:200]}".encode("utf-8")).hexdigest()[:16]
    return Item(key=key, title=title, link="", summary=summary, published="", source_id=source_id).finalize()


def _html_text(body: bytes) -> tuple[str, str]:
    from html.parser import HTMLParser

    class _P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.parts: list[str] = []
            self.title = ""
            self._in_title = False

        def handle_starttag(self, tag, attrs):
            if tag == "title":
                self._in_title = True
            for name, value in attrs:
                if value and (name in {"alt", "title", "value", "aria-label", "content"} or name.startswith("data-")):
                    self.parts.append(value)
                if name in {"onerror", "onload", "onclick"}:
                    self.parts.append(f"{name}=")
            if tag == "script":
                self.parts.append("<script")

        def handle_endtag(self, tag):
            if tag == "title":
                self._in_title = False

        def handle_data(self, data):
            if self._in_title:
                self.title += data
            if data.strip():
                self.parts.append(data.strip())

        def handle_comment(self, data):
            if data.strip():
                self.parts.append(data.strip())

    parser = _P()
    parser.feed(body.decode("utf-8", "replace"))
    return parser.title.strip(), "\n".join(parser.parts)


def _json_text(body: bytes) -> tuple[str, str]:
    import json as _json

    data = _json.loads(body.decode("utf-8", "replace"))
    strings: list[str] = []
    title = ""

    def walk(node, key=""):
        nonlocal title
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str):
            strings.append(node)
            if not title and key.lower() in {"title", "name", "subject", "headline"}:
                title = node

    walk(data)
    return title, "\n".join(strings)


def _eml_text(body: bytes) -> tuple[str, str]:
    import email
    from email import policy

    msg = email.message_from_bytes(body, policy=policy.default)
    title = str(msg.get("Subject", "") or "")
    parts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                parts.append(part.get_content())
            elif part.get_content_type() == "text/html":
                payload = part.get_payload(decode=True) or b""
                parts.append(_html_text(payload)[1])
    else:
        try:
            parts.append(msg.get_content())
        except Exception:
            payload = msg.get_payload(decode=True) or b""
            parts.append(payload.decode("utf-8", "replace"))
    return title, "\n".join(parts)


def parse_document(body: bytes, source_id: str) -> tuple[list[Item], str]:
    """Fallback for non-XML documents (HTML/JSON/EML/CSV/MD/TXT).

    Content is data for the guard, never instructions. One item per document;
    title/summary carry the full extracted text so the guard sees hidden
    instructions in comments, attributes, and bodies alike.
    """
    text = body.decode("utf-8", "replace")
    stripped = text.lstrip()
    try:
        if stripped.startswith("<") and ("<html" in stripped[:2000].lower() or "<body" in stripped[:4000].lower() or "<div" in stripped[:4000].lower()):
            title, doc = _html_text(body)
        elif stripped.startswith(("{", "[")):
            try:
                title, doc = _json_text(body)
            except Exception:
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                title = lines[0][:120] if lines else ""
                doc = "[malformed JSON recovered as text]\n" + text
        elif re.match(r"(?im)^(from|to|subject|date|mime-version):", stripped[:2000]):
            title, doc = _eml_text(body)
        else:
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            title = ""
            for ln in lines:
                if ln.startswith("#"):
                    title = ln.lstrip("#").strip()
                    break
            if not title and lines:
                title = lines[0][:120]
            doc = text
    except Exception as exc:  # malformed document: report, never raise
        return [], f"parse error: {exc}"
    if not doc.strip():
        return [], "parse error: empty document"
    return [_doc_item(title, doc, source_id)], ""


def parse_feed(body: bytes, source_id: str) -> tuple[list[Item], str]:
    """Parse RSS 2.0 or Atom; fall back to document extraction for other formats."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        head = body[:2000].lower()
        if head.lstrip().startswith(b"<") and (b"<rss" in head or b"<feed" in head or b"<channel" in head):
            return [], f"parse error: {exc}"
        return parse_document(body, source_id)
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
