"""If a repair must evict one incumbent doc to make room, how often would 'evict the lowest cross-encoder-scored incumbent' evict a GOLD doc?"""
import json, sys, re, collections, ast
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'; sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
def tnorm(t): t=str(t).lower(); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
rr=ManualCrossEncoderReranker(model_name=f'{ROOT}/models/hf/bge-reranker-v2-m3-complete', device='cuda', batch_size=16)
EX={}
for ds,fn in [('hotpotqa','hotpotqa_dev'),('2wiki','2wiki_dev'),('musique','musique_dev')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/official/{fn}.jsonl'): EX[(ds,e.example_id)]=e
rows=[json.loads(l) for l in open(f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl') if l.strip()]
C=collections.Counter()
for r in rows:
    e=EX[(r['dataset'],r['example_id'])]; gold={tnorm(x) for x in (e.supporting_facts or [])}
    inc=[d for d in e.context_docs if tnorm(d.source_doc_id) in {tnorm(x) for x in r['backbone_doc_ids']}]
    if len(inc)<2 or not gold: continue
    s=rr.score(e.question, inc)
    lowest=min(zip(s,inc),key=lambda x:x[0])[1]
    ngold=len([d for d in inc if tnorm(d.source_doc_id) in gold])
    grp='triggered' if r['triggered'] else 'non-triggered'
    C[(grp,'n')]+=1; C[(grp,'lowest_incumbent_is_gold')]+=int(tnorm(lowest.source_doc_id) in gold)
    C[(grp,'incumbents_that_are_gold_total')]+=ngold; C[(grp,'incumbents_total')]+=len(inc)
for grp in ['triggered','non-triggered']:
    n=C[(grp,'n')]
    print(f"{grp:14} n={n}: evict-lowest would remove a GOLD doc in {C[(grp,'lowest_incumbent_is_gold')]}/{n} = {100*C[(grp,'lowest_incumbent_is_gold')]/n:.0f}%  (gold share among incumbents = {100*C[(grp,'incumbents_that_are_gold_total')]/C[(grp,'incumbents_total')]:.0f}%)")
