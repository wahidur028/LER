#!/usr/bin/env python3
"""GO-v1 runner (PROTOCOL_GO.md). One method, one split, one mode, one execution; resumable.

  PYTHONHASHSEED=0 /home/jovyan/anaconda3/envs/graphrag/bin/python go_runner.py \
      --method {hipporag,ograg} --split {dev30,test900} --mode {N,T} --out <dir> [--common-reader] [--limit N]

Writes in --out: rows.jsonl (one row per question), calls.jsonl (every model call of the method), reader_requests.jsonl
(common-reader calls, Recorder records), extract_cache.jsonl, run_manifest.json, status.txt.
Refuses to start if PROTOCOL_GO.md does not match PROTOCOL_GO.sha256 (the frozen protocol)."""
from __future__ import annotations
import argparse, json, os, platform, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from go_common import (ROOT, STUDY, DIGEST, MODEL, BASE_URL, NUM_CTX, GOClient, BGEM3CLS, load_questions, sha_file, sha_text)  # noqa: E402

EXT = ROOT.parent / "external_baselines"


def git_state(repo: Path) -> dict:
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True).stdout.strip()
    dirty = [l for l in run("status", "--porcelain").splitlines() if ".egg-info" not in l]
    return {"commit": run("rev-parse", "HEAD"), "dirty_files": dirty}


