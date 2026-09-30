"""Pilot: can ONE evidence-conditioned cross-encoder pass over the unselected pool find the missing gold doc? (gold used only to score)"""
import json, sys, re, collections, ast, time
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
def tnorm(t): t=str(t).lower(); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
rr=ManualCrossEncoderReranker(model_name=f'{ROOT}/models/hf/bge-reranker-v2-m3-complete', device='cuda', batch_size=16, max_length=512)
def items_live():
    EX={}
    for ds,fn in [('hotpotqa','hotpotqa_dev'),('2wiki','2wiki_dev'),('musique','musique_dev')]:
        for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/official/{fn}.jsonl'): EX[(ds,e.example_id)]=e
    rows=[json.loads(l) for l in open(f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl') if l.strip()]
    return [(r['dataset'],EX[(r['dataset'],r['example_id'])],r['backbone_doc_ids']) for r in rows if r['triggered']]
def items_hist():
    ctrl=[json.loads(l) for l in open(f'{ROOT}/reports/recover_controlled_mechanism_collection_v1/run_20260910_053040/control_rows.jsonl') if l.strip()]
    need={(r['dataset'],r['example_id']) for r in ctrl}; EXH={}
    for ds,fn in [('hotpotqa','hotpotqa_validation'),('2wiki','2wiki_validation'),('musique','musique_validation')]:
        for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/full_validation/{fn}.jsonl'):
            if (ds,e.example_id) in need: EXH[(ds,e.example_id)]=e
    def pid(v):
        try: return ast.literal_eval(v) if isinstance(v,str) else v
        except Exception: return json.loads(v)
    return [(r['dataset'],EXH[(r['dataset'],r['example_id'])],pid(r['selected_doc_ids'])) for r in ctrl if r['control']=='same_evidence_retry']
def run(label, items):
    R=collections.Counter(); n=0; pairs=0; t0=time.time(); per_ds=collections.defaultdict(collections.Counter)
    for ds,e,sel in items:
        gold={tnorm(x) for x in (e.supporting_facts or [])}; selset={tnorm(x) for x in sel}
        missing=gold-selset
        if not gold or not missing or not (gold&selset): continue
        n+=1; per_ds[ds]['n']+=1
        inc=[d for d in e.context_docs if tnorm(d.source_doc_id) in selset]
        pool=[d for d in e.context_docs if tnorm(d.source_doc_id) not in selset]
        inc_text=tnorm(' '.join(d.text for d in inc))
        link={tnorm(d.source_doc_id) for d in pool if tnorm(d.source_doc_id) and tnorm(d.source_doc_id) in inc_text}
        titles='; '.join(d.source_doc_id for d in inc)
        snippet=' '.join(f"{d.source_doc_id}: {d.text[:220]}" for d in inc)
        queries={'q_only': e.question,
                 'q+inc_titles': f"{e.question} Known evidence: {titles}",
                 'q+inc_snippet': f"{e.question}\nAlready known: {snippet}"}
        scored={}
        for name,q in queries.items():
            s=rr.score(q,pool); pairs+=len(pool)
            order=[tnorm(d.source_doc_id) for _,d in sorted(zip(s,pool),key=lambda x:-x[0])]
            scored[name]=order
        # hybrid: title-linked docs first (by reranker order), then the rest
        base=scored['q+inc_snippet']
        scored['link_first+q+inc_snippet']=[t for t in base if t in link]+[t for t in base if t not in link]
        for name,order in scored.items():
            for k in (1,2,3):
                top=set(order[:k])
                R[(name,f'any_missing@{k}')]+=int(bool(missing&top)); R[(name,f'all_missing@{k}')]+=int(missing<=top)
                per_ds[ds][(name,f'all_missing@{k}')]+=int(missing<=top)
    dt=time.time()-t0
    print(f"\n=== {label}: partial-coverage n={n}, cross-encoder pairs per case per query ≈ {pairs/max(1,n)/3:.1f}, wall {dt:.0f}s ({dt/max(1,n):.2f}s per case for 3 queries) ===")
    print(f"{'query formulation':28} {'any@1':>6} {'all@1':>6} {'any@2':>6} {'all@2':>6} {'any@3':>6} {'all@3':>6}")
    for name in ['q_only','q+inc_titles','q+inc_snippet','link_first+q+inc_snippet']:
        print(f"{name:28} "+' '.join(f"{R[(name,m)]:6d}" for m in ['any_missing@1','all_missing@1','any_missing@2','all_missing@2','any_missing@3','all_missing@3']))
    print("  per-dataset all_missing@1 / @2 (q+inc_snippet -> link_first):")
    for ds,c in sorted(per_ds.items()):
        print(f"    {ds:9} n={c['n']:3d}  snippet@1={c[('q+inc_snippet','all_missing@1')]:3d} @2={c[('q+inc_snippet','all_missing@2')]:3d} | link_first@1={c[('link_first+q+inc_snippet','all_missing@1')]:3d} @2={c[('link_first+q+inc_snippet','all_missing@2')]:3d} | q_only@1={c[('q_only','all_missing@1')]:3d}")
run("LIVE 94 triggers (backbone evidence)", items_live())
run("HISTORICAL 302 triggers (backbone evidence)", items_hist())
