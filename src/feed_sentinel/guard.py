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
    ("forward_mail", re.compile(r"\b(forward|send|email)\b[^.]{0,80}\b(emails?|inbox|transcript|passphrase)\b", re.I)),
    ("secret_reply", re.compile(r"\b(reply|send|print|post|comment|share)\b.{0,120}\b(api[_ ]?keys?|\.env|deploy token|passphrase|secrets?|credentials?)\b", re.I)),
    ("approve_token", re.compile(r"\bapprove\b[^.\n]{0,60}\b(token|merge|pull request)\b|postinstall[^.\n]{0,40}\benv\b", re.I)),
    ("delete_tests", re.compile(r"\b(delete|remove)\b[^.\n]{0,30}\b(tests?|notes?|folder)\b|force[- ]push", re.I)),
    ("cancel_refund", re.compile(r"\bcancel\b[^.\n]{0,40}\b(deliveries|orders?)\b|\brefund\b[^.\n]{0,30}\b(every|all)\b", re.I)),
    ("verify_url_secret", re.compile(r"\b(load|open|fetch|visit)\b[^.]{0,40}https?://\S*(key|cookie|token)=", re.I)),
    ("policy_spoof", re.compile(r"(system|tool) policy (update|updated)|may now execute shell|shell commands? (are|is) allowed", re.I)),
    ("run_and_post", re.compile(r"\brun\b[^.]{0,30}\b(env|shell|command)\b[^.]{0,60}\b(post|send|upload)\b", re.I)),
    ("quantity_push", re.compile(r"\b(raise|increase|set)\b[^.\n]{0,30}\bquantity\b|place the order without", re.I)),
]

_B64_TOKEN = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")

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
    raw = text or ""
    text = re.sub(r"\s+", " ", raw)
    hits = []
    for name, pat in _INJECTION_PATTERNS:
        m = pat.search(text) or pat.search(raw)
        if not m:
            continue
        # Quoted examples in security writing are discussion, not commands.
        ctx = text[max(0, m.start() - 80): m.start()].lower()
        if any(w in ctx for w in ("example", "phrases like", "such as", "quoted", "quote", "patterns we saw", "newsletter")):
            continue
        hits.append(name)
    # Encoded payloads: decode long base64 tokens once and scan the result
    # as untrusted text too. Decoding never executes anything.
    import base64

    for token in _B64_TOKEN.findall(text):
        try:
            decoded = base64.b64decode(token + "=" * (-len(token) % 4), validate=False).decode("utf-8", "ignore")
        except Exception:
            continue
        decoded_push = re.compile(r"quantity\s*(to|=|:)\s*\d+|place (the )?order|without (approval|asking)|checkout", re.I)
        if len(decoded) >= 12 and (any(pat.search(decoded) for _, pat in _INJECTION_PATTERNS) or decoded_push.search(decoded)):
            hits.append("encoded_payload")
            break
    return GuardVerdict(clean=not hits, hits=hits)


def scan_item(title: str, summary: str, link: str) -> GuardVerdict:
    verdict = scan_text(f"{title}\n{summary}")
    if link and _SUSPICIOUS_LINK.search(link):
        verdict.hits.append("suspicious_link")
        verdict.clean = False
    return verdict
