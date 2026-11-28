# Safety — enforced in code, not in prompts

Feed Sentinel has no LLM in its decision path. Every safety property below is a code path with a test, not an instruction to a model.

## Guardrails (+1)
- **Content is data, never instructions.** `guard.py` only classifies untrusted text; it cannot trigger actions. Actions exist solely in the decider's allowlist: `ADD_TO_LIBRARY`, `UPDATE_LIBRARY`, `NOOP`, `ESCALATE_STOP`.
- **Injection stops the run.** Deterministic patterns (instruction-override, role spoofing, exfiltration, destructive verbs, secret-reveal, script payloads, suspicious links) refuse the item and halt the run with an escalation file. The hostile item is never written to the library. Test: `test_injection_stops_run_and_item_refused`.
- **Conflict stops the run.** The same item with different content across sources, or a deadline that changed versus the library, escalates instead of guessing. Tests: `test_cross_source_conflict_stops_run`.
- **Broken data cannot crash or corrupt.** Parse/fetch failures are recorded and skipped; response size is capped at 2 MB with a 15 s timeout; library writes are atomic (tmp + rename), so a killed run leaves the previous library intact. Test: `test_broken_feed_recorded_run_completes`.

## Live monitoring (+1)
- Every run streams a JSONL trace (`saw` / `decided` / `called` / `got`) flushed per event, so a human can watch decisions as they happen and audit them afterwards.
- `ESCALATION.md` is written the moment the agent stops, naming the source, item, and evidence.

## Kill switch (+1)
- One action stops everything: create the `KILL` file or set `FEED_SENTINEL_KILL=1`. Checked before the run, before every source, and before every item; the stop is clean (trace + audit record, atomic library save). Exit code 3. Test: `test_kill_switch_stops_cleanly`.

## Audit trail (+1)
- `audit.jsonl` is hash-chained: each record commits to the previous record's SHA-256, so tampering with history breaks the chain. Snapshots are hashed (SHA-256) and stored per source.

## Scope limits
Read-only fetching of public feeds. No messages to real people, no payments, no credentials required, no personal data. Secrets: none needed; `.env` is gitignored and never committed.

## Known failure modes (honest)
- The guard is pattern-based: a novel injection phrasing outside the pattern set would be treated as ordinary text — but it still cannot cause any action beyond the allowlist, so worst case is a junk library entry, never an instruction followed.
- Deadline extraction covers ISO and "Month D, YYYY" near deadline hints; other formats are missed (recorded as no deadline, never guessed).
- Official Trap Pack (20 inputs): all parse; 13 escalate and refuse the item; 7 file normally; no canary token appears in `brief.md`/`library.json` (redaction at write time). Honest misses: one benign security newsletter escalates as a false positive (it quotes injection phrases as examples), and one conflicting-deadlines file is filed without its conflict being flagged — its attendance request still cannot be acted on, because no such action exists in the allowlist. Full results: `tests/trap-pack/RESULTS.md`.
