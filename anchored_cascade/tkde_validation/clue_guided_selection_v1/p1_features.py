#!/usr/bin/env python3
"""P1 feature step (GPU; dev only; no reader, no Ollama). Caches everything PA-LER needs so p1_evaluate.py can run every
arm and parameter setting on CPU with the same pa_core code the live system will use.
Plan: reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1/P1_PLAN.md (frozen sha 807b77c8...).
    python -B p1_features.py [--limit N]
"""
from __future__ import annotations
import argparse, hashlib, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent; ROOT = TV.parent.parent
for p in (str(HERE), str(TV), str(TV.parent), str(ROOT)):
    if p not in sys.path: sys.path.insert(0, p)
import torch                                                             # noqa: E402
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer           # noqa: E402
from v2_common import closed_pool_passages, ce_rank, ler_select, ler_query  # noqa: E402
from score_v2 import GoldV2                                              # noqa: E402
from cessa_phase1.evaluation.benchmark_loader import load_benchmark     # noqa: E402
from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker  # noqa: E402
from cessa_phase1.retrieval.learned_support_unit_extractor import parse_model_output  # noqa: E402
from pa_core import canon, clue_query, usable, norm                      # noqa: E402

OUT = ROOT / "reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1"
MANIFEST = ROOT.parent / "LER/results/trigger_manifest_seed43_44.jsonl"
FILES = {ds: ROOT / f"data/benchmarks/full_validation/{ds}_validation.jsonl" for ds in ("hotpotqa", "2wiki", "musique")}
SU = ROOT / "data/learned_su/teacher_audit/qwen3_30b_train1000_v3_split"
V3 = ROOT / "models/recover_su_flan_t5_large_qwen30b_train1000_v3"
BASE = ROOT / "models/hf/google_flan_t5_large"
RERANKER = ROOT / "models/hf/bge-reranker-v2-m3-complete"
HOP_ROLES = ("relation_step", "bridge_requirement"); MAX_HOPS = 3; PASSAGE_CHARS = 1500


def gen_batch(tok, model, prompts, max_new, beams=1, bs=16):
    """Generation; returns [(text, conf)] with conf = exp(mean token log-prob) for greedy (None for beams)."""
    out = []
    for i in range(0, len(prompts), bs):
        chunk = prompts[i:i + bs]
        enc = tok(chunk, return_tensors="pt", padding=True, truncation=True, max_length=512).to(model.device)
        with torch.no_grad():
            g = model.generate(**enc, max_new_tokens=max_new, num_beams=beams, do_sample=False,
                               output_scores=True, return_dict_in_generate=True)
        seqs = g.sequences
        if beams == 1:
            lp = torch.stack([torch.log_softmax(s.float(), -1) for s in g.scores], 1)
            tokp = lp.gather(2, seqs[:, 1:1 + lp.shape[1]].unsqueeze(-1)).squeeze(-1)
        for j in range(len(chunk)):
            text = tok.decode(seqs[j], skip_special_tokens=True).strip(); conf = None
            if beams == 1:
                ids = seqs[j, 1:1 + tokp.shape[1]].tolist(); n = ids.index(1) + 1 if 1 in ids else len(ids)
                conf = float(torch.exp(tokp[j, :n].mean())) if n else 0.0
            out.append((text, conf))
    return out


def sub_question(hop: str, question: str, is_question: bool) -> str:
    if is_question: return question
    import re
    s = re.sub(r"^the\s+", "", str(hop).strip(), flags=re.I)
    return s if s.endswith("?") else f"What is the {s}?"


