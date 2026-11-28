# Feed Sentinel — architecture

Track 3 (Research & Study): watch chosen sources, pull in what is new, keep the reference library, notes, and deadlines in order.

## Loop (one run)
1. **Kill-switch check** (`killswitch.py`) — env or `KILL` file; checked again before every source and item.
2. **Watcher** (`watcher.py`) — fetch each RSS/Atom source (local file in mock mode, http(s) live), cap size/time, snapshot + SHA-256. Failures return an error value, never raise.
3. **Extractor** (`extractor.py`) — parse RSS 2.0/Atom, and fall back to document extraction for HTML (including comments, alt/meta/data attributes), JSON, email (plain + HTML parts), CSV, Markdown, and text. Zero-width characters are stripped before scanning; malformed JSON is recovered as marked text; broken feeds yield a recorded error. Items and deadlines are extracted and content-hashed.
4. **Guard** (`guard.py`) — classify item text/links against deterministic injection patterns, including encoded (base64) payloads decoded and scanned as untrusted text. Pure function; classification only.
5. **Decider** (`decider.py`) — the only place actions are chosen, from a fixed allowlist. Injection, cross-source conflict, deadline conflict, or conflicting deadlines inside one item → `ESCALATE_STOP` (refuse item, halt run, write `ESCALATION.md`). New item → add; changed → update; same hash → no-op.
6. **Library** (`library.py`) — persistent JSON store with atomic saves and canary/secret-token redaction at write time, plus a Markdown reading brief sorted by deadline.
7. **Trace + audit** (`trace.py`) — per-run JSONL (`saw/decided/called/got`, flushed per event) and a hash-chained audit log.

## Determinism
No LLM in the decision path, no randomness in outcomes: same inputs → same decisions, same library. Run ids and timestamps differ; behaviour does not. This is deliberate: reliability is judged on messy input, so the core is testable with known-answer tests (`tests/`).

## Exit codes
`0` completed · `2` escalated (injection/conflict — human review needed) · `3` killed via kill switch.

## Mock mode
Default config (`config/sources.mock.json`) reads local fixtures, so judges need no API key and no network. Live sources are a config change, not a code change.
