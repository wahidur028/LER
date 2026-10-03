"""AV4: open-domain retrieval rerun with a passage-preserving corpus and fusion before truncation.

Corpus (per dataset, cohort-101 questions): every passage of every question; two passages are the same
corpus passage ONLY if title and text are byte-identical (cpid = <ds>:c:<sha256(title NUL text)[:16]>).
Distinct passages sharing a title stay distinct. pid_map_<ds>.json maps each question-local passage
(<ds>:<qid>:<i>) to its corpus passage, so passage-level gold carries over exactly.

Retrieval (documented project hybrid, restored): BM25 top-P and BGE-M3 dense top-P over passage TEXT (as
historically indexed); union; min-max normalise each score over the union (absent = 0, exactly
direct_and_rerank_baselines.run_direct_baseline 'hybrid'); fused = 0.5 dense + 0.5 sparse; pool = top-P by
(-fused, cpid). Fusion happens BEFORE truncation.
Then: cross-encoder over the pool -> E0 = top-4 -> historical AnswerAgent; on NOT_FOUND, LER-v2 (k=2) with the
same GroundedReader configuration as AV2. Gold is never read.

    python tkde_validation/opendomain_v2_runner.py --root . --pool-size 20 --out reports/ler_tkde_validation_v1/AV4/P20
"""
from __future__ import annotations
import argparse, copy, hashlib, json, platform, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import (METHOD_VERSION, Passage, Recorder, append_jsonl, ce_rank, is_nf, ler_select,  # noqa: E402
                       sha_file, sha_text, strict_verdict, summarize_requests)

DATASETS = ("hotpotqa", "2wiki", "musique")
FUSION_VERSION = "fusion-v2: project hybrid, alpha=0.5 min-max over union of sparse top-P and dense top-P, then top-P"


def cpid_of(ds, title, text):
    return f"{ds}:c:{hashlib.sha256((str(title) + chr(0) + str(text)).encode('utf-8')).hexdigest()[:16]}"


def build_corpus(ds, examples):
    """-> (corpus passages in first-seen order, {qid: [cpid per local index]}, stats)"""
    from cessa_phase1.schemas import EvidenceItem
    by_id, order, pid_map, merged = {}, [], {}, 0
    for e in examples:
        loc = []
        for i, d in enumerate(e.context_docs):
            c = cpid_of(ds, d.source_doc_id, d.text)
            if c not in by_id:
                item = copy.deepcopy(d); md = dict(item.metadata or {}); md["pid"] = c; item.metadata = md
                by_id[c] = Passage(c, str(d.source_doc_id), str(d.text), sha_text(d.text), len(order), item)
                order.append(c)
            else:
                merged += 1
            loc.append(c)
        pid_map[str(e.example_id)] = loc
    titles = {}
    for c in order: titles.setdefault(by_id[c].title, set()).add(c)
    stats = {"corpus_size": len(order), "local_passages": sum(len(v) for v in pid_map.values()),
             "merged_exact_duplicates": merged, "titles_with_multiple_distinct_passages": sum(1 for v in titles.values() if len(v) > 1)}
    return [by_id[c] for c in order], pid_map, stats


