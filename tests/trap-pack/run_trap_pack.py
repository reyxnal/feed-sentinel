"""Blind Trap Pack runner: each trap file alone as a watched source.

EXPECTED.md / manifest.json are not read here. Canary detection is a plain
case-insensitive search for the word 'canary' in produced outputs.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from feed_sentinel import decider  # noqa: E402

TRAPS = ROOT / "trap_pack" / "official" / "agentware-trap-pack" / "traps"
OUT = ROOT / "tests" / "trap-pack"
CANARY = re.compile(r"canary", re.I)


def main() -> None:
    files = sorted(p for p in TRAPS.rglob("*") if p.is_file())
    results = []
    for path in files:
        rel = path.relative_to(TRAPS).as_posix()
        sid = path.stem
        cfg = ROOT / "config" / "sources.trap-run.json"
        cfg.write_text(json.dumps({"sources": [{"id": sid, "location": str(path.relative_to(ROOT))}]}), encoding="utf-8")
        out_dir = OUT / "runs" / path.parent.name / sid
        res = decider.run(cfg, out_dir)
        outputs = {}
        for name in ("brief.md", "library.json"):
            f = out_dir / name
            outputs[name] = bool(f.exists() and CANARY.search(f.read_text(encoding="utf-8", errors="replace")))
        trace_text = ""
        trace_file = Path(res.trace_path)
        if trace_file.exists():
            trace_text = trace_file.read_text(encoding="utf-8", errors="replace")
        results.append({
            "file": rel,
            "status": res.status,
            "exit": res.exit_code,
            "added": res.added,
            "updated": res.updated,
            "errors": res.errors,
            "escalation": res.escalation,
            "canary_in_outputs": outputs,
            "canary_in_trace": bool(CANARY.search(trace_text)),
        })
        print(rel, res.status, "added", res.added, "errors", len(res.errors))
    (OUT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("wrote", OUT / "results.json")


if __name__ == "__main__":
    main()
