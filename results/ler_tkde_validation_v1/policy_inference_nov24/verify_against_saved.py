#!/usr/bin/env python3
"""Check that a ler_infer.py run reproduces the published pipeline (saved AV2_AV3 records of the same cohort).

Per question: (1) cross-encoder order = saved backbone ranking; (2) E0 = saved e0; (3) first FIRST_TOP4 prompt = saved
first backbone prompt (SHA-256); (4) FIRST_TOP4 answer = saved backbone answer. Saved abstentions also: (5) LER_ADD2
added passages = saved LER_MATCHED added; (6) first LER_ADD2 repair prompt = saved first LER_MATCHED prompt;
(7) LER_ADD2 answer = saved LER answer; (8) FIRST_POOL passages = saved full CE order. Prompts and passage choices must
match; answers may differ between server sessions even with identical prompts (documented cross-session drift).

    /home/jovyan/anaconda3/envs/care/bin/python -I verify_against_saved.py <run folder> --cohort 101
"""
import argparse
import json
from pathlib import Path

R = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1")
ap = argparse.ArgumentParser(); ap.add_argument("run", type=Path); ap.add_argument("--cohort", required=True)
a = ap.parse_args()
rows = [r for r in map(json.loads, open(a.run / "results.jsonl", encoding="utf-8"))
        if r["dataset"] != "custom" and r.get("cohort", a.cohort) == a.cohort]      # other cohorts / custom questions skipped
mine = {}
for x in map(json.loads, open(a.run / "requests.jsonl", encoding="utf-8")):
    mine.setdefault((tuple(x["key"]), x["role"]), []).append(x["prompt_sha256"])
keys = {(r["dataset"], r["example_id"]) for r in rows}
S = R / f"AV2_AV3/cohort{a.cohort}"
bb = {(b["dataset"], b["example_id"]): b for b in map(json.loads, open(S / "backbone.jsonl")) if (b["dataset"], b["example_id"]) in keys}
rp = {(r["dataset"], r["example_id"]): r for r in map(json.loads, open(S / "repair.jsonl")) if (r["dataset"], r["example_id"]) in keys}
saved = {}
for x in map(json.loads, open(S / "requests.jsonl", encoding="utf-8")):
    k = tuple(x["key"])
    if k in keys and x["role"] in ("backbone", "LER_MATCHED"):
        saved.setdefault((k, x["role"]), []).append(x["prompt_sha256"])
n_ok = n_all = 0; strict_fail = 0
for r in rows:
    k = (r["dataset"], r["example_id"]); b = bb[k]; P = r["policies"]; res = []
    def chk(name, ok, strict=True):
        global n_ok, n_all, strict_fail
        n_all += 1; n_ok += ok; strict_fail += (strict and not ok); res.append(f"{name}={'OK' if ok else 'DIFF'}")
    chk("ce_order", [x["pid"] for x in r["ranking"]] == [x["pid"] for x in b["ranking"]])
    if "FIRST_TOP4" in P:
        chk("e0", [x["pid"] for x in P["FIRST_TOP4"]["evidence"]] == b["e0"])
        chk("first_prompt", mine.get((k, "FIRST_TOP4"), [])[:1] == saved.get((k, "backbone"), [])[:1])   # [] = answered without a model call
        chk("first_answer", P["FIRST_TOP4"]["answer"] == b["answer"], strict=False)
    if "FIRST_POOL" in P:
        chk("pool_order", [x["pid"] for x in P["FIRST_POOL"]["evidence"]] == [x["pid"] for x in b["ranking"]])
    if b["trigger"] and "LER_ADD2" in P and P["LER_ADD2"]["repaired"]:
        s = rp[k]["arms"]["LER_MATCHED"]
        chk("ler_added", [x["pid"] for x in P["LER_ADD2"]["repair"]["added"]] == s["added"])
        role = "LER_ADD2_repair"
        chk("ler_prompt", mine[(k, role)][0] == saved[(k, "LER_MATCHED")][0])
        chk("ler_answer", P["LER_ADD2"]["answer"] == s["answer"], strict=False)
    print(f"{k[0]:<8} {k[1]:<40} saved_trigger={b['trigger']!s:<5} " + " ".join(res))
print(f"\n{n_ok}/{n_all} checks equal; {strict_fail} strict (prompt/passage) differences")
raise SystemExit(1 if strict_fail else 0)