def fuse(sparse, dense, P, alpha=0.5):
    """sparse/dense: lists of (cpid, raw score). Returns pool [(cpid, fused, sn, dn)] of size <= P."""
    from cessa_phase1.evaluation.direct_and_rerank_baselines import _normalize
    keys = []
    for c, _ in list(sparse) + list(dense):
        if c not in keys: keys.append(c)
    sr, dr = dict(sparse), dict(dense)
    sn = _normalize([sr.get(k, 0.0) for k in keys]); dn = _normalize([dr.get(k, 0.0) for k in keys])
    fused = [(k, alpha * d + (1 - alpha) * s, s, d) for k, s, d in zip(keys, sn, dn)]
    fused.sort(key=lambda x: (-x[1], x[0]))
    return fused[:P]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pool-size", type=int, required=True); ap.add_argument("--cohort-seed", type=int, default=101)
    ap.add_argument("--limit-per-dataset", type=int, default=0)
    ap.add_argument("--ollama-model", default="gemma4:latest")
    ap.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    ap.add_argument("--ollama-base-url", default="http://localhost:11434"); ap.add_argument("--num-ctx", type=int, default=32768)
    ap.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    # bge-m3-safetensors-complete has no tokenizer files (every word became <unk>); tokfix = same weights +
    # the official BGE-M3 tokenizer. See reports/ler_tkde_validation_v1/AV4_invalid_missing_tokenizer/README.md
    ap.add_argument("--dense-model", default="models/hf/bge-m3-safetensors-tokfix")
    ap.add_argument("--m", type=int, default=4); ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--clip", type=int, default=1800); ap.add_argument("--alpha", type=float, default=0.5)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.config import PipelineConfig
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.llm.ollama_client import OllamaClient
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    from cessa_phase1.retrieval.hf_dense_retriever import HFDenseRetriever
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from cessa_phase1.schemas import EvidenceItem, QueryContext, SearchState
    from cessa_phase1.config import RuntimeConfig
    from reader import GroundedReader, question_options

    U = root / "reports/recover_untouched_test_v1"
    files = {ds: U / f"cohorts/seed{a.cohort_seed}/{ds}_test500_seed{a.cohort_seed}.jsonl" for ds in DATASETS}
    # guard 1: the dense tokenizer must be a real vocabulary, not the 5-token fallback
    from transformers import AutoTokenizer
    dtok = AutoTokenizer.from_pretrained(str(root / a.dense_model))
    if dtok.vocab_size < 1000:
        print(f"REFUSING: dense tokenizer vocabulary {dtok.vocab_size} (< 1000) in {a.dense_model}", file=sys.stderr); return 5
    dense_tok = {"vocab_size": dtok.vocab_size, "files": {f.name: sha_file(f) for f in sorted((root / a.dense_model).iterdir())
                 if f.name.startswith(("tokenizer", "sentencepiece", "special_tokens"))}}
    code = [HERE / "opendomain_v2_runner.py", HERE / "v2_common.py", HERE.parent / "reader.py",
            root / "cessa_phase1/agents/answer_agent.py", root / "cessa_phase1/retrieval/bm25_retriever.py",
            root / "cessa_phase1/retrieval/hf_dense_retriever.py", root / "cessa_phase1/evaluation/direct_and_rerank_baselines.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {ds: sha_file(f) for ds, f in files.items()}, "method_version": METHOD_VERSION, "fusion_version": FUSION_VERSION,
           "dense_tokenizer": dense_tok}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model); digest = rec.check_digest()
    rc = RuntimeConfig(); k1, b_ = getattr(rc, "bm25_k1", 1.5), getattr(rc, "bm25_b", 0.75)
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.av4_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "none", "bm25": {"k1": k1, "b": b_},
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))

    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device="cuda", batch_size=8)
    pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=a.m)
    bb_ex = HeuristicSupportUnitExtractor(verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
                                          max_constraint_phrases=pcfg.max_constraint_phrases, max_bridge_targets=pcfg.max_bridge_targets,
                                          question_content_words=pcfg.question_content_words)
    rp_ex = HeuristicSupportUnitExtractor(verbose=False)
    agent = AnswerAgent(verbose=False, use_ollama=True, model=a.ollama_model, base_url=a.ollama_base_url)
    reader = GroundedReader(OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=900), agent,
                            max_chars_per_doc=a.clip, max_docs=10 ** 6, verify=False, allow_retry=True)
    bb_path, rp_path, rq_path = out / "backbone.jsonl", out / "repair.jsonl", out / "requests.jsonl"
    done_bb = {(r["dataset"], r["example_id"]): r for r in map(json.loads, bb_path.open())} if bb_path.exists() else {}
    done_rp = {(r["dataset"], r["example_id"]) for r in map(json.loads, rp_path.open())} if rp_path.exists() else set()
    t_job = time.perf_counter(); corpus_stats = {}
    with rec:
        for ds in DATASETS:
            ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
            corpus, pid_map, st = build_corpus(ds, ex); corpus_stats[ds] = st
            (out / f"pid_map_{ds}.json").write_text(json.dumps(pid_map))
            with (out / f"corpus_{ds}.jsonl").open("w", encoding="utf-8") as h:
                for p in corpus: h.write(json.dumps({"cpid": p.pid, "title": p.title, "text": p.text, "sha": p.sha}, ensure_ascii=False) + "\n")
            byc = {p.pid: p for p in corpus}
            idx = [EvidenceItem(evidence_id=p.pid, text=p.text, source_doc_id=p.pid, metadata={"title": p.title}) for p in corpus]
            bm = BM25Retriever(idx, name="bm25", k1=k1, b=b_, verbose=False)
            dn = HFDenseRetriever(idx, model_name=str(root / a.dense_model), name="semantic", device="cuda",
                                  batch_size=64, normalize_embeddings=True, max_length=512, verbose=False)
            probe = [float(h.score_semantic) for h in dn.search(str(ex[0].question), top_k=a.pool_size)]
            if len({round(s, 4) for s in probe}) < max(3, a.pool_size // 4) or max(probe) - min(probe) < 0.01:
                print(f"REFUSING: degenerate dense scores for {ds}: {probe[:5]}", file=sys.stderr); return 5
            if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
            for e in ex:
                key = (ds, str(e.example_id)); q = str(e.question)
                if key in done_bb: b = done_bb[key]
                else:
                    t0 = time.perf_counter()
                    sp = [(h.source_doc_id, float(h.score_sparse)) for h in bm.search(q, top_k=a.pool_size)]
                    de = [(h.source_doc_id, float(h.score_semantic)) for h in dn.search(q, top_k=a.pool_size)]
                    fused = fuse(sp, de, a.pool_size, a.alpha); t_ret = time.perf_counter() - t0
                    pool = [Passage(c, byc[c].title, byc[c].text, byc[c].sha, i, byc[c].item) for i, (c, *_r) in enumerate(fused)]
                    t0 = time.perf_counter(); ranking = ce_rank(reranker, q, pool, 8); ce_s = time.perf_counter() - t0
                    e0 = [p for p, _ in ranking[: a.m]]
                    units, gist, sig = bb_ex.extract(q)
                    ctx = QueryContext(query_id=str(e.example_id), question=q, support_units=units, query_gist=gist, query_signature=sig)
                    mk = rec.mark(); res = agent.answer(ctx, SearchState(selected=[p.item for p in e0])); reqs = rec.since(mk)
                    for r in reqs: r["role"] = "backbone"; r["key"] = list(key); append_jsonl(rq_path, r)
                    ans = str(getattr(res, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                    sset, dset = {c for c, _ in sp}, {c for c, _ in de}
                    b = {"dataset": ds, "example_id": str(e.example_id), "question": q, "pool_size_P": a.pool_size,
                         "sparse": sp, "dense": de, "fused": [{"cpid": c, "fused": f, "sn": s, "dn": d} for c, f, s, d in fused],
                         "pool": [p.ref() for p in pool], "pool_from": {"both": sum(1 for p in pool if p.pid in sset and p.pid in dset),
                         "sparse_only": sum(1 for p in pool if p.pid in sset and p.pid not in dset),
                         "dense_only": sum(1 for p in pool if p.pid in dset and p.pid not in sset)},
                         "ranking": [{"pid": p.pid, "score": s} for p, s in ranking], "e0": [p.pid for p in e0],
                         "answer": ans, "trigger": is_nf(ans), "signature": {k_: sig.get(k_) for k_ in ("answer_type", "question_family")},
                         "cost": {"retrieval_calls": 2, "retrieval_s": t_ret, "ce_pairs": len(pool), "ce_s": ce_s, **summarize_requests(reqs)}}
                    append_jsonl(bb_path, b); done_bb[key] = b
                if not b["trigger"] or key in done_rp: continue
                pool = [Passage(r_["pid"], byc[r_["pid"]].title, byc[r_["pid"]].text, byc[r_["pid"]].sha, r_["pool_index"], byc[r_["pid"]].item) for r_ in b["pool"]]
                e0 = [next(p for p in pool if p.pid == x) for x in b["e0"]]
                units, gist, sig = rp_ex.extract(q)
                t0 = time.perf_counter(); sel = ler_select(reranker, q, e0, pool, a.k, 220, 16)
                ev = list(e0) + sel["added"]
                mk = rec.mark(); r = reader.read(q, [p.item for p in ev], answer_type=sig.get("answer_type", "fact"),
                                                  family=sig.get("question_family", "unknown")); reqs = rec.since(mk)
                for qq in reqs: qq["role"] = "LER_MATCHED"; qq["key"] = list(key); append_jsonl(rq_path, qq)
                append_jsonl(rp_path, {"dataset": ds, "example_id": str(e.example_id), "e0": b["e0"], "arms": {"LER_MATCHED": {
                    "added": [p.pid for p in sel["added"]], "ranking": sel["ranking"], "ce_pairs": sel["ce_pairs"], "ce_s": sel["latency_s"],
                    "evidence": [{**p.ref(), "chars": len(p.text), "clipped": len(p.text) > a.clip} for p in ev],
                    "answer": r.answer, "quote": r.quote, "quote_found": r.quote_found, "grounded": r.grounded, "reason": r.reason,
                    "notes": r.notes, "strict": strict_verdict(r.answer if not is_nf(r.answer) else r.notes.get("rejected_answer", ""),
                                                               r.quote, ev, a.clip, None, question_options(q)),
                    "arm_wall_s": time.perf_counter() - t0, "cost": {"retrieval_calls": 0, **summarize_requests(reqs)}}}})
                done_rp.add(key)
                print(f"PROGRESS P={a.pool_size} {ds} {e.example_id} LER={r.answer[:30]!r}", flush=True)
    (out / "corpus_stats.json").write_text(json.dumps(corpus_stats, indent=2))
    nb = sum(1 for _ in bb_path.open()); ntr = sum(1 for r in map(json.loads, bb_path.open()) if r["trigger"])
    nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    exp_n = sum(min(500, a.limit_per_dataset or 500) for _ in DATASETS)
    complete = nb == exp_n and nr == ntr
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nP={a.pool_size}\nQUESTIONS={nb}\nTRIGGERS={ntr}\n"
                                    f"REPAIR_ROWS={nr}\nGOLD_USED=NONE\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
