import sys,json
from statistics import fmean
sys.path.insert(0,"/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/addexp_v1_oct28/code")
import score_addexp as S
from score_addexp import jl,gold,S5_FILES,DS
V="/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1"; C="/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/addexp_v1_oct28"
g=gold(list(S5_FILES.items()))
def load(bbp,rp,arm):
    b={(x["dataset"],x["example_id"]):x for x in jl(bbp)}; r={(x["dataset"],x["example_id"]):x for x in jl(rp)}
    return b,{k:(r[k]["arms"][arm]["answer"] if x["trigger"] else x["answer"]) for k,x in b.items()},r
ob,oa,orp=load(f"{V}/FULL_V2/e4/ours_backbone/backbone.jsonl",f"{V}/FULL_V2/e4/ours_ler/repair.jsonl","LER_k2")
nb,na,nrp=load(f"{C}/runs/study3/exec1/ler_backbone/backbone.jsonl",f"{C}/runs/study3/exec1/ler_repair/repair.jsonl","LER_k2")
def sc(a): 
    d={}
    for k,v in a.items(): d.setdefault(k[0],[]).append(g.score(k,v,"project")[1])
    return fmean(fmean(x) for x in d.values()),{k:round(fmean(x),4) for k,x in d.items()}
print("archived",sc(oa)); print("fresh",sc(na)); print("archived backbone",sc({k:x["answer"] for k,x in ob.items()})); print("fresh backbone",sc({k:x["answer"] for k,x in nb.items()}))
print("keys same",set(oa)==set(na),"triggers old/new",sum(x["trigger"] for x in ob.values()),sum(x["trigger"] for x in nb.values()),"both",sum(ob[k]["trigger"] and nb[k]["trigger"] for k in ob))
print("e0 same",sum(ob[k]["e0"]==nb[k]["e0"] for k in ob),"backbone answer same",sum(ob[k]["answer"]==nb[k]["answer"] for k in ob),"final same",sum(oa[k]==na[k] for k in oa))
both=[k for k in ob if ob[k]["trigger"] and nb[k]["trigger"]]
print("repair added same",sum(orp[k]["arms"]["LER_k2"]["added"]==nrp[k]["arms"]["LER_k2"]["added"] for k in both), "of",len(both), "repair ans same",sum(oa[k]==na[k] for k in both))
d=sorted(((g.score(k,na[k],"project")[1]-g.score(k,oa[k],"project")[1]),k[0]) for k in oa if oa[k]!=na[k])
print("changed n",len(d),"sum delta F1",round(sum(x for x,_ in d),3),"up",sum(x>0 for x,_ in d),"down",sum(x<0 for x,_ in d))
for p in ("ours_backbone","ours_ler"):
    m=json.load(open(f"{V}/FULL_V2/e4/{p}/run_manifest.json")); print(p,m.get("started"),m.get("model_digest"),{k:m["config"].get(k) for k in ("num_ctx","reader_clip","K","doc_order","select") if k in m["config"]},{k[-22:]:v[:8] for k,v in m["code"].items() if "reader" in k or "v2_common" in k or "runner" in k or "answer_agent" in k})
m=json.load(open(f"{C}/runs/study3/exec1/ler_backbone/run_manifest.json")); print("fresh",m.get("started"),m.get("model_digest"),{k[-22:]:v[:8] for k,v in m["code"].items() if "reader" in k or "v2_common" in k or "runner" in k or "answer_agent" in k})
