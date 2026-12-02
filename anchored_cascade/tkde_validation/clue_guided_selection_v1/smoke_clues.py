#!/usr/bin/env python3
"""Clue-guided selection smoke test (dev only, no reader, no Ollama).
Plan: RECOVER/reports/ler_tkde_validation_v1/clue_guided_selection_v1/smoke/SMOKE_PLAN.md (written before running)."""
from __future__ import annotations
import hashlib, json, random, re, sys, time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent; ROOT = TV.parent.parent
for p in (str(TV), str(TV.parent), str(ROOT)):
    if p not in sys.path: sys.path.insert(0, p)
import torch                                                             # noqa: E402
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer           # noqa: E402
from v2_common import closed_pool_passages, ce_rank, ler_select         # noqa: E402
from score_v2 import GoldV2                                              # noqa: E402
from cessa_phase1.evaluation.benchmark_loader import load_benchmark     # noqa: E402
from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker  # noqa: E402
from cessa_phase1.retrieval.learned_support_unit_extractor import make_input as array_prompt, parse_model_output  # noqa: E402

OUT = ROOT / "reports/ler_tkde_validation_v1/clue_guided_selection_v1/smoke"
MANIFEST = ROOT.parent / "LER/results/trigger_manifest_seed43_44.jsonl"
FILES = {ds: ROOT / f"data/benchmarks/full_validation/{ds}_validation.jsonl" for ds in ("hotpotqa", "2wiki", "musique")}
SU = ROOT / "data/learned_su/teacher_audit/qwen3_30b_train1000_v3_split"
V3 = ROOT / "models/recover_su_flan_t5_large_qwen30b_train1000_v3"
BASE = ROOT / "models/hf/google_flan_t5_large"
RERANKER = ROOT / "models/hf/bge-reranker-v2-m3-complete"
SAMPLE = {"musique": 8, "2wiki": 6, "hotpotqa": 6}; SEED = 20261127
HOP_ROLES = ("relation_step", "bridge_requirement")
NULLS = {"", "unanswerable", "unknown", "none", "no answer", "not mentioned", "not given", "n a"}
PASSAGE_CHARS = 1500


def norm(s) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", str(s).lower()).split())


def contains(a, b) -> bool:
    """Token-boundary containment either way, both at least 3 characters after normalization."""
    na, nb = norm(a), norm(b)
    return len(na) >= 3 and len(nb) >= 3 and (f" {na} " in f" {nb} " or f" {nb} " in f" {na} ")


def title_eq(title, clue) -> bool:
    t = norm(title); t2 = norm(re.sub(r"\s*\([^)]*\)\s*$", "", str(title))); c = norm(clue)
    return len(c) >= 3 and c in (t, t2)


