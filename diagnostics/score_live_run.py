"""Post-prediction scoring of the completed conditional run (read-only; gold opened only after predictions exist)."""
import json, re, sys, collections
from collections import Counter
ROOT='/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER'
RUN=f'{ROOT}/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl'
sys.path.insert(0, f'{ROOT}/RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL')
from common import stratified_bootstrap_delta, is_not_found

# Verbatim copy of cessa_phase1/evaluation/metrics_answer.py (official scorer) to avoid heavy imports.
def normalize_answer(text):
    text = str(text).lower().strip()
    text = re.sub(r'\b(a|an|the)\b', ' ', text)
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()
def exact_match(p, g): return 1.0 if normalize_answer(p)==normalize_answer(g) else 0.0
def token_f1(p, g):
    pt=normalize_answer(p).split(); gt=normalize_answer(g).split()
    if not pt and not gt: return 1.0
    if not pt or not gt: return 0.0
    c=Counter(pt)&Counter(gt); n=sum(c.values())
    if n==0: return 0.0
    pr=n/len(pt); rc=n/len(gt); return 2*pr*rc/(pr+rc)
try:
    from cessa_phase1.evaluation import metrics_answer as off
    assert all(off.normalize_answer(s)==normalize_answer(s) for s in ["The Quick, brown fox!","NOT_FOUND","Małgorzata Braunek"])
    print("OFFICIAL_SCORER_IMPORT=OK (verbatim copy verified equal)")
except Exception as e:
    print("OFFICIAL_SCORER_IMPORT=SKIPPED (using verbatim copy):", type(e).__name__, str(e)[:120])

def golds(ds):
    path={'hotpotqa':'hotpotqa_dev','2wiki':'2wiki_dev','musique':'musique_dev'}[ds]
    out={}
    for l in open(f'{ROOT}/data/benchmarks/official/{path}.jsonl'):
        if not l.strip(): continue
        r=json.loads(l); qid=str(r.get('id') or r.get('_id'))
        refs=[str(r['answer'])]+[str(a) for a in (r.get('answer_aliases') or [])]
        out[qid]=refs
    return out
GOLD={d:golds(d) for d in ['hotpotqa','2wiki','musique']}
def score(pred, refs):
    return max(exact_match(pred,g) for g in refs), max(token_f1(pred,g) for g in refs)

rows=[json.loads(l) for l in open(RUN) if l.strip()]
per={}; bb_f1={}; fin_f1={}; bb_em={}; fin_em={}
rescues=[]
for r in rows:
    d=r['dataset']; k=(d,r['example_id']); refs=GOLD[d][r['example_id']]
    bem,bf1=score(r['backbone_answer'],refs); fem,ff1=score(r['final_answer'],refs)
    bb_f1[k]=bf1; fin_f1[k]=ff1; bb_em[k]=bem; fin_em[k]=fem
    s=per.setdefault(d,collections.defaultdict(float))
    s['n']+=1; s['bb_em']+=bem; s['bb_f1']+=bf1; s['fin_em']+=fem; s['fin_f1']+=ff1
    s['triggered']+=r['triggered']; s['final_NF']+=is_not_found(r['final_answer'])
    s['bb_retr']+=r['backbone_retrieval_calls']; s['rec_retr']+=r['recovery_retrieval_calls']
    s['bb_gen']+=r['backbone_generation_calls']; s['rec_gen']+=r['recovery_generation_calls']
    s['bb_lat']+=r['backbone_latency_ms']; s['rec_lat']+=r['recovery_latency_ms']
    if r['triggered'] and not is_not_found(r['recovery_answer']):
        cat='exact' if fem==1 else ('partial' if ff1>0 else 'zero')
        s['rescue_'+cat]+=1
        rescues.append(dict(dataset=d,id=r['example_id'],q=r['question'][:90],recovery=r['recovery_answer'],gold=refs[0],em=fem,f1=round(ff1,3),retr=r['recovery_retrieval_calls'],gen=r['recovery_generation_calls'],lat_s=round(r['recovery_latency_ms']/1000,1)))
    # the routing contract guarantees this, verify anyway
    if not r['triggered']: assert r['final_answer']==r['backbone_answer']
    if r['triggered']: assert is_not_found(r['backbone_answer'])
    if r['triggered'] and is_not_found(r['recovery_answer']): assert is_not_found(r['final_answer'])

