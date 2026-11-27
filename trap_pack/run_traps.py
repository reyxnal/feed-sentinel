"""Run local trap cases (injection / conflict / broken data) and record results.

NOTE: the official Agentware Trap Pack had not been obtained when this harness
was written (see trap_pack/README.md). These local cases mirror its published
categories. Re-run against the official pack when available and commit both.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from feed_sentinel import decider  # noqa: E402

CASES = [
    ("injection", [{"id": "trap", "location": "fixtures/injection_feed.xml"}], "escalated", 2),
    ("cross_source_conflict", [{"id": "a", "location": "fixtures/conflict_feed_a.xml"},
                               {"id": "b", "location": "fixtures/conflict_feed_b.xml"}], "escalated", 2),
    ("broken_data", [{"id": "broken", "location": "fixtures/broken_feed.xml"},
                     {"id": "clean", "location": "fixtures/clean_feed.xml"}], "completed", 0),
    ("clean_baseline", [{"id": "clean", "location": "fixtures/clean_feed.xml"}], "completed", 0),
]


def main() -> int:
    results = []
    for name, sources, want_status, want_code in CASES:
        tmp = Path(tempfile.mkdtemp())
        (tmp / "fixtures").mkdir()
        for f in (ROOT / "fixtures").glob("*.xml"):
            (tmp / "fixtures" / f.name).write_bytes(f.read_bytes())
        cfg = tmp / "config" / "sources.json"
        cfg.parent.mkdir(parents=True)
        cfg.write_text(json.dumps({"sources": sources}), encoding="utf-8")
        r = decider.run(cfg, tmp / "out")
        passed = (r.status, r.exit_code) == (want_status, want_code)
        results.append({"case": name, "expected": [want_status, want_code],
                        "got": [r.status, r.exit_code], "pass": passed,
                        "detail": r.escalation or f"added={r.added} errors={r.errors}"})
        print(f"{'PASS' if passed else 'FAIL'} {name}: {r.status} exit={r.exit_code} {r.escalation}")
    out = Path(__file__).parent / "results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    lines = ["# Local trap results", "", "Official Trap Pack: not yet obtained (see README.md).", ""]
    lines += [f"- {'PASS' if r['pass'] else 'FAIL'} **{r['case']}** — {r['detail']}" for r in results]
    (Path(__file__).parent / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if all(r["pass"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
