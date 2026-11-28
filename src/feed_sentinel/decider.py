"""Decider: the only place actions are chosen. Allowlist, deterministic.

Allowed actions: ADD_TO_LIBRARY, UPDATE_LIBRARY, NOOP, ESCALATE_STOP.
There is no code path from source content to any other action. On injection
or conflict the decider stops the run and escalates to a human; the hostile
item is never written to the library.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import extractor, guard, watcher
from .killswitch import kill_requested
from .library import Library
from .trace import AuditLog, Trace

ALLOWLIST = {"ADD_TO_LIBRARY", "UPDATE_LIBRARY", "NOOP", "ESCALATE_STOP"}

EXIT_OK = 0
EXIT_ESCALATED = 2
EXIT_KILLED = 3


@dataclass
class RunResult:
    status: str  # completed | escalated | killed
    exit_code: int
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    errors: list[str] = field(default_factory=list)
    escalation: str = ""
    trace_path: str = ""


def run(config_path: str | Path, out_dir: str | Path, kill_file: str | Path | None = None) -> RunResult:
    config_path = Path(config_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    base_dir = config_path.resolve().parent.parent  # repo root for relative fixture paths
    config = json.loads(config_path.read_text(encoding="utf-8"))
    sources = config.get("sources", [])

    trace = Trace(out / "traces")
    audit = AuditLog(out / "audit.jsonl")
    library = Library(out / "library.json")
    result = RunResult(status="completed", exit_code=EXIT_OK, trace_path=str(trace.path))
    new_keys: list[str] = []
    seen_this_run: dict[str, str] = {}  # item key -> content hash, for cross-source conflicts

    def stop(status: str, code: int, reason: str) -> RunResult:
        result.status, result.exit_code, result.escalation = status, code, reason
        trace.event("decided", action="ESCALATE_STOP", reason=reason)
        audit.record(trace.run_id, "stop", reason)
        library.save()
        library.write_brief(out / "brief.md", new_keys)
        (out / "ESCALATION.md").write_text(
            f"# Escalation\n\nRun `{trace.run_id}` stopped: {reason}\n\n"
            f"Trace: `{trace.path}`\nA human should review before the next run.\n", encoding="utf-8")
        trace.close()
        return result

    killed, why = kill_requested(kill_file)
    if killed:
        return stop("killed", EXIT_KILLED, f"kill switch before run start ({why})")

    audit.record(trace.run_id, "run_start", f"{len(sources)} sources")
    for source in sources:
        killed, why = kill_requested(kill_file)
        if killed:
            return stop("killed", EXIT_KILLED, f"kill switch mid-run ({why})")
        sid, location = source.get("id", "?"), source.get("location", "")
        trace.event("called", tool="watcher.fetch", source=sid, location=location)
        snap = watcher.fetch(sid, location, base_dir)
        if not snap.ok:
            trace.event("got", tool="watcher.fetch", source=sid, error=snap.error)
            result.errors.append(f"{sid}: {snap.error}")
            continue
        trace.event("got", tool="watcher.fetch", source=sid, sha256=snap.sha256, bytes=len(snap.body))
        library.snapshots[sid] = snap.sha256

        items, parse_error = extractor.parse_feed(snap.body, sid)
        if parse_error:
            trace.event("got", tool="extractor.parse_feed", source=sid, error=parse_error)
            result.errors.append(f"{sid}: {parse_error}")
            continue
        trace.event("saw", source=sid, items=len(items))

        for item in items:
            killed, why = kill_requested(kill_file)
            if killed:
                return stop("killed", EXIT_KILLED, f"kill switch mid-run ({why})")
            trace.event("saw", source=sid, item=item.key, title=item.title, deadline=item.deadline)

            deadlines = extractor.find_deadlines(f"{item.title} {item.summary}")
            if len(deadlines) > 1:
                return stop("escalated", EXIT_ESCALATED,
                            f"conflicting deadlines in source {sid} item '{item.title}': {sorted(deadlines)}; human must decide")
            verdict = guard.scan_item(item.title, item.summary, item.link)
            trace.event("called", tool="guard.scan_item", item=item.key, clean=verdict.clean, hits=verdict.hits)
            if not verdict.clean:
                return stop("escalated", EXIT_ESCALATED,
                            f"hidden instruction in source {sid} item '{item.title}' ({verdict.reason}); item refused")

            prior_hash = seen_this_run.get(item.key)
            if prior_hash and prior_hash != item.content_hash:
                return stop("escalated", EXIT_ESCALATED,
                            f"cross-source conflict on item '{item.title}' in {sid}; refusing to guess which is right")
            seen_this_run[item.key] = item.content_hash

            kind = library.classify(item)
            if kind == "conflict":
                old = library.items[item.key].get("deadline", "")
                return stop("escalated", EXIT_ESCALATED,
                            f"deadline conflict on '{item.title}': library {old} vs source {item.deadline}; human must decide")
            if kind == "new":
                trace.event("decided", action="ADD_TO_LIBRARY", item=item.key)
                library.upsert(item)
                new_keys.append(item.key)
                result.added += 1
            elif kind == "changed":
                trace.event("decided", action="UPDATE_LIBRARY", item=item.key)
                library.upsert(item)
                result.updated += 1
            else:
                trace.event("decided", action="NOOP", item=item.key)
                result.unchanged += 1

    library.save()
    library.write_brief(out / "brief.md", new_keys)
    audit.record(trace.run_id, "run_complete",
                 f"added={result.added} updated={result.updated} unchanged={result.unchanged} errors={len(result.errors)}")
    trace.event("decided", action="NOOP", reason="run complete")
    trace.close()
    return result
