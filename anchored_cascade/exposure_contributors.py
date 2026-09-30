"""Attribute the exposure registry: which files actually put dev questions into the exposed set.

Streams every candidate file once, extracts ids with the POSIX pattern, intersects with the real
universe, and reports the files that contribute the most, plus the cumulative coverage they explain.

    python exposure_contributors.py --root . --top 30
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")
# NOTE: order matters. Python's re alternation is first-match, so the 32-char pattern MUST
# precede the 24-25 pattern or a 2wiki id is truncated to 25 chars and silently lost.
PATTERNS = {"2wiki": r"[0-9a-f]{32}", "hotpotqa": r"[0-9a-f]{24,25}",
            "musique": r"[2-9]hop[0-9_]*__[0-9_]+"}
VALIDATION = {"hotpotqa": ("data/benchmarks/full_validation/hotpotqa_validation.jsonl", "id"),
              "2wiki": ("data/benchmarks/full_validation/2wiki_validation.jsonl", "_id"),
              "musique": ("data/benchmarks/full_validation/musique_validation.jsonl", "id")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--scan-dir", action="append", default=None,
                    help="repeatable; REPLACES the defaults when given")
    ap.add_argument("--exclude", action="append", default=None,
                    help="repeatable; REPLACES the defaults when given")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    scan_dirs = args.scan_dir or ["reports", "outputs", "data/benchmarks", "data/runs", "data/learned_su"]
    excludes = getattr(args, "exclude", None) or ["*_validation.jsonl", "*_train.jsonl", "*_dev.jsonl"]
    root = args.root.resolve()

    universe, byds = {}, {}
    for ds, (rel, idk) in VALIDATION.items():
        ids = set()
        with (root / rel).open(encoding="utf-8") as h:
            for line in h:
                if line.strip():
                    r = json.loads(line)
                    ids.add(str(r.get(idk) or r.get("id") or r.get("_id")))
        universe[ds] = ids
        print(f"universe[{ds}] = {len(ids)}")
    all_ids = {i for s in universe.values() for i in s}
    for ds, s in universe.items():
        for i in s:
            byds[i] = ds

    rx = re.compile("|".join(PATTERNS.values()))
    files = []
    for d in scan_dirs:
        base = root / d
        if base.exists():
            for ext in ("*.jsonl", "*.json", "*.csv", "*.txt"):
                files += [p for p in base.rglob(ext) if not any(p.match(g) for g in excludes)]
    print(f"scanning {len(files)} files\n")

    contrib = []
    seen = {ds: set() for ds in DATASETS}
    for n, p in enumerate(files, 1):
        if n % 500 == 0:
            print(f"  {n}/{len(files)}  exposed so far: "
                  + ", ".join(f"{ds}={len(seen[ds])}" for ds in DATASETS), flush=True)
        hits = set()
        try:
            with p.open("r", encoding="utf-8", errors="ignore") as h:
                for line in h:
                    for m in rx.findall(line):
                        if m in all_ids:
                            hits.add(m)
        except (OSError, UnicodeDecodeError):
            continue
        if not hits:
            continue
        per = {ds: len({i for i in hits if byds[i] == ds}) for ds in DATASETS}
        new = {ds: len({i for i in hits if byds[i] == ds} - seen[ds]) for ds in DATASETS}
        for ds in DATASETS:
            seen[ds] |= {i for i in hits if byds[i] == ds}
        contrib.append({"file": str(p.relative_to(root)), "total": len(hits),
                        "per_dataset": per, "newly_added": new,
                        "new_total": sum(new.values())})

    contrib.sort(key=lambda c: -c["new_total"])
    print("\nTOP CONTRIBUTORS (by questions they were the first file to expose)")
    print(f"{'new':>7} {'total':>7}  {'h/2w/mq new':>16}  file")
    for c in contrib[:args.top]:
        nd = c["newly_added"]
        print(f"{c['new_total']:7d} {c['total']:7d}  "
              f"{nd['hotpotqa']:5d}/{nd['2wiki']:5d}/{nd['musique']:4d}  {c['file']}")
    print("\nFINAL EXPOSURE")
    for ds in DATASETS:
        print(f"  {ds:10} exposed={len(seen[ds]):6d} / universe={len(universe[ds]):6d} "
              f"-> untouched={len(universe[ds]) - len(seen[ds]):6d}")
    if args.out:
        out = args.out if args.out.is_absolute() else root / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"contributors": contrib,
                                   "exposed": {ds: sorted(seen[ds]) for ds in DATASETS}},
                                  indent=1), encoding="utf-8")
        print(f"\nwritten -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
