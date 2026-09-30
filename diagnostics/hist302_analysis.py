"""Scale the failure-location + candidate-span analysis to the historical 302-trigger collection (gold used post hoc only)."""
import json, sys, re, collections, ast
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
from cessa_phase1.agents.answer_agent import AnswerAgent
from cessa_phase1.schemas import QueryContext, SearchState
def norm(t):
    t=str(t).lower().strip(); t=re.sub(r'\b(a|an|the)\b',' ',t); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
def tnorm(t):  # title normalization to match selected_doc_ids style
    t=str(t).lower(); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
def f1(p,g):
    from collections import Counter
    pt=norm(p).split(); gt=norm(g).split()
    if not pt or not gt: return float(pt==gt)
    c=sum((Counter(pt)&Counter(gt)).values())
    if c==0: return 0.0
    pr=c/len(pt); rc=c/len(gt); return 2*pr*rc/(pr+rc)
ctrl=[json.loads(l) for l in open(f'{ROOT}/reports/recover_controlled_mechanism_collection_v1/run_20260910_053040/control_rows.jsonl') if l.strip()]
need={(r['dataset'],r['example_id']) for r in ctrl}
EX={}
for ds,fn in [('hotpotqa','hotpotqa_validation'),('2wiki','2wiki_validation'),('musique','musique_validation')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/full_validation/{fn}.jsonl'):
        if (ds,e.example_id) in need: EX[(ds,e.example_id)]=e
print("matched examples:", len(EX), "of", len(need))
agent=AnswerAgent(verbose=False, use_ollama=False)
def parse_ids(v):
    if isinstance(v,list): return v
    try: return ast.literal_eval(v)
    except Exception: return json.loads(v)
def docs_for(e, ids):
    ids={tnorm(x) for x in ids}
    return [d for d in e.context_docs if tnorm(d.source_doc_id) in ids or tnorm(d.metadata.get('title',''))  in ids]
def cov(docs, gold):
    s={tnorm(d.source_doc_id) for d in docs}; g={tnorm(x) for x in gold}
    if not g: return 'nogold'
    h=len(g&s); return 'full' if h==len(g) else ('partial' if h>0 else 'none')
def cand_status(e, docs, q):
    state=SearchState(selected=docs); ctx=QueryContext(query_id=e.example_id, question=q, support_units=[], query_gist=q, query_signature={})
    ev=agent._format_evidence_for_gemma(ctx,state); c=[norm(x) for x in agent._extract_candidate_spans(ctx,ev,state)]
    g=norm(e.answer); txt=norm(' '.join(d.text for d in docs))
    in_text=bool(g) and g in txt
    exact=g in c; fuzzy=any(x and (g in x or x in g) and abs(len(x.split())-len(g.split()))<=2 for x in c)
    return in_text, ('exact' if exact else 'fuzzy' if fuzzy else 'MISSING')
by=collections.defaultdict(dict)
for r in ctrl: by[(r['dataset'],r['example_id'])][r['control']]=r
S=collections.Counter(); C=collections.Counter(); T=collections.Counter(); O=collections.Counter(); unmatched=0
for key,arms in by.items():
    e=EX.get(key)
    if e is None: unmatched+=1; continue
    gold=e.supporting_facts or []
    bb=arms['same_evidence_retry']; rc=arms['current_recover']
    bdocs=docs_for(e, parse_ids(bb['selected_doc_ids'])); rdocs=docs_for(e, parse_ids(rc['selected_doc_ids']))
    if not bdocs: unmatched+=1; continue
    bc=cov(bdocs,gold); rcv=cov(rdocs,gold)
    S[('backbone_cov',bc)]+=1; T[(bc,'->',rcv)]+=1
    it,cs=cand_status(e,bdocs,e.question); C[('backbone',it,cs)]+=1
    it2,cs2=cand_status(e,rdocs,e.question); C[('recovery',it2,cs2)]+=1
    ans=rc['answer']; answered=str(ans).strip().upper()!='NOT_FOUND'
    O[(rcv,'answered' if answered else 'NOT_FOUND', 'F1>0' if answered and f1(ans,e.answer)>0 else 'F1=0')]+=1
print("unmatched/skipped:", unmatched)
print("\n=== 302 historical triggers: backbone gold coverage ===")
for k,v in sorted(S.items()): print(" ",k,v)
print("\n=== backbone_cov -> current_recover_cov ===")
for k,v in sorted(T.items()): print(" ",k,v)
print("\n=== answer-in-text vs candidate-span presence (backbone evidence / recovery evidence) ===")
for k,v in sorted(C.items()): print(" ",k,v)
print("\n=== current_recover outcome by recovery gold coverage ===")
for k,v in sorted(O.items()): print(" ",k,v)
