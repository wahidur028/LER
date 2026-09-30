"""Model-free oracle: for partial-coverage triggers, how far is full coverage, and does a title-link heuristic find the missing gold doc?"""
import json, sys, re, collections, ast
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
def tnorm(t): t=str(t).lower(); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
def analyze(label, items):
    """items: iterable of (ds, example, selected_doc_ids)"""
    S=collections.Counter(); RANK=collections.Counter(); n_partial=0
    for ds,e,sel in items:
        gold={tnorm(x) for x in (e.supporting_facts or [])}
        selset={tnorm(x) for x in sel}
        missing=gold-selset
        if not gold or not missing or not (gold&selset): continue   # partial-coverage only
        n_partial+=1
        S[(ds,'missing=%d'%len(missing))]+=1
        pool=[d for d in e.context_docs if tnorm(d.source_doc_id) not in selset]
        inc_text=tnorm(' '.join(d.text for d in e.context_docs if tnorm(d.source_doc_id) in selset))
        inc_titles={tnorm(d.source_doc_id) for d in e.context_docs if tnorm(d.source_doc_id) in selset}
        # heuristic 1: pool docs whose TITLE is mentioned in incumbent evidence text (forward link)
        fwd=[d for d in pool if tnorm(d.source_doc_id) and tnorm(d.source_doc_id) in inc_text]
        # heuristic 2: pool docs whose TEXT mentions an incumbent title (backward link)
        bwd=[d for d in pool if any(t and t in tnorm(d.text) for t in inc_titles)]
        # heuristic 3: pool docs whose title appears in the question (question-entity link)
        qn=tnorm(e.question); qlink=[d for d in pool if tnorm(d.source_doc_id) and tnorm(d.source_doc_id) in qn]
        for name,cands in [('fwd_title_link',fwd),('bwd_title_link',bwd),('question_title_link',qlink),('fwd_or_bwd',fwd+[d for d in bwd if d not in fwd]),('any_link',fwd+[d for d in bwd if d not in fwd]+[d for d in qlink if d not in fwd and d not in bwd])]:
            hit=any(tnorm(d.source_doc_id) in missing for d in cands)
            allhit=missing <= {tnorm(d.source_doc_id) for d in cands}
            RANK[(name,'contains_a_missing_gold')]+=int(hit); RANK[(name,'contains_ALL_missing_gold')]+=int(allhit)
            RANK[(name,'sum_candidates')]+=len(cands)
        RANK[('pool','sum_size')]+=len(pool)
    print(f"\n=== {label}: partial-coverage cases n={n_partial} ===")
    for k,v in sorted(S.items()): print("  ",k,v)
    print(f"   mean pool size (unselected docs) = {RANK[('pool','sum_size')]/max(1,n_partial):.1f}")
    for name in ['fwd_title_link','bwd_title_link','question_title_link','fwd_or_bwd','any_link']:
        print(f"   {name:22}: mean #cands={RANK[(name,'sum_candidates')]/max(1,n_partial):.2f}  contains a missing gold={RANK[(name,'contains_a_missing_gold')]}/{n_partial}  contains ALL missing gold={RANK[(name,'contains_ALL_missing_gold')]}/{n_partial}")
EX={}
for ds,fn in [('hotpotqa','hotpotqa_dev'),('2wiki','2wiki_dev'),('musique','musique_dev')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/official/{fn}.jsonl'): EX[(ds,e.example_id)]=e
rows=[json.loads(l) for l in open(f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl') if l.strip()]
analyze("LIVE triggered, backbone evidence", ((r['dataset'],EX[(r['dataset'],r['example_id'])],r['backbone_doc_ids']) for r in rows if r['triggered']))
analyze("LIVE NON-triggered (wrong or right), backbone evidence", ((r['dataset'],EX[(r['dataset'],r['example_id'])],r['backbone_doc_ids']) for r in rows if not r['triggered']))
ctrl=[json.loads(l) for l in open(f'{ROOT}/reports/recover_controlled_mechanism_collection_v1/run_20260910_053040/control_rows.jsonl') if l.strip()]
need={(r['dataset'],r['example_id']) for r in ctrl}
EXH={}
for ds,fn in [('hotpotqa','hotpotqa_validation'),('2wiki','2wiki_validation'),('musique','musique_validation')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/full_validation/{fn}.jsonl'):
        if (ds,e.example_id) in need: EXH[(ds,e.example_id)]=e
def pid(v):
    try: return ast.literal_eval(v) if isinstance(v,str) else v
    except Exception: return json.loads(v)
analyze("HISTORICAL 302 triggers, backbone evidence", ((r['dataset'],EXH[(r['dataset'],r['example_id'])],pid(r['selected_doc_ids'])) for r in ctrl if r['control']=='same_evidence_retry'))