def summarize(entries: list, reader: list) -> dict:
    out = {}
    for ph in ("index", "query"):
        es = [e for e in entries if e["phase"] == ph]
        out[ph] = {"calls": sum(1 for e in es if not e.get("cache_hit")), "cache_hits": sum(1 for e in es if e.get("cache_hit")),
                   "prompt_tokens": sum(e.get("prompt_tokens") or 0 for e in es), "completion_tokens": sum(e.get("completion_tokens") or 0 for e in es),
                   "nosharing_prompt_tokens": sum((e.get("orig_prompt_tokens") if e.get("cache_hit") else e.get("prompt_tokens")) or 0 for e in es),
                   "nosharing_completion_tokens": sum((e.get("orig_completion_tokens") if e.get("cache_hit") else e.get("completion_tokens")) or 0 for e in es),
                   "model_wall_s": sum(e.get("wall_s") or 0 for e in es), "nosharing_model_wall_s": sum((e.get("orig_wall_s") if e.get("cache_hit") else e.get("wall_s")) or 0 for e in es),
                   "errors": sum(1 for e in es if e.get("error")), "empty_contents": sum(1 for e in es if e.get("empty_content")),
                   "length_stops": sum(1 for e in es if e.get("done_reason") == "length"),
                   "by_purpose": {p: sum(1 for e in es if e["purpose"] == p) for p in sorted({e["purpose"] for e in es})}}
    out["reader"] = {"calls": len(reader), "prompt_tokens": sum(r.get("prompt_eval_count") or 0 for r in reader),
                     "completion_tokens": sum(r.get("eval_count") or 0 for r in reader), "model_wall_s": sum(r.get("wall_s") or 0 for r in reader)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=["hipporag", "ograg"], required=True)
    ap.add_argument("--split", choices=["dev30", "test900"], required=True)
    ap.add_argument("--mode", choices=["N", "T"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--common-reader", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keep-work", action="store_true")
    a = ap.parse_args()
    out = a.out if a.out.is_absolute() else Path.cwd() / a.out; out.mkdir(parents=True, exist_ok=True)
    proto, proto_sha = STUDY / "PROTOCOL_GO.md", STUDY / "PROTOCOL_GO.sha256"
    plumbing = a.split == "dev30" and 0 < a.limit <= 3          # code test before the freeze; never used for the gate
    frozen = proto_sha.exists() and proto_sha.read_text().split()[0] == sha_file(proto)
    if not frozen and not plumbing:
        print("REFUSING: PROTOCOL_GO.md is not frozen or changed after the freeze", file=sys.stderr); return 2
    if sys.flags.hash_randomization:
        print("REFUSING: run with PYTHONHASHSEED=0 and without -I/-E (deterministic set order)", file=sys.stderr); return 2
    if a.split == "test900" and a.limit:
        print("REFUSING: --limit is for dev only", file=sys.stderr); return 2
    gate = STUDY / "gate/GATE_DECISION.json"
    if a.split == "test900":
        if not gate.exists(): print("REFUSING: no dev gate decision", file=sys.stderr); return 2
        want = json.loads(gate.read_text())["mode"][a.method]
        if a.mode != want: print(f"REFUSING: the gate chose mode {want} for {a.method}", file=sys.stderr); return 2

    code = {p.name: sha_file(p) for p in sorted(HERE.glob("*.py"))}
    import torch, transformers
    src = {"study": "GO-v1", "method": a.method, "split": a.split, "mode": a.mode, "common_reader": a.common_reader, "limit": a.limit,
           "plumbing_before_freeze": plumbing and not frozen,
           "code": code, "protocol_sha256": sha_file(proto), "ontology_sha256": sha_file(STUDY / "ontology/wikidata_general_ontology_jsonld.json"),
           "hipporag_repo": git_state(EXT / "HippoRAG"), "ograg2_repo": git_state(EXT / "ograg2"),
           "model": MODEL, "digest": DIGEST, "num_ctx": NUM_CTX, "versions": {"torch": torch.__version__, "transformers": transformers.__version__, "python": sys.version.split()[0]}}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text())["fingerprint"] != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    if src["hipporag_repo"]["dirty_files"] or src["ograg2_repo"]["dirty_files"]:
        print(f"REFUSING: external repositories are not clean: {src['hipporag_repo']['dirty_files'] + src['ograg2_repo']['dirty_files']}", file=sys.stderr); return 2

    client = GOClient(a.mode, out / "calls.jsonl", out / "extract_cache.jsonl"); digest = client.check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"fingerprint": fp, **src, "model_digest_checked": digest, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                                  "platform": platform.platform(), "gold_use": "none at run time"}, indent=1, sort_keys=True))
    embedder = BGEM3CLS()
    items = load_questions(a.split)
    if a.limit: items = items[: a.limit]
    if a.method == "hipporag":
        import hippo_adapter as M
        run = lambda it: M.run_question(it, client, embedder, out / "work", keep_graph=a.keep_work)
    else:
        import tiktoken
        import ograg_adapter as M
        enc = tiktoken.get_encoding("cl100k_base"); onto = M.ONTOLOGY.read_text(encoding="utf-8")
        run = lambda it: M.run_question(it, client, embedder, out / "work", enc, onto, keep_files=a.keep_work)
    rec = agent = extractor = None
    if a.common_reader:
        from v2_common import Recorder
        from cessa_phase1.agents.answer_agent import AnswerAgent
        from cessa_phase1.config import PipelineConfig
        from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
        from cessa_phase1.schemas import EvidenceItem, QueryContext, SearchState
        rec = Recorder(NUM_CTX, DIGEST, BASE_URL, MODEL); rec.check_digest(); rec.__enter__()
        pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=4) if "enable_theme" in PipelineConfig.__dataclass_fields__ else PipelineConfig()
        extractor = HeuristicSupportUnitExtractor(verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
                                                  max_constraint_phrases=pcfg.max_constraint_phrases, max_bridge_targets=pcfg.max_bridge_targets,
                                                  question_content_words=pcfg.question_content_words)
        agent = AnswerAgent(verbose=False, use_ollama=True, model=MODEL, base_url=BASE_URL)
    rows_p = out / "rows.jsonl"
    done = {(r["cohort"], r["dataset"], r["example_id"]) for r in map(json.loads, rows_p.open())} if rows_p.exists() else set()
    t_job = time.perf_counter(); n_new = 0
    try:
        for it in items:
            k = (it["cohort"], it["dataset"], it["example_id"])
            if k in done: continue
            client.key = list(k); mk = client.mark(); t0 = time.perf_counter()
            try:
                res = run(it); res["pipeline_error"] = None
            except Exception:                       # Amendment 1 (v1.2): record, empty answer (scored 0), continue
                import traceback
                res = {"answer": "", "pipeline_error": traceback.format_exc(limit=10), "top5_pids": [], "graph_seeds_empty": True,
                       "openie_outputs_replaced": [], "context": [], "empty_context": True, "map_stats": []}
                client.phase = "?"
            reader_out, rreqs = None, []
            if a.common_reader:
                pid2item = {p.pid: p.item for p in it["pool"]}
                if a.method == "hipporag":
                    ev = [pid2item[x] for x in res["top5_pids"] if x in pid2item]
                else:
                    ev = [EvidenceItem(evidence_id=f"fact{i}", text=str(f), source_doc_id=f"OG-RAG fact {i + 1}") for i, f in enumerate(res["context"])]
                units, gist, sig = extractor.extract(it["question"])
                ctx = QueryContext(query_id=it["example_id"], question=it["question"], support_units=units, query_gist=gist, query_signature=sig)
                rm = rec.mark(); t_r = time.perf_counter()
                r = agent.answer(ctx, SearchState(selected=ev))
                rreqs = rec.since(rm)
                for q in rreqs:
                    q.update({"key": list(k), "role": "common_reader"})
                    with (out / "reader_requests.jsonl").open("a", encoding="utf-8") as h: h.write(json.dumps(q, ensure_ascii=False) + "\n")
                reader_out = {"answer": str(getattr(r, "answer", "NOT_FOUND") or "NOT_FOUND").strip(), "n_evidence": len(ev), "wall_s": time.perf_counter() - t_r}
            row = {"cohort": k[0], "dataset": k[1], "example_id": k[2], "question": it["question"], "method": a.method, "mode": a.mode,
                   "answer": res["answer"], "result": res, "common_reader": reader_out, "cost": summarize(client.since(mk), rreqs),
                   "question_wall_s": time.perf_counter() - t0}
            with rows_p.open("a", encoding="utf-8") as h: h.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            done.add(k); n_new += 1
            print(f"PROGRESS {len(done)}/{len(items)} {k[1]} {k[2]} ans={res['answer'][:40]!r} wall={time.perf_counter() - t_job:.0f}s", flush=True)
    finally:
        if rec is not None: rec.__exit__(None, None, None)
    n = sum(1 for _ in rows_p.open()) if rows_p.exists() else 0
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if n == len(items) else 'INCOMPLETE'}\nMETHOD={a.method}\nSPLIT={a.split}\nMODE={a.mode}\n"
                                    f"QUESTIONS={len(items)}\nROWS={n}\nNEW_THIS_INVOCATION={n_new}\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text())
    return 0 if n == len(items) else 3


if __name__ == "__main__":
    raise SystemExit(main())
