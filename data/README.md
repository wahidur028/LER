# Data

## What is included

`benchmarks/official/{hotpotqa,2wiki,musique}_dev.jsonl` — the 300-question live cohort (100 per dataset), in the
loader's expected format. This is the cohort behind the 94-trigger results and every ablation.

`cohort_ids/dev300_seed4{2,3,4}_cohort.txt` — `dataset<TAB>question_id` for the three 900-question development
cohorts (300 per dataset per seed). These identify the questions; the questions themselves are **not**
redistributed here.

## What is not included, and how to get it

The seed cohorts are drawn from the full development sets of each benchmark. Download them from the original
releases and place them as below, then pass them with `--dataset-file`:

| Dataset | Source | Expected path |
|---|---|---|
| HotpotQA (distractor dev) | https://hotpotqa.github.io | `data/benchmarks/full_validation/hotpotqa_validation.jsonl` |
| 2WikiMultihopQA (dev) | https://github.com/Alab-NII/2wikimultihop | `data/benchmarks/full_validation/2wiki_validation.jsonl` |
| MuSiQue (MuSiQue-Ans dev) | https://github.com/StonyBrookNLP/musique | `data/benchmarks/full_validation/musique_validation.jsonl` |

Each file is JSON Lines, one question per line, with the original fields of that benchmark
(`_id`/`id`, `question`, `answer`, `context`/`paragraphs`, `supporting_facts`). The loaders in
`cessa_phase1/evaluation/datasets/` read the original formats directly.

To select a cohort:

```bash
python - <<'PY'
import json
keep = {l.split('\t')[1].strip() for l in open('data/cohort_ids/dev300_seed43_cohort.txt')
        if l.startswith('hotpotqa')}
with open('hotpotqa_seed43.jsonl', 'w') as out:
    for line in open('data/benchmarks/full_validation/hotpotqa_validation.jsonl'):
        r = json.loads(line)
        if str(r.get('id') or r.get('_id')) in keep:
            out.write(line)
PY
```

## Licenses

* HotpotQA — CC BY-SA 4.0 (Yang et al., EMNLP 2018)
* 2WikiMultihopQA — Apache 2.0 (Ho et al., COLING 2020)
* MuSiQue — CC BY 4.0 (Trivedi et al., TACL 2022)

Please cite the original papers when using these data.
