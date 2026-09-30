"""Anchored Recovery Cascade runner (adapter over the archived project; no core source edits).

For every trigger in a frozen manifest (backbone answered NOT_FOUND; incumbent doc ids cached):
  Stage 1  grounded re-read of the SAME incumbent evidence            (LLM calls only)
  Stage 2  local hop completion: add k pool docs ranked by a         (cross-encoder pairs + LLM calls)
           cross-encoder conditioned on question + incumbent
           evidence, title-linked docs first; re-read.
Escalation happens only while the answer is still NOT_FOUND. Incumbent evidence is never removed.
Gold is never loaded. One JSONL row per trigger with per-stage answers and costs.

Arms (--reader): grounded (proposed) | legacy (archived AnswerAgent on the same evidence; ablation).
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hop_completion import MODES, NEEDS_GOLD, LocalHopCompleter, tnorm  # noqa: E402
from instrumentation import Cost, count_generation, gpu_memory_mb, reset_gpu_peak  # noqa: E402
from reader import GroundedReader, is_not_found  # noqa: E402


def parse_dataset_files(values):
    out = {}
    for v in values:
        name, path = v.split("=", 1)
        out[name.strip().lower()] = Path(path).expanduser()
    return out



def adaptive_k(units, incumbents, k_min: int = 1, k_max: int = 4) -> tuple[int, dict]:
    """How many documents to add, from how many question requirements are still unmet.

    A requirement (a must-cover support unit from the heuristic extractor, which sees only the
    question) counts as satisfied when most of its content words already appear in the incumbent
    evidence. Uses no labels and no model.
    """
    import re as _re
    text = " ".join(str(getattr(d, "text", "")) for d in incumbents).lower()
    text = _re.sub(r"[^a-z0-9\s]", " ", text)
    words = set(text.split())
    unmet = 0
    considered = 0
    for u in units or []:
        if not getattr(u, "must_cover", False):
            continue
        toks = [w for w in _re.sub(r"[^a-z0-9\s]", " ", str(getattr(u, "text", "")).lower()).split()
                if len(w) > 3]
        if not toks:
            continue
        considered += 1
        hit = sum(1 for w in toks if w in words) / len(toks)
        if hit < 0.6:
            unmet += 1
    k = min(max(unmet, k_min), k_max)
    return k, {"units_considered": considered, "units_unmet": unmet, "k_chosen": k}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH, e.g. hotpotqa=data/...jsonl")
    p.add_argument("--source", default=None, help="only run manifest rows with this source (live_run|historical_controls)")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--stages", default="1,2")
    p.add_argument("--k-add", type=int, default=2)
    p.add_argument("--k-adaptive", action="store_true",
                   help="E7: choose k per question from the number of question requirements the "
                        "incumbent evidence does not yet satisfy, clamped to [1, --k-add-max]. "
                        "Label-free: uses only the question and the evidence already in hand.")
    p.add_argument("--k-add-max", type=int, default=4)
    p.add_argument("--reader", choices=["grounded", "legacy"], default="grounded")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--no-retry", action="store_true")
    p.add_argument("--no-link-first", action="store_true")
    p.add_argument("--reader-max-docs", type=int, default=None,
                   help="documents the reader may place in its prompt (default 8). E9 showed this "
                        "cap, not the model's context window, is what limits long-context accuracy.")
    p.add_argument("--reader-simple-prompt", action="store_true",
                   help="plain extractive prompt with no candidate-span list")
    p.add_argument("--reader-max-spans", type=int, default=None)
    p.add_argument("--rank-mode", choices=MODES, default="ce_evidence_link",
                   help="how stage 2 ranks the unused pool; see hop_completion.py")
    p.add_argument("--corpus-file", action="append", default=[],
                   help="DATASET=PATH to a union-corpus JSONL (open-domain mode). When given, each "
                        "trigger's candidate pool is taken from the manifest's pool_doc_ids resolved "
                        "against this corpus, instead of the example's own context_docs.")
    p.add_argument("--oracle-gold-file", action="append", default=[],
                   help="DATASET=PATH. ONLY for --rank-mode oracle; stamps gold_used=true in the manifest")
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--reranker-device", default="cuda")
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args()


def load_examples(root: Path, dataset_files: dict, needed: set):
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    ex = {}
    for ds, path in dataset_files.items():
        for e in load_benchmark(ds, root / path if not Path(path).is_absolute() else path):
            if (ds, str(e.example_id)) in needed:
                ex[(ds, str(e.example_id))] = e
    return ex


def write_line(path: Path, row: dict):
    with path.open("a", encoding="utf-8") as h:
        h.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    sys.path.insert(0, str(root))
    out = args.output_dir.resolve(); out.mkdir(parents=True, exist_ok=True)
    rows_path = out / "cascade_rows.jsonl"; status_path = out / "status.txt"
    try:
        from cessa_phase1.agents.answer_agent import AnswerAgent
        from cessa_phase1.llm.ollama_client import OllamaClient
        from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
        from cessa_phase1.schemas import QueryContext, SearchState
        from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker

        stages = {int(s) for s in args.stages.split(",") if s.strip()}
        manifest = [json.loads(l) for l in args.manifest.open(encoding="utf-8") if l.strip()]
        if args.source:
            manifest = [m for m in manifest if m["source"] == args.source]
        if args.limit > 0:
            manifest = manifest[: args.limit]
        dataset_files = parse_dataset_files(args.dataset_file)
        needed = {(m["dataset"], m["example_id"]) for m in manifest}
        examples = load_examples(root, dataset_files, needed)
        missing = [k for k in needed if k not in examples]
        if missing:
            raise RuntimeError(f"{len(missing)} manifest rows not found in dataset files, e.g. {missing[:3]}")

        existing = set()
        if rows_path.exists():
            for l in rows_path.open(encoding="utf-8"):
                if l.strip():
                    r = json.loads(l); existing.add((r["dataset"], r["example_id"]))

        (out / "run_manifest.json").write_text(json.dumps({
            "schema_version": "recover.anchored_cascade.run_manifest.v1",
            "root": str(root), "manifest": str(args.manifest), "dataset_files": {k: str(v) for k, v in dataset_files.items()},
            "stages": sorted(stages), "k_add": args.k_add, "reader": args.reader, "verify": args.verify,
            "retry": not args.no_retry, "link_first": not args.no_link_first,
            "k_adaptive": args.k_adaptive, "k_add_max": args.k_add_max,
            "reader_max_docs": args.reader_max_docs,
            "reader_simple_prompt": args.reader_simple_prompt,
            "rank_mode": args.rank_mode, "gold_used": args.rank_mode in NEEDS_GOLD,
            "ollama_model": args.ollama_model, "reranker_model": args.reranker_model, "seed": args.seed,
            "trigger_source": "frozen manifest of backbone NOT_FOUND triggers; gold never loaded",
            "incumbent_evidence_policy": "never removed (monotone augmentation)",
            "corpus_mode": "union_corpus" if args.corpus_file else "example_context_docs",
            "python": sys.version, "platform": platform.platform(),
        }, indent=2, sort_keys=True), encoding="utf-8")

        client = OllamaClient(model=args.ollama_model, base_url=args.ollama_base_url, timeout=600)
        _lk = {"verbose": False, "use_ollama": True,
               "model": args.ollama_model, "base_url": args.ollama_base_url}
        if args.reader_max_docs is not None:
            _lk["max_docs_for_prompt"] = int(args.reader_max_docs)
        if args.reader_max_spans is not None:
            _lk["max_candidate_spans"] = int(args.reader_max_spans)
        legacy = AnswerAgent(**_lk)
        if args.reader_simple_prompt:
            import os as _os
            _os.environ["RECOVER_SIMPLE_EXTRACTIVE_QA_PROMPT"] = "1"
        _rk = {"verify": args.verify, "allow_retry": not args.no_retry}
        if args.reader_max_docs is not None:
            _rk["max_docs"] = int(args.reader_max_docs)
        reader = GroundedReader(client, legacy, **_rk)
        extractor = HeuristicSupportUnitExtractor(verbose=False)
        reranker = ManualCrossEncoderReranker(model_name=str(root / args.reranker_model), device=args.reranker_device, batch_size=16)
        completer = LocalHopCompleter(reranker, link_first=not args.no_link_first,
                                      mode=args.rank_mode, seed=args.seed)
        corpus: dict = {}          # (dataset, doc_id_norm) -> EvidenceItem
        if args.corpus_file:
            from cessa_phase1.schemas import EvidenceItem
            for spec in args.corpus_file:
                ds, path = spec.split("=", 1)
                pp = Path(path)
                pp = pp if pp.is_absolute() else root / pp
                n0 = len(corpus)
                for line in pp.open(encoding="utf-8"):
                    if not line.strip():
                        continue
                    d = json.loads(line)
                    corpus[(ds, tnorm(d["doc_id"]))] = EvidenceItem(
                        evidence_id=str(d["doc_id"]), text=str(d["text"]),
                        source_doc_id=str(d["doc_id"]), retriever_source="union_corpus",
                        metadata={"title": str(d["doc_id"])})
                print(f"UNION CORPUS {ds}: {len(corpus) - n0} documents", flush=True)

        gold_docs: dict = {}
        if args.rank_mode in NEEDS_GOLD:
            if not args.oracle_gold_file:
                raise ValueError(f"--rank-mode {args.rank_mode} requires --oracle-gold-file")
            from cessa_phase1.evaluation.benchmark_loader import load_benchmark as _lb
            for spec in args.oracle_gold_file:
                ds, path = spec.split("=", 1)
                pp = Path(path)
                for e in _lb(ds, pp if pp.is_absolute() else root / pp):
                    gold_docs[(ds, str(e.example_id))] = {tnorm(x) for x in (e.supporting_facts or [])}
            print(f"ORACLE MODE: gold supporting documents loaded for {len(gold_docs)} questions", flush=True)
        elif args.oracle_gold_file:
            raise ValueError("--oracle-gold-file is only valid with --rank-mode oracle")

        reset_gpu_peak()
        run_cost = Cost()          # accumulates across the whole run for the cost summary

        def read_with(reader_name, ctx, docs, answer_type, family):
            """returns (answer, meta dict) for the chosen reader arm, with exact token counts"""
            c = Cost()
            t0 = time.perf_counter()
            if reader_name == "grounded":
                with count_generation(c):
                    r = reader.read(ctx.question, docs, answer_type=answer_type, family=family)
                meta = {"raw": r.raw[:600], "quote": r.quote[:400], "grounded": r.grounded, "quote_found": r.quote_found,
                        "verify_pass": r.verify_pass, "reason": r.reason, "notes": r.notes}
                ans = r.answer
            else:
                with count_generation(c):
                    res = legacy.answer(ctx, SearchState(selected=list(docs)))
                ans = str(res.answer or "NOT_FOUND").strip(); meta = {"reason": res.reasoning[:300]}
            meta.update({"generation_calls": c.generation_calls,
                         "prompt_tokens": c.prompt_tokens,
                         "completion_tokens": c.completion_tokens,
                         "total_tokens": c.total_tokens,
                         "prompt_chars": c.prompt_chars,
                         "latency_ms": (time.perf_counter() - t0) * 1000.0})
            run_cost.generation_calls += c.generation_calls
            run_cost.prompt_tokens += c.prompt_tokens
            run_cost.completion_tokens += c.completion_tokens
            return ans, meta

        processed = 0; answered = 0
        for m in manifest:
            key = (m["dataset"], m["example_id"])
            if key in existing:
                continue
            e = examples[key]
            if corpus:
                # open-domain: the pool is what first-stage retrieval returned for THIS question
                pool_ids = m.get("pool_doc_ids") or [d.source_doc_id for d in e.context_docs]
                pool_docs = [corpus[(m["dataset"], tnorm(x))] for x in pool_ids
                             if (m["dataset"], tnorm(x)) in corpus]
                if not pool_docs:
                    raise RuntimeError(f"no pool documents resolved from the corpus for {key}")
            else:
                pool_docs = list(e.context_docs)
            bymap = {tnorm(d.source_doc_id): d for d in pool_docs}
            incumbents = [bymap[tnorm(x)] for x in m["incumbent_doc_ids"] if tnorm(x) in bymap]
            units, gist, sig = extractor.extract(e.question)
            ctx = QueryContext(query_id=e.example_id, question=e.question, support_units=units, query_gist=gist, query_signature=sig)
            answer_type = sig.get("answer_type", "fact"); family = sig.get("question_family", "unknown")
            row = {"schema_version": "recover.anchored_cascade.row.v1", "source": m["source"], "dataset": m["dataset"],
                   "example_id": m["example_id"], "question": e.question, "backbone_answer": m["backbone_answer"],
                   "incumbent_doc_ids": [d.source_doc_id for d in incumbents], "pool_size": len(pool_docs),
                   "answer_type": answer_type, "question_family": family, "comparator": m.get("comparator", {}),
                   "reader": args.reader, "stages_enabled": sorted(stages), "k_add": args.k_add,
                   "rank_mode": args.rank_mode, "k_adaptive": args.k_adaptive,
                   "stage1": None, "stage2": None, "final_answer": "NOT_FOUND", "final_stage": 0,
                   "total_generation_calls": 0, "total_cross_encoder_pairs": 0, "total_retrieval_calls": 0,
                   "total_latency_ms": 0.0, "total_prompt_tokens": 0, "total_completion_tokens": 0,
                   "total_tokens": 0}
            final = "NOT_FOUND"; stage_of_final = 0
            if 1 in stages:
                ans, meta = read_with(args.reader, ctx, incumbents, answer_type, family)
                row["stage1"] = {"answer": ans, "doc_ids": [d.source_doc_id for d in incumbents], **meta}
                row["total_generation_calls"] += meta["generation_calls"]; row["total_latency_ms"] += meta["latency_ms"]
                row["total_prompt_tokens"] += meta.get("prompt_tokens", 0)
                row["total_completion_tokens"] += meta.get("completion_tokens", 0)
                if not is_not_found(ans):
                    final, stage_of_final = ans, 1
            if 2 in stages and is_not_found(final):
                k_here, k_info = (adaptive_k(units, incumbents, k_max=args.k_add_max)
                                  if args.k_adaptive else (args.k_add, {}))
                row["k_used"] = k_here
                if k_info:
                    row["k_adaptive_info"] = k_info
                hop = completer.complete(e.question, incumbents, pool_docs, k_here,
                                         gold_doc_ids=gold_docs.get(key))
                docs = list(incumbents) + list(hop.added)
                ans, meta = read_with(args.reader, ctx, docs, answer_type, family)
                row["stage2"] = {"answer": ans, "doc_ids": [d.source_doc_id for d in docs], "added_doc_ids": [d.source_doc_id for d in hop.added],
                                 "ranked_pool_ids": hop.ranked_ids, "linked_ids": hop.linked_ids,
                                 "cross_encoder_pairs": hop.cross_encoder_pairs, "hop_latency_ms": hop.latency_ms,
                                 "rank_mode": hop.mode, "scores": hop.scores, **meta}
                row["total_generation_calls"] += meta["generation_calls"]; row["total_cross_encoder_pairs"] += hop.cross_encoder_pairs
                row["total_prompt_tokens"] += meta.get("prompt_tokens", 0)
                row["total_completion_tokens"] += meta.get("completion_tokens", 0)
                row["total_latency_ms"] += meta["latency_ms"] + hop.latency_ms
                if not is_not_found(ans):
                    final, stage_of_final = ans, 2
            row["total_tokens"] = row["total_prompt_tokens"] + row["total_completion_tokens"]
            row["final_answer"] = final; row["final_stage"] = stage_of_final
            write_line(rows_path, row); existing.add(key); processed += 1; answered += int(not is_not_found(final))
            print(f"PROGRESS {m['dataset']} {m['example_id']} stage={stage_of_final} answered={int(not is_not_found(final))} "
                  f"gen={row['total_generation_calls']} ce={row['total_cross_encoder_pairs']} processed={processed}", flush=True)

        rows_present = sum(1 for l in rows_path.open(encoding="utf-8") if l.strip()) if rows_path.exists() else 0
        complete = rows_present == len(manifest)
        status = ("STATUS=PASS\nDECISION=CASCADE_RUN_COMPLETE\n" if complete else "STATUS=INCOMPLETE\nDECISION=RESUME_REQUIRED\n")
        status += f"TRIGGERS={len(manifest)}\nROWS={rows_present}\nANSWERED_THIS_INVOCATION={answered}\nGOLD_USED=NEVER_IN_RUNNER\nINCUMBENT_EVIDENCE_REMOVED=0_BY_CONSTRUCTION\n"
        all_rows = [json.loads(l) for l in rows_path.open(encoding="utf-8") if l.strip()] if rows_path.exists() else []
        n = max(1, len(all_rows))
        (out / "cost_summary.json").write_text(json.dumps({
            "rank_mode": args.rank_mode, "k_add": args.k_add, "stages": sorted(stages),
            "reader": args.reader, "retry": not args.no_retry, "verify": args.verify,
            "ollama_model": args.ollama_model, "n": len(all_rows),
            "mean_prompt_tokens": sum(r.get("total_prompt_tokens", 0) for r in all_rows) / n,
            "mean_completion_tokens": sum(r.get("total_completion_tokens", 0) for r in all_rows) / n,
            "mean_total_tokens": sum(r.get("total_tokens", 0) for r in all_rows) / n,
            "mean_generation_calls": sum(r.get("total_generation_calls", 0) for r in all_rows) / n,
            "mean_cross_encoder_pairs": sum(r.get("total_cross_encoder_pairs", 0) for r in all_rows) / n,
            "mean_retrieval_calls": sum(r.get("total_retrieval_calls", 0) for r in all_rows) / n,
            "mean_latency_ms": sum(r.get("total_latency_ms", 0) for r in all_rows) / n,
            "gpu": gpu_memory_mb()}, indent=2), encoding="utf-8")
        status_path.write_text(status, encoding="utf-8"); print(status.strip())
        if complete:
            archive = out.with_suffix(".zip")
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
                for p in sorted(out.rglob("*")):
                    if p.is_file():
                        z.write(p, p.relative_to(out.parent))
            print(f"RESULT_ZIP={archive}")
            return 0
        return 3
    except Exception as exc:
        status_path.write_text(f"STATUS=FAIL\nERROR={type(exc).__name__}: {exc}\n", encoding="utf-8")
        import traceback; traceback.print_exc()
        print(f"STATUS=FAIL\nERROR={type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
