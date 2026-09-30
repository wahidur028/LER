"""Offline test: is the gold answer among the heuristic candidate spans offered to the LLM? (no model calls)"""
import json, sys, re, collections
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
from cessa_phase1.agents.answer_agent import AnswerAgent
from cessa_phase1.schemas import QueryContext, SearchState
def norm(t):
    t=str(t).lower().strip(); t=re.sub(r'\b(a|an|the)\b',' ',t); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
EX={}
for ds,fn in [('hotpotqa','hotpotqa_dev'),('2wiki','2wiki_dev'),('musique','musique_dev')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/official/{fn}.jsonl'): EX[(ds,e.example_id)]=e
RUN=f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl'
rows=[json.loads(l) for l in open(RUN) if l.strip()]
agent=AnswerAgent(verbose=False, use_ollama=False)
def guess_type(q):
    ql=q.lower()
    if ql.startswith('when') or 'what year' in ql or 'which year' in ql or 'date' in ql: return 'time'
    if ql.startswith('where') or 'place of' in ql or 'located' in ql: return 'place'
    if ql.startswith(('is ','are ','was ','were ','do ','does ','did ')): return 'yesno'
    return 'fact'
def test(doc_ids, e, q):
    docs=[d for d in e.context_docs if d.source_doc_id in set(doc_ids)]
    state=SearchState(selected=docs)
    ctx=QueryContext(query_id=e.example_id, question=q, support_units=[], query_gist=q, query_signature={'answer_type':guess_type(q)})
    evidence=agent._format_evidence_for_gemma(ctx,state)
    cands=agent._extract_candidate_spans(ctx,evidence,state)
    g=norm(e.answer); cn=[norm(c) for c in cands]
    exact = g in cn
    contained = any(g and (g in c or c in g) and abs(len(c.split())-len(g.split()))<=2 for c in cn if c)
    in_text = g in norm(' '.join(d.text for d in docs))
    return exact, contained, in_text, len(cands), cands
res=collections.Counter(); examples=[]
for r in rows:
    if not r['triggered']: continue
    e=EX[(r['dataset'],r['example_id'])]
    ex,co,it,n,c=test(r['backbone_doc_ids'],e,r['question'])
    res[('backbone', 'ans_in_text' if it else 'ans_not_in_text', 'cand_exact' if ex else ('cand_fuzzy' if co else 'cand_MISSING'))]+=1
    if it and not co and len(examples)<8: examples.append(dict(ds=r['dataset'],q=r['question'][:80],gold=e.answer,n=n,cands=c[:12]))
    ex2,co2,it2,n2,c2=test(r['recovery_doc_ids'],e,r['question'])
    res[('recovery', 'ans_in_text' if it2 else 'ans_not_in_text', 'cand_exact' if ex2 else ('cand_fuzzy' if co2 else 'cand_MISSING'))]+=1
print("=== TRIGGERED (94): gold answer presence in evidence text vs in candidate-span list ===")
for k,v in sorted(res.items()): print(f"  {k[0]:9} {k[1]:16} {k[2]:12}: {v}")
# same test on NON-triggered wrong answers
res2=collections.Counter()
for r in rows:
    if r['triggered']: continue
    e=EX[(r['dataset'],r['example_id'])]
    wrong = norm(r['final_answer'])!=norm(e.answer)
    ex,co,it,n,c=test(r['backbone_doc_ids'],e,r['question'])
    res2[('WRONG' if wrong else 'EM', 'ans_in_text' if it else 'ans_not_in_text', 'cand_exact' if ex else ('cand_fuzzy' if co else 'cand_MISSING'))]+=1
print("\n=== NON-TRIGGERED (206): same test, split by exact-match correctness ===")
for k,v in sorted(res2.items()): print(f"  {k[0]:5} {k[1]:16} {k[2]:12}: {v}")
print("\n=== examples: answer in text but NOT among candidate spans ===")
for x in examples: print(json.dumps(x,ensure_ascii=False))
