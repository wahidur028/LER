# Held-out test cohorts

Three disjoint samples of 500 questions per dataset, drawn from questions never used to develop or
evaluate Local Evidence Repair. Pairwise overlap between seeds is zero.

**The question files themselves are not redistributed** (34 MB of benchmark data). What is here:

* `cohort_manifest.json` — sizes, the SHA-256 of every cohort file as it was generated, and the
  proof of pairwise disjointness.
* `seed10{1,2,3}/{dataset}_ids_seed10N.txt` — the question ids, one per line.

To rebuild a cohort exactly, download the benchmark dev sets (see `../README.md`) and select by id:

```bash
python - <<'PY'
import json
keep = {l.strip() for l in open('data/heldout_cohorts/seed101/hotpotqa_ids_seed101.txt') if l.strip()}
with open('hotpotqa_test500_seed101.jsonl', 'w') as out:
    for line in open('data/benchmarks/full_validation/hotpotqa_validation.jsonl'):
        r = json.loads(line)
        if str(r.get('id') or r.get('_id')) in keep:
            out.write(line)
PY
```

Verify against the `sha256` recorded in `cohort_manifest.json`. The exposure registry that defined
"never used" is in `../../results/heldout/exposure_cascade/`, with its scope and limits documented in
that folder's `PROVENANCE.md`.