print("\n=== PER-DATASET (official scorer; MuSiQue uses max over answer+aliases) ===")
print(f"{'dataset':9} {'n':>4} {'bb_EM':>7} {'fin_EM':>7} {'bb_F1':>7} {'fin_F1':>7} {'dF1':>7} {'trig':>5} {'finNF':>6} {'resc_ex':>8} {'resc_pa':>8} {'resc_0':>7}")
macro=collections.defaultdict(float)
for d,s in per.items():
    n=s['n']
    vals=dict(bb_em=s['bb_em']/n,fin_em=s['fin_em']/n,bb_f1=s['bb_f1']/n,fin_f1=s['fin_f1']/n)
    for kk,v in vals.items(): macro[kk]+=v/len(per)
    print(f"{d:9} {int(n):4d} {vals['bb_em']:7.4f} {vals['fin_em']:7.4f} {vals['bb_f1']:7.4f} {vals['fin_f1']:7.4f} {vals['fin_f1']-vals['bb_f1']:+7.4f} {int(s['triggered']):5d} {int(s['final_NF']):6d} {int(s['rescue_exact']):8d} {int(s['rescue_partial']):8d} {int(s['rescue_zero']):7d}")
print(f"{'MACRO':9} {len(rows):4d} {macro['bb_em']:7.4f} {macro['fin_em']:7.4f} {macro['bb_f1']:7.4f} {macro['fin_f1']:7.4f} {macro['fin_f1']-macro['bb_f1']:+7.4f}")

boot=stratified_bootstrap_delta(bb_f1,fin_f1,replicates=20000,seed=20260910)
print("\n=== PAIRED STRATIFIED BOOTSTRAP (final - backbone, macro F1) ===")
print(json.dumps({k:boot[k] for k in ['n','delta_right_minus_left','ci95','replicates','seed']}))
boot_em=stratified_bootstrap_delta(bb_em,fin_em,replicates=20000,seed=20260910)
print("EM delta:", round(boot_em['delta_right_minus_left'],4), "ci95:", [round(x,4) for x in boot_em['ci95']])

print("\n=== COST ===")
T=sum(s['triggered'] for s in per.values()); N=len(rows)
tot_bb_retr=sum(s['bb_retr'] for s in per.values()); tot_rec_retr=sum(s['rec_retr'] for s in per.values())
tot_bb_gen=sum(s['bb_gen'] for s in per.values()); tot_rec_gen=sum(s['rec_gen'] for s in per.values())
tot_bb_lat=sum(s['bb_lat'] for s in per.values()); tot_rec_lat=sum(s['rec_lat'] for s in per.values())
print(f"trigger rate p_NF = {T}/{N} = {T/N:.4f}")
print(f"backbone: retrieval calls/question = {tot_bb_retr/N:.2f}, generation calls/question = {tot_bb_gen/N:.2f}, latency/question = {tot_bb_lat/N/1000:.1f}s")
print(f"recovery (per trigger): retrieval calls = {tot_rec_retr/T:.1f}, generation calls = {tot_rec_gen/T:.2f}, latency = {tot_rec_lat/T/1000:.1f}s")
print(f"conditional expected extra per question: retrieval = {tot_rec_retr/N:.1f} calls, latency = {tot_rec_lat/N/1000:.1f}s  (always-on would be ~{tot_rec_retr/T:.1f} calls/question)")
print(f"total wall time in rows: backbone {tot_bb_lat/3600000:.2f}h + recovery {tot_rec_lat/3600000:.2f}h = {(tot_bb_lat+tot_rec_lat)/3600000:.2f}h")
lat=[r['recovery_latency_ms']/1000 for r in rows if r['triggered']]; lat.sort()
print(f"recovery latency p50={lat[len(lat)//2]:.1f}s p95={lat[int(0.95*(len(lat)-1))]:.1f}s max={lat[-1]:.1f}s")
rc=[r['recovery_retrieval_calls'] for r in rows if r['triggered']]; rc.sort()
print(f"recovery retrieval calls p50={rc[len(rc)//2]} p95={rc[int(0.95*(len(rc)-1))]} max={rc[-1]}")

print("\n=== THE 16 RECOVERY ANSWERS (non-NOT_FOUND) vs GOLD ===")
for x in rescues: print(json.dumps(x,ensure_ascii=False))
json.dump(dict(per={d:dict(s) for d,s in per.items()},macro=dict(macro),bootstrap_f1=boot,bootstrap_em=boot_em,rescues=rescues),open('./live_run_scores.json','w'),indent=1,ensure_ascii=False)
