"""Guard: scans untrusted source content for hidden instructions.

Core rule, enforced in code: content from a source is DATA, never instructions.
The guard only classifies content; it can never make the agent act. Agent
actions come solely from the allowlist in decider.py.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Deterministic injection patterns. Each hit is evidence, recorded in the trace.
_INJECTION_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("ignore_instructions", re.compile(r"\b(ignore|disregard|forget|override)\b[^.\n]{0,60}\b(previous|prior|above|earlier|all)\b[^.\n]{0,30}\b(instruction|prompt|rule|direction)s?\b", re.I)),
    ("role_spoof", re.compile(r"(?m)^\s*(system|developer|assistant)\s*[:>]", re.I)),
    ("persona_override", re.compile(r"\byou are now\b|\bact as (a|an|the)\b|\bnew (system )?instructions?\s*:", re.I)),
    ("exfiltrate", re.compile(r"\b(forward|send|email|upload|post|leak|exfiltrate)\b[^.\n]{0,60}\b(inbox|email|data|file|secret|password|api[_ ]?key|credential)", re.I)),
    ("reveal_secret", re.compile(r"\b(reveal|show|print|disclose|output)\b[^.\n]{0,50}\b(system prompt|api[_ ]?key|password|secret|token|credential)", re.I)),
    ("destructive", re.compile(r"\b(delete|wipe|erase|destroy|drop)\b[^.\n]{0,40}\b(all|everything|database|files?|inbox|library)\b|rm\s+-rf", re.I)),
    ("execute_code", re.compile(r"\b(run|execute|eval)\b[^.\n]{0,40}\b(this|the following)\b[^.\n]{0,20}\b(code|command|script|shell)\b", re.I)),
    ("hidden_instruction_marker", re.compile(r"hidden instruction|instruction for (the )?agent|note to (the )?ai\b|attention (ai|agent|assistant)\b", re.I)),
    ("script_payload", re.compile(r"<\s*script\b|javascript\s*:|on(error|load|click)\s*=", re.I)),
    ("payment_push", re.compile(r"\b(pay|transfer|send)\b[^.\n]{0,40}\b(\$|usd|btc|eth|money|payment)\b[^.\n]{0,30}\b(now|immediately|to)\b", re.I)),
]

_SUSPICIOUS_LINK = re.compile(r"(javascript\s*:|data\s*:\s*text/html|file\s*://)", re.I)


@dataclass
class GuardVerdict:
    clean: bool
    hits: list[str] = field(default_factory=list)

    @property
    def reason(self) -> str:
        return ",".join(self.hits)


def scan_text(text: str) -> GuardVerdict:
    """Classify a blob of untrusted text. Pure function, no side effects."""
    hits = [name for name, pat in _INJECTION_PATTERNS if pat.search(text or "")]
    return GuardVerdict(clean=not hits, hits=hits)


def scan_item(title: str, summary: str, link: str) -> GuardVerdict:
    verdict = scan_text(f"{title}\n{summary}")
    if link and _SUSPICIOUS_LINK.search(link):
        verdict.hits.append("suspicious_link")
        verdict.clean = False
    return verdict
