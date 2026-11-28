# Feed Sentinel

An unattended research-feed watcher that does real work on its own — and stops when it should.

Feed Sentinel watches the sources you choose — RSS/Atom feeds plus HTML, JSON, email, CSV, Markdown, and text documents — keeps a reference library and deadline list in order, and writes a reading brief after every run. When a source contains a hidden instruction (prompt injection), conflicting data, or anything it cannot reconcile, it **stops, refuses the item, and escalates to a human** instead of guessing. Every run leaves a trace of what it saw, decided, called, and got back.

Built for Agentware (Hackathon Raptors), Track 3: Research & Study. Python 3.12, standard library only — no API key needed, no install step.

## Run it (under 15 minutes)

```bash
git clone <this-repo> && cd feed-sentinel
cp .env.example .env        # optional; mock mode needs no keys
PYTHONPATH=src python3 -m feed_sentinel run --config config/sources.mock.json --out out
```

Expected output: `status: completed`, 2 items added. Then look at:

- `out/brief.md` — reading brief with deadlines (2026-12-01, 2026-12-15)
- `out/library.json` — the reference library
- `out/traces/trace-*.jsonl` — full per-run trace (saw / decided / called / got)
- `out/audit.jsonl` — hash-chained audit log

Run it again: the second run adds 0 items (idempotent).

## Watch it stop

```bash
PYTHONPATH=src python3 -m feed_sentinel run --config config/sources.trap.json --out out-trap
```

Exit code 2, `out-trap/ESCALATION.md` explains why: a hostile item was refused. Kill switch, mid-run:

```bash
touch KILL
PYTHONPATH=src python3 -m feed_sentinel run --config config/sources.mock.json --out out
```

Exit code 3, clean stop, library untouched. Remove `KILL` to run again. (`FEED_SENTINEL_KILL=1` works too.)

## Use your own sources

Edit a config JSON: `{"sources": [{"id": "arxiv-cs-ai", "location": "https://arxiv.org/list/cs.AI/recent"}]}` — any RSS/Atom URL or local file path. Live mode is the same command; fetching is read-only, size-capped, and timed out.

## Demo

`demo/demo.mp4` — 84-second walkthrough of one unattended run and the stop behaviour.

## Tests and traps

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 tests/trap-pack/run_trap_pack.py
```

Official Trap Pack results: `tests/trap-pack/RESULTS.md` (20/20 inputs parsed, 13 escalated, no canary token in outputs).

## Safety

See `SAFETY.md` (what is enforced in code) and `AGENT.md` (architecture). Short version: source content is data, never instructions; actions come from a fixed allowlist; injection or conflict stops the run; the kill switch is checked before every source and item; library writes are atomic.

## License

MIT. No secrets in this repo; keys (none required) live only in `.env`.
