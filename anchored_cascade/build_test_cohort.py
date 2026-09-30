"""Draw disjoint untouched test cohorts from the exposure registry, and freeze them.

Each seed gets its own sample of N questions per dataset, drawn WITHOUT replacement across seeds, so the
seeds are disjoint and can be treated as independent samples. The sampled questions are written out as
benchmark-format JSONL so the loaders read them unchanged, together with a manifest recording the seed,
the sizes, the exposure file hashes and the sha256 of every emitted file.

    python build_test_cohort.py --root . --exposure reports/.../exposure \
        --out reports/recover_untouched_test_v1/cohorts --per-dataset 500 --seeds 101 102 103
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")
VALIDATION = {
    "hotpotqa": ("data/benchmarks/full_validation/hotpotqa_validation.jsonl", "id"),
    "2wiki": ("data/benchmarks/full_validation/2wiki_validation.jsonl", "_id"),
    "musique": ("data/benchmarks/full_validation/musique_validation.jsonl", "id"),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--exposure", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--per-dataset", type=int, default=500,
                    help="target size per dataset per seed; shrunk automatically if a pool is too small")
    ap.add_argument("--min-per-dataset", type=int, default=100,
                    help="refuse to build a cohort smaller than this")
    ap.add_argument("--seeds", type=int, nargs="+", default=[101, 102, 103])
    args = ap.parse_args()
    root = args.root.resolve()
    exp = args.exposure if args.exposure.is_absolute() else root / args.exposure
    out = args.out if args.out.is_absolute() else root / args.out
    out.mkdir(parents=True, exist_ok=True)

    manifest = {"schema_version": "recover.untouched_cohort.v1", "per_dataset": args.per_dataset,
                "seeds": args.seeds, "exposure_dir": str(exp), "datasets": {}, "files": {}}

    for ds in DATASETS:
        untouched_file = exp / f"untouched_{ds}.txt"
        pool = [l.strip() for l in untouched_file.read_text(encoding="utf-8").splitlines() if l.strip()]
        n_ds = min(args.per_dataset, len(pool) // len(args.seeds))
        if n_ds < args.min_per_dataset:
            raise SystemExit(
                f"ERROR: {ds} has only {len(pool)} untouched questions, which gives "
                f"{n_ds} per seed across {len(args.seeds)} seeds, below --min-per-dataset "
                f"{args.min_per_dataset}. Use fewer seeds or lower the minimum.")
        if n_ds < args.per_dataset:
            print(f"  NOTE: {ds} pool is {len(pool)}; shrinking this dataset to {n_ds} per seed", flush=True)
        rng = random.Random(20260923)          # fixed draw order, independent of the per-seed labels
        shuffled = pool[:]
        rng.shuffle(shuffled)
        assigned = {s: sorted(shuffled[i * n_ds:(i + 1) * n_ds])
                    for i, s in enumerate(args.seeds)}

        rel, idk = VALIDATION[ds]
        by_id = {}
        wanted = {q for ids in assigned.values() for q in ids}
        with (root / rel).open(encoding="utf-8") as h:
            for line in h:
                if not line.strip():
                    continue
                r = json.loads(line)
                qid = str(r.get(idk) or r.get("id") or r.get("_id"))
                if qid in wanted:
                    by_id[qid] = line
        missing = wanted - set(by_id)
        if missing:
            raise SystemExit(f"ERROR: {len(missing)} sampled {ds} ids not found in {rel}")

        manifest["datasets"].setdefault(ds, {}).update({"untouched_pool": len(pool), "per_seed": n_ds})
        for s in args.seeds:
            f = out / f"seed{s}" / f"{ds}_test{n_ds}_seed{s}.jsonl"
            f.parent.mkdir(parents=True, exist_ok=True)
            with f.open("w", encoding="utf-8") as h:
                for qid in assigned[s]:
                    h.write(by_id[qid])
            manifest["files"][str(f.relative_to(root))] = {"sha256": sha256(f), "n": len(assigned[s])}
            (f.parent / f"{ds}_ids_seed{s}.txt").write_text("\n".join(assigned[s]) + "\n", encoding="utf-8")
        print(f"  {ds:10} pool={len(pool):6d}  drew {len(args.seeds)} x {n_ds} disjoint")

    # prove disjointness
    overlaps = {}
    for ds in DATASETS:
        sets = {}
        for s in args.seeds:
            p = out / f"seed{s}" / f"{ds}_ids_seed{s}.txt"
            sets[s] = {l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}
        for i, a in enumerate(args.seeds):
            for b in args.seeds[i + 1:]:
                overlaps[f"{ds}:seed{a}-seed{b}"] = len(sets[a] & sets[b])
    manifest["pairwise_overlap"] = overlaps
    bad = {k: v for k, v in overlaps.items() if v}
    print(f"\n  pairwise overlap between seeds: {'ALL ZERO (disjoint)' if not bad else bad}")
    (out / "cohort_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"  manifest -> {out / 'cohort_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
