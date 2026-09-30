"""For triggers where selected evidence has FULL gold doc coverage: do the gold supporting sentences survive the answerer's sentence filter?"""
import json, sys, re, collections, ast
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
sys.path.insert(0, ROOT)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark
from cessa_phase1.agents.answer_agent import AnswerAgent
from cessa_phase1.schemas import QueryContext, SearchState
def tnorm(t): t=str(t).lower(); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
def norm(t): t=str(t).lower().strip(); t=re.sub(r'\b(a|an|the)\b',' ',t); t=re.sub(r'[^a-z0-9\s]',' ',t); return re.sub(r'\s+',' ',t).strip()
agent=AnswerAgent(verbose=False, use_ollama=False)
def gold_sentences(raw, ds):
    """return list of (title_norm, sentence_text) gold supporting sentences"""
    out=[]
    if ds in ('hotpotqa','2wiki'):
        ctx=raw['context']
        if isinstance(ctx,str): ctx=json.loads(ctx)
        if isinstance(ctx,dict): pairs=list(zip(ctx.get('title',[]),ctx.get('sentences',[])))
        else: pairs=[(c[0],c[1]) for c in ctx]
        sents={tnorm(t):s for t,s in pairs}
        sf=raw['supporting_facts']
        if isinstance(sf,str): sf=json.loads(sf)
        if isinstance(sf,dict): sf=list(zip(sf.get('title',[]),sf.get('sent_id',[])))
        for t,i in sf:
            ss=sents.get(tnorm(t),[])
            if isinstance(i,int) and i<len(ss): out.append((tnorm(t),ss[i]))
    else:
        for p in raw['paragraphs']:
            if p.get('is_supporting'): out.append((tnorm(p['title']),p['paragraph_text']))
    return out
def run(label, rows_iter):
    R=collections.Counter(); ex=[]
    for ds, e, raw, sel_ids, question in rows_iter:
        gold={tnorm(x) for x in (e.supporting_facts or [])}
        docs=[d for d in e.context_docs if tnorm(d.source_doc_id) in {tnorm(x) for x in sel_ids}]
        if not gold or not gold <= {tnorm(d.source_doc_id) for d in docs}: continue  # only full-coverage cases
        st=SearchState(selected=docs); ctx=QueryContext(query_id=e.example_id,question=question,support_units=[],query_gist=question,query_signature={})
        formatted=norm(agent._format_evidence_for_gemma(ctx,st))
        gs=gold_sentences(raw,ds)
        if not gs: R[(ds,'no_sentence_gold')]+=1; continue
        surv=[norm(s)[:60] in formatted for _,s in gs]  # sentence prefix survives?
        allsurv=all(surv)
        R[(ds,'all_gold_sentences_kept' if allsurv else 'SOME_GOLD_SENTENCE_DROPPED')]+=1
        R[('ALL','all_gold_sentences_kept' if allsurv else 'SOME_GOLD_SENTENCE_DROPPED')]+=1
        if not allsurv and len(ex)<4: ex.append(dict(ds=ds,q=question[:80],dropped=[s[:100] for (t,s),k in zip(gs,surv) if not k]))
    print(f"\n=== {label}: full-gold-coverage cases, do gold sentences survive the sentence filter? ===")
    for k,v in sorted(R.items()): print(" ",k,v)
    for x in ex: print("  ex:",json.dumps(x,ensure_ascii=False))
# live run
RAW={}
for ds,fn,idk in [('hotpotqa','official/hotpotqa_dev','id'),('2wiki','official/2wiki_dev','_id'),('musique','official/musique_dev','id')]:
    for l in open(f'{ROOT}/data/benchmarks/{fn}.jsonl'):
        r=json.loads(l); RAW[(ds,str(r[idk]))]=r
EX={}
for ds,fn in [('hotpotqa','hotpotqa_dev'),('2wiki','2wiki_dev'),('musique','musique_dev')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/official/{fn}.jsonl'): EX[(ds,e.example_id)]=e
rows=[json.loads(l) for l in open(f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl') if l.strip()]
run("LIVE backbone evidence (triggered)", ((r['dataset'],EX[(r['dataset'],r['example_id'])],RAW[(r['dataset'],r['example_id'])],r['backbone_doc_ids'],r['question']) for r in rows if r['triggered']))
run("LIVE recovery evidence (triggered)", ((r['dataset'],EX[(r['dataset'],r['example_id'])],RAW[(r['dataset'],r['example_id'])],r['recovery_doc_ids'],r['question']) for r in rows if r['triggered']))
run("LIVE backbone evidence (NON-triggered, for comparison)", ((r['dataset'],EX[(r['dataset'],r['example_id'])],RAW[(r['dataset'],r['example_id'])],r['backbone_doc_ids'],r['question']) for r in rows if not r['triggered']))
# historical 302
ctrl=[json.loads(l) for l in open(f'{ROOT}/reports/recover_controlled_mechanism_collection_v1/run_20260910_053040/control_rows.jsonl') if l.strip()]
need={(r['dataset'],r['example_id']) for r in ctrl}
EXH={}; RAWH={}
for ds,fn,idk in [('hotpotqa','hotpotqa_validation','id'),('2wiki','2wiki_validation','_id'),('musique','musique_validation','id')]:
    for e in load_benchmark(ds, f'{ROOT}/data/benchmarks/full_validation/{fn}.jsonl'):
        if (ds,e.example_id) in need: EXH[(ds,e.example_id)]=e
    for l in open(f'{ROOT}/data/benchmarks/full_validation/{fn}.jsonl'):
        r=json.loads(l); k=(ds,str(r[idk]))
        if k in need: RAWH[k]=r
def pid(v):
    try: return ast.literal_eval(v) if isinstance(v,str) else v
    except Exception: return json.loads(v)
run("HISTORICAL backbone evidence (302 triggers)", ((r['dataset'],EXH[(r['dataset'],r['example_id'])],RAWH[(r['dataset'],r['example_id'])],pid(r['selected_doc_ids']),r['question']) for r in ctrl if r['control']=='same_evidence_retry'))
run("HISTORICAL current_recover evidence (302 triggers)", ((r['dataset'],EXH[(r['dataset'],r['example_id'])],RAWH[(r['dataset'],r['example_id'])],pid(r['selected_doc_ids']),r['question']) for r in ctrl if r['control']=='current_recover'))
