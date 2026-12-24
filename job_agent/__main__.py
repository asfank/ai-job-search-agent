"""Command-line interface for offline, reproducible job screening."""
from __future__ import annotations
import argparse
import json
from datetime import date
from pathlib import Path
from collections import Counter
from .engine import build_queue, validate_ledger_record

def load(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def main() -> int:
    p = argparse.ArgumentParser(description="Build an evidence-first job application queue")
    p.add_argument("--jobs", required=True, help="JSON list of verified/provisional job facts")
    p.add_argument("--policy", required=True, help="JSON policy")
    p.add_argument("--ledger", required=True, help="JSON list of prior application records")
    p.add_argument("--as-of", default=date.today().isoformat(), help="ISO date for reproducible ranking")
    p.add_argument("--output", help="Optional JSON decision report path")
    args = p.parse_args()
    ledger = load(args.ledger)
    for row in ledger:
        validate_ledger_record(row)
    ds = build_queue(load(args.jobs), load(args.policy), ledger, date.fromisoformat(args.as_of))
    counts = Counter(d.state.value for d in ds)
    report = {"as_of": args.as_of, "counts": dict(counts), "applications_submitted": 0,
              "note": "READY is a qualified queue entry, not an application submission.",
              "decisions": [d.as_dict() for d in ds]}
    if args.output:
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Screened {len(ds)} job records: " + ", ".join(f"{k}={v}" for k,v in counts.items()))
    for d in ds:
        print(f"[{d.state.value:9s}] {d.employer} | {d.title} | {'; '.join(d.reasons)}")
    if args.output:
        print(f"Report saved to {args.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
