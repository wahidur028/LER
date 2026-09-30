"""Post-hoc failure-location analysis (gold support used only for diagnosis)."""
import json, sys, re, collections
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
RUN=f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl'
def norm(t):
    t=str(t).lower().strip(); t=re.sub(r'\b(a|an|the)\b',' ',t); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
def f1(p,g):
    from collections import Counter
    pt=norm(p).split(); gt=norm(g).split()
    if not pt or not gt: return float(pt==gt)
    c=sum((Counter(pt)&Counter(gt)).values())
    if c==0: return 0.0
    pr=c/len(pt); rc=c/len(gt); return 2*pr*rc/(pr+rc)
EX={}
for ds,fn in [('hotpotqa','hotpotqa_dev'),('2wiki','2wiki_dev'),('musique','musique_dev')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/official/{fn}.jsonl'):
        EX[(ds,e.example_id)]=e
rows=[json.loads(l) for l in open(RUN) if l.strip()]
def cov(doc_ids, gold):
    s=set(doc_ids); g=set(gold)
    if not g: return 'nogold'
    hit=len(g & s)
    return 'full' if hit==len(g) else ('partial' if hit>0 else 'none')
sizes=collections.defaultdict(list); ngold=collections.defaultdict(list)
trig=collections.defaultdict(collections.Counter); nontrig=collections.defaultdict(collections.Counter)
detail=[]
answer_in_selected=collections.defaultdict(collections.Counter)
for r in rows:
    ds=r['dataset']; e=EX[(ds,r['example_id'])]; gold=e.supporting_facts or []
    sizes[ds].append(len(e.context_docs)); ngold[ds].append(len(gold))
    doc_text={d.source_doc_id:'' for d in e.context_docs}
    for d in e.context_docs: doc_text[d.source_doc_id]+=' '+d.text
    bcov=cov(r['backbone_doc_ids'],gold)
    # is the gold answer string literally present in the backbone-selected docs' text?
    sel_text=' '.join(doc_text.get(x,'') for x in set(r['backbone_doc_ids']))
    ans_in_sel = norm(e.answer) in norm(sel_text) if norm(e.answer) else False
    corpus_text=' '.join(doc_text.values())
    ans_in_corpus = norm(e.answer) in norm(corpus_text) if norm(e.answer) else False
    if r['triggered']:
        rcov=cov(r['recovery_doc_ids'],gold)
        rec_text=' '.join(doc_text.get(x,'') for x in set(r['recovery_doc_ids']))
        ans_in_rec = norm(e.answer) in norm(rec_text) if norm(e.answer) else False
        recovered = r['recovery_answer'] is not None and str(r['recovery_answer']).strip().upper()!='NOT_FOUND'
        ff=max(f1(r['final_answer'],e.answer),0.0)
        key=f"backbone_cov={bcov} | ans_in_backbone_sel={ans_in_sel} | recovery_cov={rcov} | ans_in_recovery_sel={ans_in_rec} | recovered={recovered} | finalF1>0={ff>0}"
        trig[ds][key]+=1
        trig['ALL'][key]+=1
        detail.append(dict(ds=ds,id=r['example_id'],bcov=bcov,ans_in_sel=ans_in_sel,rcov=rcov,ans_in_rec=ans_in_rec,recovered=recovered,f1=round(ff,2),nb=len(set(r['backbone_doc_ids'])),nr=len(set(r['recovery_doc_ids'])),ngold=len(gold),ans_in_corpus=ans_in_corpus,gold=e.answer,rec=r['recovery_answer']))
    else:
        ff=f1(r['final_answer'],e.answer)
        key=f"backbone_cov={bcov} | ans_in_sel={ans_in_sel} | correct(F1>0)={ff>0} | EM={norm(r['final_answer'])==norm(e.answer)}"
        nontrig[ds][key]+=1; nontrig['ALL'][key]+=1
print("=== corpus size per example (docs) & gold docs per example ===")
for ds in sizes: print(f"  {ds}: docs mean={sum(sizes[ds])/len(sizes[ds]):.1f} min={min(sizes[ds])} max={max(sizes[ds])} | gold docs mean={sum(ngold[ds])/len(ngold[ds]):.2f}")
print("\n=== backbone selected docs count / recovery selected docs count (triggered) ===")
print("  backbone |sel| distribution:", dict(collections.Counter(len(set(r['backbone_doc_ids'])) for r in rows)))
print("  recovery |sel| distribution:", dict(collections.Counter(len(set(r['recovery_doc_ids'])) for r in rows if r['triggered'])))

print("\n=== TRIGGERED (94): coarse buckets ===")
B=collections.Counter()
for d in detail:
    if d['bcov']=='full': b='A: backbone had ALL gold docs (generator false abstention)'
    elif d['bcov']=='partial': b='B: backbone had SOME gold docs (missed hop)'
    else: b='C: backbone had NO gold docs'
    B[b]+=1
for k,v in sorted(B.items()): print(f"  {k}: {v}")
print("\n  gold answer string literally inside backbone-selected text:", sum(d['ans_in_sel'] for d in detail), "/", len(detail))
print("  gold answer string inside example corpus at all:", sum(d['ans_in_corpus'] for d in detail), "/", len(detail))
print("\n=== TRIGGERED: what RECOVER did to gold coverage (backbone_cov -> recovery_cov) ===")
T=collections.Counter((d['bcov'],d['rcov']) for d in detail)
for (a,b),v in sorted(T.items()): print(f"  {a:8} -> {b:8}: {v}")
print("\n=== TRIGGERED: recovery outcome by recovery gold coverage ===")
O=collections.Counter((d['rcov'], 'answered' if d['recovered'] else 'NOT_FOUND', 'F1>0' if d['f1']>0 else 'F1=0') for d in detail)
for k,v in sorted(O.items()): print(f"  rec_cov={k[0]:8} {k[1]:10} {k[2]}: {v}")
print("\n=== TRIGGERED: gold answer string inside RECOVER-selected text vs outcome ===")
O2=collections.Counter((d['ans_in_rec'], 'answered' if d['recovered'] else 'NOT_FOUND') for d in detail)
for k,v in sorted(O2.items()): print(f"  ans_in_recovery_sel={k[0]!s:5} {k[1]}: {v}")
print("\n=== TRIGGERED per dataset: backbone_cov buckets ===")
for ds in ['2wiki','hotpotqa','musique']:
    c=collections.Counter(d['bcov'] for d in detail if d['ds']==ds); print(f"  {ds}: {dict(c)}")
print("\n=== NON-TRIGGERED (206): backbone coverage vs correctness ===")
N=collections.Counter()
for r in rows:
    if r['triggered']: continue
    ds=r['dataset']; e=EX[(ds,r['example_id'])]; gold=e.supporting_facts or []
    bcov=cov(r['backbone_doc_ids'],gold); ff=f1(r['final_answer'],e.answer)
    N[(bcov, 'F1>0' if ff>0 else 'WRONG(F1=0)')]+=1
for k,v in sorted(N.items()): print(f"  backbone_cov={k[0]:8} {k[1]}: {v}")
json.dump(detail,open('./trigger_detail.json','w'),indent=1,ensure_ascii=False)