def gen_batch(tok, model, prompts, max_new, beams=1, bs=16):
    """Greedy (or beam) generation; returns [(text, confidence = exp(mean token log-prob), truncated_input)]."""
    out = []
    for i in range(0, len(prompts), bs):
        chunk = prompts[i:i + bs]
        full = [len(tok(p).input_ids) for p in chunk]
        enc = tok(chunk, return_tensors="pt", padding=True, truncation=True, max_length=512).to(model.device)
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=max_new, num_beams=beams, do_sample=False,
                               output_scores=True, return_dict_in_generate=True)
        seqs = g.sequences
        if beams == 1:
            lp = torch.stack([torch.log_softmax(s.float(), -1) for s in g.scores], 1)       # B x T x V
            tokp = lp.gather(2, seqs[:, 1:1 + lp.shape[1]].unsqueeze(-1)).squeeze(-1)     # B x T
        for j in range(len(chunk)):
            text = tok.decode(seqs[j], skip_special_tokens=True).strip()
            conf = None
            if beams == 1:
                ids = seqs[j, 1:1 + tokp.shape[1]].tolist(); n = len(ids)
                if 1 in ids: n = ids.index(1) + 1                                          # include EOS
                conf = float(torch.exp(tokp[j, :n].mean())) if n else 0.0
            out.append((text, conf, full[j] > 512))
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t_start = time.time()
    trig = [json.loads(l) for l in MANIFEST.open()]
    need = {(r["dataset"], str(r["example_id"])) for r in trig}
    raw = {}
    for ds, f in FILES.items():
        for l in f.open(encoding="utf-8"):
            r = json.loads(l); k = (ds, str(r.get("_id") or r.get("id")))
            if k in need: raw[k] = r
    ex = {}
    for ds, f in FILES.items():
        for e in load_benchmark(ds, f, limit=None, seed=42, shuffle=False):
            k = (ds, str(e.example_id))
            if k in need: ex[k] = e
    gold = GoldV2([(ds, f) for ds, f in FILES.items()])
    su_ids, su_q = set(), set()
    for f in ("all_train_su.jsonl", "all_dev_su.jsonl"):
        for l in (SU / f).open():
            r = json.loads(l); su_ids.add(str(r["id"])); su_q.add(norm(r["question"]))
    overlap = sorted(k for k in need if k[1] in su_ids or (k in raw and norm(raw[k]["question"]) in su_q))

    reranker = ManualCrossEncoderReranker(model_name=str(RERANKER), device="cuda", batch_size=8)
    elig = {ds: [] for ds in SAMPLE}; n_missing_pool = 0; pools = {}
    for k in sorted(need):
        if k not in ex or k in overlap: continue
        pool = closed_pool_passages(k[0], ex[k]); ids = {p.pid for p in pool}
        groups = gold.groups.get(k, [])
        if not groups or any(not (g & ids) for g in groups): n_missing_pool += 1; continue
        e0 = [p for p, _ in ce_rank(reranker, str(ex[k].question), pool, 8)[:4]]
        e0i = {p.pid for p in e0}
        miss = [g for g in groups if not (g & e0i)]
        pools[k] = (pool, e0, miss)
        if miss: elig[k[0]].append(k)
    rng = random.Random(SEED); sample = []
    for ds in ("musique", "2wiki", "hotpotqa"):
        sample += rng.sample(sorted(elig[ds]), SAMPLE[ds])

    tok3 = AutoTokenizer.from_pretrained(str(V3)); m3 = AutoModelForSeq2SeqLM.from_pretrained(str(V3)).to("cuda").eval()
    tokb = AutoTokenizer.from_pretrained(str(BASE)); mb = AutoModelForSeq2SeqLM.from_pretrained(str(BASE)).to("cuda").eval()
    row0 = json.loads((SU / "all_dev_su.jsonl").open().readline())
    head = row0["input_text"].split("Question:")[0]
    train_prompt = lambda q: f"{head}Question: {q}\nJSON object:"
    assert train_prompt(row0["question"]) == row0["input_text"], "training prompt not reproduced"

    rows = []
    for k in sample:
        ds, qid = k; q = str(ex[k].question); r = raw[k]; pool, e0, miss = pools[k]
        pid2p = {p.pid: p for p in pool}
        # gold bridge entities (scoring only)
        if ds == "musique":
            bridges = [d["answer"] for d in r["question_decomposition"][:-1]]; n_gold_steps = len(r["question_decomposition"])
        elif ds == "2wiki":
            ev = r["evidences"]; ev = json.loads(ev) if isinstance(ev, str) else ev
            ents = {x for t in ev for x in (t[0], t[2])}
            bridges = sorted(x for x in ents if not contains(x, q) and not contains(x, r["answer"])); n_gold_steps = len(ev)
        else:
            sf = r["supporting_facts"]; titles = sf["title"] if isinstance(sf, dict) else [x[0] for x in sf]
            bridges = sorted({t for t in titles if not contains(t, q)}); n_gold_steps = None
        missing_titles = sorted({pid2p[p].title for g in miss for p in g})
        # 1. decomposition, both prompts
        t0 = time.perf_counter(); (txt_o, _, tr_o), = gen_batch(tok3, m3, [train_prompt(q)], 384, beams=4); t_dec = time.perf_counter() - t0
        units_o, mode_o = parse_model_output(txt_o)
        (txt_a, _, _), = gen_batch(tok3, m3, [array_prompt(q)], 384, beams=4)
        units_a, mode_a = parse_model_output(txt_a)
        hops = [u for u in units_o if u.get("role") in HOP_ROLES] or [{"role": "question", "query": q, "text": q}]
        units_name_bridge = [b for b in bridges if any(contains(b, f"{u.get('query', '')} {u.get('text', '')}") for u in units_o)]
        # 2. clue extraction, two prompt variants
        def sub(h):
            s = re.sub(r"^the\s+", "", str(h["query"]).strip(), flags=re.I)
            return s if s.endswith("?") else f"What is the {s}?"
        P = lambda p: f"{p.title}: {p.text[:PASSAGE_CHARS]}"
        prompts, meta = [], []
        for v in ("A", "B"):
            for h in hops:
                for p in e0:
                    if v == "A":
                        pr = ("Read the passage and answer the question. If the passage does not contain the answer, reply \"unanswerable\".\n\n"
                              f"Passage: {P(p)}\n\nQuestion: {sub(h) if h['role'] != 'question' else q}\n\nAnswer:")
                    else:
                        pr = ("Read the passage and answer the sub-question. If the passage does not contain the answer, reply \"unanswerable\".\n\n"
                              f"Passage: {P(p)}\n\nMain question: {q}\nSub-question: {sub(h) if h['role'] != 'question' else q}\n\nAnswer:")
                    prompts.append(pr); meta.append((v, h["query"], p.pid))
        t0 = time.perf_counter(); res = gen_batch(tokb, mb, prompts, 24); t_qa = time.perf_counter() - t0
        clues = {"A": [], "B": []}; trunc = 0
        for (v, hq, pid), (a, c, tr) in zip(meta, res):
            trunc += tr
            if norm(a) in NULLS or norm(a).startswith("unanswerable"): continue
            clues[v].append({"hop": hq, "passage": pid2p[pid].title, "clue": a, "conf": round(c, 4)})
        # 3/4. scoring vs gold, and ranking illustration
        e0i = {p.pid for p in e0}; cand = [p for p in pool if p.pid not in e0i]
        miss_pids = {p for g in miss for p in g}
        ler = ler_select(reranker, q, e0, pool, k=2, batch_size=16); ler_order = [x["pid"] for x in ler["ranking"]]
        def ranks(order): return sorted(min(order.index(p) + 1 for p in g if p in order) for g in miss)
        def full2(order): return all(g & (e0i | set(order[:2])) for g in miss)
        per_v = {}
        t0 = time.perf_counter()
        for v in ("A", "B"):
            cl = {}
            for c in clues[v]:
                kk = (c["hop"], norm(c["clue"]))
                if kk not in cl or c["conf"] > cl[kk]["conf"]: cl[kk] = c
            cl = list(cl.values())
            directed = {p.pid for p in cand if any(title_eq(p.title, c["clue"]) for c in cl)}
            best = {p.pid: float("-inf") for p in cand}
            for c in cl:
                sc = reranker.score(f"{q}\nNeed: {c['hop']} Known: {c['clue']}", [p.item for p in cand]) if cand else []
                for p, s in zip(cand, sc): best[p.pid] = max(best[p.pid], float(s))
            if cl:
                order = [p.pid for p in sorted(cand, key=lambda p: (0 if p.pid in directed else 1, -best[p.pid], p.pool_index))]
            else:
                order = ler_order
            per_v[v] = {"n_clues": len(cl), "clues": sorted(cl, key=lambda c: -c["conf"])[:8],
                        "bridge_hit": any(contains(b, c["clue"]) for b in bridges for c in cl),
                        "missing_title_hit": any(contains(t, c["clue"]) for t in missing_titles for c in cl),
                        "directed_right": len(directed & miss_pids), "directed_wrong": len(directed - miss_pids),
                        "miss_ranks": ranks(order), "full_support_k2": full2(order)}
        t_rank = time.perf_counter() - t0
        rows.append({"dataset": ds, "example_id": qid, "question": q, "gold_answer": r["answer"], "gold_bridges": bridges,
                     "gold_steps": n_gold_steps, "missing_titles": missing_titles, "e0_titles": [p.title for p in e0],
                     "pool_size": len(pool), "decomp_object_raw": txt_o, "decomp_object_parse": mode_o, "units": units_o,
                     "decomp_array_raw": txt_a, "decomp_array_parse": mode_a, "n_units_array": len(units_a),
                     "hops": [h["query"] for h in hops], "units_name_gold_bridge": units_name_bridge,
                     "qa_prompts": len(prompts), "qa_truncated": trunc, "ler_miss_ranks": ranks(ler_order),
                     "ler_full_support_k2": full2(ler_order), "variants": per_v,
                     "time_s": {"decompose": round(t_dec, 3), "clue_qa": round(t_qa, 3), "clue_rank_ce": round(t_rank, 3)}})
        print(f"{ds} {qid} hops={len(hops)} A={per_v['A']['n_clues']}/{per_v['A']['bridge_hit']} B={per_v['B']['n_clues']}/{per_v['B']['bridge_hit']}", flush=True)

    with (OUT / "smoke_rows.jsonl").open("w", encoding="utf-8") as h:
        for r in rows: h.write(json.dumps(r, ensure_ascii=False) + "\n")
    n = len(rows); f = lambda x: f"{x}/{n}"
    S = {"n": n, "eligible": {ds: len(v) for ds, v in elig.items()}, "excluded_su_overlap": len(overlap),
         "excluded_gold_not_in_pool": n_missing_pool,
         "parse_ok_object_prompt": sum(r["decomp_object_parse"] not in ("failed", "empty", None) and bool(r["units"]) for r in rows),
         "parse_ok_array_prompt": sum(r["n_units_array"] > 0 for r in rows),
         "units_name_gold_bridge": sum(bool(r["units_name_gold_bridge"]) for r in rows),
         "qa_truncated_prompts": sum(r["qa_truncated"] for r in rows),
         "ler_full_support_k2": sum(r["ler_full_support_k2"] for r in rows),
         "gpu_peak_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2), "wall_s": round(time.time() - t_start, 1),
         "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         "parse_modes_object": dict(Counter(r["decomp_object_parse"] for r in rows)),
         "parse_modes_array": dict(Counter(r["decomp_array_parse"] for r in rows))}
    for v in ("A", "B"):
        S[f"V{v}"] = {"with_clue": sum(r["variants"][v]["n_clues"] > 0 for r in rows),
                      "bridge_hit": sum(r["variants"][v]["bridge_hit"] for r in rows),
                      "missing_title_hit": sum(r["variants"][v]["missing_title_hit"] for r in rows),
                      "bridge_or_title_hit": sum(r["variants"][v]["bridge_hit"] or r["variants"][v]["missing_title_hit"] for r in rows),
                      "directed_right_q": sum(r["variants"][v]["directed_right"] > 0 for r in rows),
                      "directed_wrong_total": sum(r["variants"][v]["directed_wrong"] for r in rows),
                      "full_support_k2": sum(r["variants"][v]["full_support_k2"] for r in rows)}
    S["time_mean_s"] = {k: round(sum(r["time_s"][k] for r in rows) / n, 3) for k in ("decompose", "clue_qa", "clue_rank_ce")}
    (OUT / "smoke_summary.json").write_text(json.dumps(S, indent=1), encoding="utf-8")
    print(json.dumps(S, indent=1)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
