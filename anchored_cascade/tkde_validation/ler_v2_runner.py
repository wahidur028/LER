"""AV2 + AV3 runner: frozen passage-faithful backbone, then two matched repair arms on its triggers.

For every question of the cohort:
  backbone   cross-encoder over every pool passage (no title dedup) -> E0 = top-m -> historical AnswerAgent
  trigger    exact NOT_FOUND from the backbone (unchanged definition)
For every trigger, both arms, back to back, order alternating by trigger index:
  LER_MATCHED   keep E0; rank discarded passages with the LER rule; append k; GroundedReader
  POOL_MATCHED  keep E0; append every remaining pool passage in backbone CE order; same GroundedReader
Both arms use ONE GroundedReader instance: same prompts, answer-type hints, parser, permissive admission
policy, retry rule, per-passage clipping (1800 chars) and no total document cap.

Gold is never read: only question text and passages leave the loader (see GoldFree below).
Mode `e0-check` runs only the backbone cross-encoder selection (no model calls) and compares it with the
historical backbone's recorded selection.

    python tkde_validation/ler_v2_runner.py --root . --cohort-seed 101 --out reports/ler_tkde_validation_v1/AV2_AV3/cohort101
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import (METHOD_VERSION, Passage, Recorder, append_jsonl, ce_rank, closed_pool_passages,  # noqa: E402
                       is_nf, ler_select, pool_matched_evidence, sha_file, sha_text, strict_verdict,
                       summarize_requests)

DATASETS = ("hotpotqa", "2wiki", "musique")


@dataclass
class GoldFree:
    """The only view of an example the inference path ever sees."""
    dataset: str
    example_id: str
    question: str
    passages: list


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cohort-seed", type=int, default=101)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--mode", choices=["full", "e0-check"], default="full")
    p.add_argument("--limit-per-dataset", type=int, default=0, help="smoke runs only")
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--m", type=int, default=4)
    p.add_argument("--k", type=int, default=2)
    p.add_argument("--snippet-chars", type=int, default=220)
    p.add_argument("--clip", type=int, default=1800)
    p.add_argument("--backbone-ce-batch", type=int, default=8)    # historical backbone
    p.add_argument("--repair-ce-batch", type=int, default=16)     # historical cascade
    p.add_argument("--duplicate-check", type=int, default=20,
                   help="predetermined: the first N triggers repeat the LER request once to measure determinism")
    return p.parse_args()


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out
    out.mkdir(parents=True, exist_ok=True)
    from cessa_phase1.agents.answer_agent import AnswerAgent
    from cessa_phase1.config import PipelineConfig
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
    from cessa_phase1.schemas import QueryContext, SearchState
    from reader import GroundedReader, question_options

    U = root / "reports/recover_untouched_test_v1"
    files = {ds: U / f"cohorts/seed{a.cohort_seed}/{ds}_test500_seed{a.cohort_seed}.jsonl" for ds in DATASETS}
    code_files = [HERE / "ler_v2_runner.py", HERE / "v2_common.py", HERE.parent / "reader.py",
                  root / "cessa_phase1/agents/answer_agent.py", root / "cessa_phase1/evaluation/direct_and_rerank_baselines.py",
                  root / "cessa_phase1/retrieval/support_unit_extractor.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    fingerprint_src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code_files},
                       "inputs": {ds: sha_file(f) for ds, f in files.items()}, "method_version": METHOD_VERSION}
    fingerprint = sha_text(json.dumps(fingerprint_src, sort_keys=True))
    man_path = out / "run_manifest.json"
    if man_path.exists():
        old = json.loads(man_path.read_text())
        if old.get("fingerprint") != fingerprint:
            print("REFUSING TO RESUME: configuration/code/inputs differ from the existing run in", out, file=sys.stderr)
            return 4

    rec = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model)
    digest = rec.check_digest() if a.mode == "full" else None
    if not man_path.exists():
        man_path.write_text(json.dumps({
            "schema_version": "ler_tkde_validation.v2_run_manifest.v1", "method_version": METHOD_VERSION,
            "fingerprint": fingerprint, **fingerprint_src, "model_digest": digest, "gold_use": "none",
            "trigger_definition": "backbone final answer is exactly NOT_FOUND",
            "arms": {"LER_MATCHED": "E0 + top-k of discarded pool by (linked, conditioned CE score, pool index)",
                     "POOL_MATCHED": "E0 + every remaining pool passage in backbone CE order"},
            "reader_contract": "READER_CONTRACT.md: P1 permissive (historical, primary); P2 strict-visible logged only",
            "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version, "platform": platform.platform()},
            indent=2, sort_keys=True))

    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device="cuda",
                                          batch_size=a.backbone_ce_batch)
    pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=a.m) \
        if "enable_theme" in PipelineConfig.__dataclass_fields__ else PipelineConfig()
    bb_extractor = HeuristicSupportUnitExtractor(          # exactly as CESSAPipeline builds it for the backbone
        verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
        max_constraint_phrases=pcfg.max_constraint_phrases, max_bridge_targets=pcfg.max_bridge_targets,
        question_content_words=pcfg.question_content_words)
    rp_extractor = HeuristicSupportUnitExtractor(verbose=False)   # exactly as cascade_runner builds it
    agent = AnswerAgent(verbose=False, use_ollama=True, model=a.ollama_model, base_url=a.ollama_base_url)
    from cessa_phase1.llm.ollama_client import OllamaClient
    rclient = OllamaClient(model=a.ollama_model, base_url=a.ollama_base_url, timeout=900)
    reader = GroundedReader(rclient, agent, max_chars_per_doc=a.clip, max_docs=10 ** 6,
                            verify=False, allow_retry=True)

    # ------------------------------------------------------------------ gold-free inputs
    items: list[GoldFree] = []
    for ds in DATASETS:
        ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
        if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
        for e in ex:
            items.append(GoldFree(ds, str(e.example_id), str(e.question), closed_pool_passages(ds, e)))
        del ex

    bb_path, rp_path, rq_path = out / "backbone.jsonl", out / "repair.jsonl", out / "requests.jsonl"
    done_bb = {(r["dataset"], r["example_id"]): r for r in map(json.loads, bb_path.open())} if bb_path.exists() else {}
    done_rp = {(r["dataset"], r["example_id"]) for r in map(json.loads, rp_path.open())} if rp_path.exists() else set()
    t_job = time.perf_counter()

    if a.mode == "e0-check":
        hist = {}
        for f in (U / f"seed{a.cohort_seed}/backbone/backbone_rows.jsonl",):
            for l in f.open():
                r = json.loads(l); hist[(r["dataset"], r["example_id"])] = r["selected_doc_ids"]
        rows = []
        for it in items:
            ranking = ce_rank(reranker, it.question, it.passages, a.backbone_ce_batch)
            e0 = [p for p, _ in ranking[: a.m]]
            h = hist[(it.dataset, it.example_id)]
            titles = [p.title for p in e0]
            dup = len({p.title.lower() for p in it.passages}) < len(it.passages)
            rows.append({"dataset": it.dataset, "example_id": it.example_id, "pool_has_dup_titles": dup,
                         "v2_e0_titles": titles, "hist_e0_titles": h, "ordered_equal": titles == h,
                         "set_equal": sorted(titles) == sorted(h)})
        (out / "e0_check.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        nd = [r for r in rows if not r["pool_has_dup_titles"]]; dd = [r for r in rows if r["pool_has_dup_titles"]]
        summ = {"questions": len(rows),
                "no_dup_titles": {"n": len(nd), "ordered_equal": sum(r["ordered_equal"] for r in nd), "set_equal": sum(r["set_equal"] for r in nd)},
                "dup_titles": {"n": len(dd), "ordered_equal": sum(r["ordered_equal"] for r in dd), "set_equal": sum(r["set_equal"] for r in dd)}}
        (out / "e0_check_summary.json").write_text(json.dumps(summ, indent=2)); print(json.dumps(summ, indent=2))
        return 0

    trig_index = len(done_rp)
    with rec:
        for n_it, it in enumerate(items):
            key = (it.dataset, it.example_id)
            # ---------------------------------------------------------- backbone (frozen once written)
            if key in done_bb:
                b = done_bb[key]
            else:
                t0 = time.perf_counter()
                ranking = ce_rank(reranker, it.question, it.passages, a.backbone_ce_batch)
                ce_s = time.perf_counter() - t0
                e0 = [p for p, _ in ranking[: a.m]]
                units, gist, sig = bb_extractor.extract(it.question)
                ctx = QueryContext(query_id=it.example_id, question=it.question, support_units=units,
                                   query_gist=gist, query_signature=sig)
                mk = rec.mark()
                res = agent.answer(ctx, SearchState(selected=[p.item for p in e0]))
                reqs = rec.since(mk)
                for r in reqs: r["role"] = "backbone"; r["key"] = list(key)
                for r in reqs: append_jsonl(rq_path, r)
                ans = str(getattr(res, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
                b = {"dataset": it.dataset, "example_id": it.example_id, "question": it.question,
                     "pool": [p.ref() for p in it.passages],
                     "ranking": [{"pid": p.pid, "score": s} for p, s in ranking],
                     "e0": [p.pid for p in e0], "answer": ans, "answer_reasoning": str(getattr(res, "reasoning", ""))[:600],
                     "trigger": is_nf(ans), "signature": {k: sig.get(k) for k in ("answer_type", "question_family")},
                     "cost": {"ce_pairs": len(it.passages), "ce_s": ce_s, "retrieval_calls": 0, **summarize_requests(reqs)}}
                append_jsonl(bb_path, b); done_bb[key] = b
            if not b["trigger"] or key in done_rp:
                continue
            # ---------------------------------------------------------- matched repair arms
            pid2p = {p.pid: p for p in it.passages}
            e0 = [pid2p[x] for x in b["e0"]]
            bb_rank = [(pid2p[r["pid"]], r["score"]) for r in b["ranking"]]
            units, gist, sig = rp_extractor.extract(it.question)
            atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
            opts = question_options(it.question)
            order = ["LER_MATCHED", "POOL_MATCHED"] if trig_index % 2 == 0 else ["POOL_MATCHED", "LER_MATCHED"]
            arms = {}
            for arm in order:
                t0 = time.perf_counter()
                if arm == "LER_MATCHED":
                    sel = ler_select(reranker, it.question, e0, it.passages, a.k, a.snippet_chars, a.repair_ce_batch)
                    evidence = list(e0) + sel["added"]
                    extra = {"added": [p.pid for p in sel["added"]], "query": sel["query"], "ranking": sel["ranking"],
                             "ce_pairs": sel["ce_pairs"], "ce_s": sel["latency_s"]}
                else:
                    evidence = pool_matched_evidence(e0, bb_rank)
                    extra = {"added": [p.pid for p in evidence[len(e0):]], "ce_pairs": 0, "ce_s": 0.0}
                assert [p.pid for p in evidence[: len(e0)]] == b["e0"], "E0 not preserved"
                assert all(p.sha == pid2p[p.pid].sha for p in evidence), "passage content changed"
                mk = rec.mark()
                r = reader.read(it.question, [p.item for p in evidence], answer_type=atype, family=fam)
                reqs = rec.since(mk)
                for q in reqs: q["role"] = arm; q["key"] = list(key)
                for q in reqs: append_jsonl(rq_path, q)
                arms[arm] = {**extra, "evidence": [{**p.ref(), "chars": len(p.text), "clipped": len(p.text) > a.clip} for p in evidence],
                             "answer": r.answer, "quote": r.quote, "quote_found": r.quote_found, "grounded": r.grounded,
                             "reason": r.reason, "notes": r.notes, "rejected_answer": r.notes.get("rejected_answer"),
                             "strict": strict_verdict(r.answer if not is_nf(r.answer) else r.notes.get("rejected_answer", ""),
                                                      r.quote, evidence, a.clip, None, opts),
                             "arm_wall_s": time.perf_counter() - t0,
                             "cost": {"retrieval_calls": 0, **summarize_requests(reqs)}}
            row = {"dataset": it.dataset, "example_id": it.example_id, "trigger_index": trig_index, "arm_order": order,
                   "e0": b["e0"], "signature": {"answer_type": atype, "question_family": fam}, "arms": arms}
            if trig_index < a.duplicate_check:        # predetermined determinism probe, never used for scoring
                mk = rec.mark()
                ev = list(e0) + [pid2p[x] for x in arms["LER_MATCHED"]["added"]]
                r2 = reader.read(it.question, [p.item for p in ev], answer_type=atype, family=fam)
                reqs = rec.since(mk)
                for q in reqs: q["role"] = "duplicate_probe"; q["key"] = list(key)
                for q in reqs: append_jsonl(rq_path, q)
                row["duplicate_probe"] = {"answer": r2.answer, "same_answer": r2.answer == arms["LER_MATCHED"]["answer"],
                                          "request_ids": [q["request_id"] for q in reqs]}
            append_jsonl(rp_path, row); done_rp.add(key); trig_index += 1
            print(f"PROGRESS q={n_it + 1}/{len(items)} trig={trig_index} {it.dataset} {it.example_id} "
                  f"LER={arms['LER_MATCHED']['answer'][:30]!r} POOL={arms['POOL_MATCHED']['answer'][:30]!r}", flush=True)

    nb = sum(1 for _ in bb_path.open()); nr = sum(1 for _ in rp_path.open()) if rp_path.exists() else 0
    ntr = sum(1 for r in map(json.loads, bb_path.open()) if r["trigger"])
    complete = nb == len(items) and nr == ntr
    (out / "status.txt").write_text(
        f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nQUESTIONS={len(items)}\nBACKBONE_ROWS={nb}\n"
        f"TRIGGERS={ntr}\nREPAIR_ROWS={nr}\nGOLD_USED=NONE\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
        f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text())
    return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
