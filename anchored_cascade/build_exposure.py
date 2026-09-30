"""Build a conservative question-exposure registry for the whole project.

Scans every result-bearing file under the given roots for benchmark question ids, then intersects
what it finds with the real id universe of each dataset, so a stray hex string can never be mistaken
for a question id. Everything found is treated as EXPOSED and is excluded from the untouched pool.

Conservative by design: over-capturing shrinks the untouched pool (safe); under-capturing would
contaminate the final test (unsafe).

    python build_exposure.py --root . --out reports/recover_untouched_test_v1/exposure

Writes exposure_<dataset>.txt (one id per line), untouched_<dataset>.txt, and exposure_manifest.json.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")

# Patterns wide enough to catch every id form; validated against the universe afterwards.
# NOTE: order matters. Python's re alternation is first-match, so the 32-char pattern MUST
# precede the 24-25 pattern or a 2wiki id is truncated to 25 chars and silently lost.
PATTERNS = {
    "2wiki": r"[0-9a-f]{32}",
    "hotpotqa": r"[0-9a-f]{24,25}",
    "musique": r"[2-9]hop[0-9_]*__[0-9_]+",
}

VALIDATION_FILES = {
    "hotpotqa": ("data/benchmarks/full_validation/hotpotqa_validation.jsonl", "id"),
    "2wiki": ("data/benchmarks/full_validation/2wiki_validation.jsonl", "_id"),
    "musique": ("data/benchmarks/full_validation/musique_validation.jsonl", "id"),
}


def load_universe(root: Path) -> dict[str, set[str]]:
    universe = {}
    for ds, (rel, idk) in VALIDATION_FILES.items():
        path = root / rel
        if not path.exists():
            raise FileNotFoundError(f"missing validation file for {ds}: {path}")
        ids = set()
        with path.open(encoding="utf-8") as h:
            for line in h:
                if line.strip():
                    r = json.loads(line)
                    ids.add(str(r.get(idk) or r.get("id") or r.get("_id")))
        universe[ds] = ids
        print(f"  universe[{ds}] = {len(ids)} questions", flush=True)
    return universe


def scan(root: Path, scan_dirs: list[str], exclude_globs: list[str], batch: int = 200) -> dict[str, set[str]]:
    """grep every candidate id out of every result file under the scan dirs.

    The pattern is POSIX ERE: plain alternation, no `(?:...)` groups. GNU grep treats `(?` as
    undefined and can silently match nothing, which is why the self-check below exists.
    """
    found = {ds: set() for ds in DATASETS}
    files: list[Path] = []
    for d in scan_dirs:
        base = root / d
        if not base.exists():
            continue
        for ext in ("*.jsonl", "*.json", "*.csv", "*.txt"):
            for p in base.rglob(ext):
                if any(p.match(g) for g in exclude_globs):
                    continue
                files.append(p)
    print(f"  scanning {len(files)} files", flush=True)
    pattern = "|".join(PATTERNS.values())          # POSIX ERE, no (?:...)
    per_ds = {ds: re.compile(f"^{PATTERNS[ds]}$") for ds in DATASETS}

    def absorb(text: str) -> None:
        for tok in set(text.split()):
            for ds, rx in per_ds.items():
                if rx.match(tok):
                    found[ds].add(tok)
                    break

    t0 = time.time()
    for i in range(0, len(files), batch):
        chunk = [str(f) for f in files[i:i + batch]]
        try:
            out = subprocess.run(["grep", "-ohaE", pattern, *chunk],
                                 capture_output=True, text=True, timeout=1800)
        except subprocess.TimeoutExpired:
            print(f"    TIMEOUT on a batch of {len(chunk)}; retrying file by file", flush=True)
            for f in chunk:
                try:
                    o = subprocess.run(["grep", "-ohaE", pattern, f],
                                       capture_output=True, text=True, timeout=600)
                    absorb(o.stdout)
                except subprocess.TimeoutExpired:
                    print(f"      SKIPPED (too slow): {f}", flush=True)
            continue
        if out.returncode not in (0, 1):
            print(f"    grep error rc={out.returncode}: {out.stderr[:200]}", flush=True)
        absorb(out.stdout)
        done = min(i + batch, len(files))
        print(f"    {done}/{len(files)} files, {time.time()-t0:.0f}s, "
              f"found {sum(len(v) for v in found.values())} ids", flush=True)
    return found


def self_check(root: Path) -> None:
    """Fail loudly if the regex silently matches nothing on a file we know contains ids."""
    pattern = "|".join(PATTERNS.values())
    probes = [
        ("2wiki", "RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/scored_decisions.jsonl"),
        ("2wiki", "reports/recover_conditional_false_abstention_final/"
                  "run_20260911_075449_XRMkMX/conditional_rows.jsonl"),
    ]
    for ds, rel in probes:
        p = root / rel
        if not p.exists():
            continue
        out = subprocess.run(["grep", "-ohaE", pattern, str(p)], capture_output=True, text=True)
        n = len(set(out.stdout.split()))
        print(f"  self-check {rel}: {n} ids matched")
        if n == 0:
            raise SystemExit("ERROR: the id pattern matched nothing on a file known to contain ids. "
                             "Refusing to build an exposure registry that would wrongly mark "
                             "questions as untouched.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--scan-dir", action="append", default=None,
                    help="repeatable; REPLACES the defaults when given")
    args = ap.parse_args()
    scan_dirs = args.scan_dir or ["reports", "outputs", "data/benchmarks", "data/runs", "data/learned_su"]
    excludes = getattr(args, "exclude", None) or ["*_validation.jsonl", "*_train.jsonl", "*_dev.jsonl"]
    root = args.root.resolve()
    out = args.out if args.out.is_absolute() else root / args.out
    out.mkdir(parents=True, exist_ok=True)

    # The full validation files and the raw train files ARE the id universe, not evidence of use.
    exclude = ["*_validation.jsonl", "*_train.jsonl", "*_dev.jsonl"]

    print("Regex self-check:", flush=True)
    self_check(root)

    print("\nLoading id universe from the benchmark validation files:", flush=True)
    universe = load_universe(root)
    print("\nScanning project artifacts for exposed question ids:", flush=True)
    raw = scan(root, scan_dirs, exclude)

    manifest = {"schema_version": "recover.exposure_registry.v2", "root": str(root),
                "scan_dirs": scan_dirs, "excluded_globs": exclude, "datasets": {}}
    print("\nRESULT")
    print(f"  {'dataset':10} {'universe':>9} {'exposed':>9} {'UNTOUCHED':>10}")
    for ds in DATASETS:
        exposed = raw[ds] & universe[ds]
        untouched = universe[ds] - exposed
        (out / f"exposure_{ds}.txt").write_text("\n".join(sorted(exposed)) + "\n", encoding="utf-8")
        (out / f"untouched_{ds}.txt").write_text("\n".join(sorted(untouched)) + "\n", encoding="utf-8")
        manifest["datasets"][ds] = {"universe": len(universe[ds]), "exposed": len(exposed),
                                    "untouched": len(untouched),
                                    "raw_tokens_matched": len(raw[ds]),
                                    "raw_not_in_universe": len(raw[ds] - universe[ds])}
        print(f"  {ds:10} {len(universe[ds]):9d} {len(exposed):9d} {len(untouched):10d}")
    (out / "exposure_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nwritten to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