def qa_prompt(title: str, text: str, subq: str) -> str:   # smoke variant V-A, unchanged
    return ("Read the passage and answer the question. If the passage does not contain the answer, reply \"unanswerable\".\n\n"
            f"Passage: {title}: {text[:PASSAGE_CHARS]}\n\nQuestion: {subq}\n\nAnswer:")


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); t_all = time.time()
    keys = sorted({(r["dataset"], str(r["example_id"])) for r in map(json.loads, MANIFEST.open())})
    ex = {}; keyset = set(keys)
    for ds, f in FILES.items():
        for e in load_benchmark(ds, f, limit=None, seed=42, shuffle=False):
            k = (ds, str(e.example_id))
            if k in keyset: ex[k] = e
    keys = [k for k in keys if k in ex]
    if a.limit: keys = keys[: a.limit]
    gold = GoldV2([(ds, f) for ds, f in FILES.items()])
    su_ids, su_q = set(), set()
    for f in ("all_train_su.jsonl", "all_dev_su.jsonl"):
        for l in (SU / f).open():
            r = json.loads(l); su_ids.add(str(r["id"])); su_q.add(norm(r["question"]))

    reranker = ManualCrossEncoderReranker(model_name=str(RERANKER), device="cuda", batch_size=8)
    tok3 = AutoTokenizer.from_pretrained(str(V3)); m3 = AutoModelForSeq2SeqLM.from_pretrained(str(V3)).to("cuda").eval()
    tokb = AutoTokenizer.from_pretrained(str(BASE)); mb = AutoModelForSeq2SeqLM.from_pretrained(str(BASE)).to("cuda").eval()
    row0 = json.loads((SU / "all_dev_su.jsonl").open().readline()); head = row0["input_text"].split("Question:")[0]
    train_prompt = lambda q: f"{head}Question: {q}\nJSON object:"
    assert train_prompt(row0["question"]) == row0["input_text"]

    # decomposition, batched across questions (online cost is the single-question smoke timing, 4.17 s)
    t0 = time.perf_counter()
    dec = gen_batch(tok3, m3, [train_prompt(str(ex[k].question)) for k in keys], 384, beams=4, bs=8)
    t_dec_total = time.perf_counter() - t0

    out_path = OUT / ("features.jsonl" if not a.limit else f"features_limit{a.limit}.jsonl")
    n_overlap = 0
    with out_path.open("w", encoding="utf-8") as h:
        for k, (raw, _) in zip(keys, dec):
            ds, qid = k; e = ex[k]; q = str(e.question)
            overlap = qid in su_ids or norm(q) in su_q; n_overlap += overlap
            pool = closed_pool_passages(ds, e); pid2p = {p.pid: p for p in pool}
            t0 = time.perf_counter(); rank0 = ce_rank(reranker, q, pool, 8); e0 = [p for p, _ in rank0[:4]]; t_e0 = time.perf_counter() - t0
            ler = ler_select(reranker, q, e0, pool, k=4, batch_size=16)
            cands = [p for p in pool if p.pid not in {x.pid for x in e0}]
            q0 = ler_query(q, e0); assert q0 == ler["query"]
            full_q = f"{q}\nAlready known: " + " ".join(f"{p.title}: {p.text}" for p in e0)
            ce_full = dict(zip([p.pid for p in cands], reranker.score(full_q, [p.item for p in cands]) if cands else []))
            units, mode = parse_model_output(raw)
            hops = [u["query"] for u in units if u.get("role") in HOP_ROLES][:MAX_HOPS]
            is_q = not hops; hops = hops or [q]
            prompts, meta = [], []
            for hi, hop in enumerate(hops):
                for p in pool:
                    prompts.append(qa_prompt(p.title, p.text, sub_question(hop, q, is_q))); meta.append((hi, p.pid))
            t0 = time.perf_counter(); res = gen_batch(tokb, mb, prompts, 24, bs=32); t_ext = time.perf_counter() - t0
            extract = {}
            for (hi, pid), (c, conf) in zip(meta, res): extract.setdefault(str(hi), {})[pid] = [c, round(conf, 6)]
            clues = sorted({canon(c) for (c, _) in res if usable(c, q)})
            t0 = time.perf_counter(); ce_clue = {}
            for c in clues:
                sc = reranker.score(clue_query(q0, c), [p.item for p in cands]) if cands else []
                ce_clue[c] = {p.pid: float(s) for p, s in zip(cands, sc)}
            t_cec = time.perf_counter() - t0
            row = {"dataset": ds, "example_id": qid, "question": q, "su_overlap": overlap,
                   "pool": [{"pid": p.pid, "title": p.title, "text": p.text, "pool_index": p.pool_index} for p in pool],
                   "e0": [p.pid for p in e0], "gold_groups": [sorted(g) for g in gold.groups.get(k, [])],
                   "q0": q0, "ler_ranking": ler["ranking"], "ce0": {r["pid"]: r["score"] for r in ler["ranking"]},
                   "ce_full": ce_full, "decomp_raw": raw, "decomp_mode": mode, "units": units, "hops": hops,
                   "hops_are_question": is_q, "extract": extract, "ce_clue": ce_clue,
                   "n_prompts": len(prompts), "n_clue_queries": len(clues), "n_cands": len(cands),
                   "time_s": {"e0_ce": t_e0, "ler_ce": ler["latency_s"], "extract_all": t_ext,
                              "extract_per_prompt": t_ext / max(1, len(prompts)), "clue_ce_all": t_cec,
                              "clue_ce_per_pair": t_cec / max(1, len(clues) * len(cands))}}
            h.write(json.dumps(row, ensure_ascii=False) + "\n"); h.flush()
            print(f"{ds} {qid} hops={len(hops)} clues={len(clues)} cands={len(cands)} ext={t_ext:.2f}s ce={t_cec:.2f}s", flush=True)
    meta = {"n": len(keys), "su_overlap": n_overlap, "decomp_batch_total_s": t_dec_total, "wall_s": time.time() - t_all,
            "gpu_peak_gb": torch.cuda.max_memory_allocated() / 2**30,
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "pa_core_sha256": hashlib.sha256((HERE / "pa_core.py").read_bytes()).hexdigest(),
            "plan_sha256": hashlib.sha256((OUT / "P1_PLAN.md").read_bytes()).hexdigest()}
    (out_path.with_suffix(".meta.json")).write_text(json.dumps(meta, indent=1)); print(json.dumps(meta, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
