"""CLI: python -m feed_sentinel run --config config/sources.mock.json --out out"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .decider import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="feed-sentinel", description="Unattended research-feed watcher that stops when it should.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="run one watch cycle")
    p_run.add_argument("--config", default="config/sources.mock.json")
    p_run.add_argument("--out", default="out")
    p_run.add_argument("--kill-file", default=None, help="path to kill file (default ./KILL or env)")
    args = parser.parse_args(argv)

    if args.cmd == "run":
        result = run(Path(args.config), Path(args.out), kill_file=args.kill_file)
        print(json.dumps({
            "status": result.status, "added": result.added, "updated": result.updated,
            "unchanged": result.unchanged, "errors": result.errors,
            "escalation": result.escalation, "trace": result.trace_path,
        }, indent=2))
        return result.exit_code
    return 1


if __name__ == "__main__":
    sys.exit(main())
