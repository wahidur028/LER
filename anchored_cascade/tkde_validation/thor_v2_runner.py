"""THOR (Ling, Xu, Sun; ACL 2026 main), adapted to the closed-pool matched comparison of the LER-v2.0 rerun.

Official code: github.com/ZaneLing/Theta-Gamma, commit d9ea2f2 (no licence, so it is NOT copied here). The runner
imports it from a clean clone (--thor-dir, commit and cleanliness checked; file hashes in the manifest) and runs its
own control loop, pipeline.run_one_example, with its prompts, JSON parsing and rule-based ACC checks unchanged
(max_steps 4, imax 3, the official defaults): question schema -> decomposition into 2-4 subquestions -> per
subquestion: refine with earlier answers, HPC retrieval (title pass, then context pass, top 3) + one JSON answer call,
ACC's three rule checks -> continue / retry with path replay / repair / replan -> symbolic comparator -> integrate.

Adaptations (RERUN_SCOPE amendment 3, part 2; fixed before any run; same matched design as IRCoT / Adaptive-RAG /
Search-o1):
  1. HPC search = the shared cross-encoder over the question's own pool, top 3: the title pass scores
     (query, title), the context pass scores (query, title + text) exactly as the backbone renders a passage.
     THOR's dense pre-selection (bge-m3 cosine, then bge-reranker-base) is dropped: the cross-encoder is the only
     scorer in the matched design.
  2. HPC facts = the pool passages: idx = pool position, title, full text.
  3. Every call (planner and HPC) goes to the same reader, gemma4:latest at the pinned digest, greedy (temperature 0,
     top_p 1, top_k 1, seed 42), window 32,768, with THOR's message format (system "You are a helpful assistant.",
     user prompt). The official code uses o3-mini for planning, GPT-3.5 for HPC, temperature 0.1-0.3.
  4. --think sets the reader's thinking mode (default = the shared reader's serving default, as for IRCoT,
     Adaptive-RAG and every LER reader call).
  5. Call budget: after --call-budget LLM calls on a question the rhythm controller returns "continue" (the released
     loop has no global cap on repair/replan cycles); remaining planned steps and the final integration still run.
  6. THOR's memory/log files are not written; an empty final answer counts as an abstention.
  7. Response normalization (added after smoke 1, before any full run): a reply that is a single markdown code
     block has its fence lines removed before THOR parses it (THOR's extract_json_from_text otherwise returns the
     last inner object of fenced nested JSON, discarding every plan); the raw reply is logged.
  8. Robustness (added after the first full-run attempt crashed in THOR's own code): nested lists in HPC's
     selected_fact_indices are flattened (THOR raises TypeError on a list element), and any other exception
     raised inside THOR's code on a question is recorded as a crash: no answer (an abstention), reported.
Every call is logged in full, with whether THOR's extract_json_from_text parses it. Gold is never read.

    python tkde_validation/thor_v2_runner.py --root . --dataset-file hotpotqa=... (x3) --think default --out ...
"""
from __future__ import annotations
import argparse, json, platform, re, subprocess, sys, threading, time, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from v2_common import METHOD_VERSION, Recorder, append_jsonl, closed_pool_passages, is_nf, sha_file, sha_text, summarize_requests  # noqa: E402

DATASETS = ("hotpotqa", "2wiki", "musique")
THOR_FILES = ("Theta-Gamma/pipeline.py", "Theta-Gamma/rhythm_oscillation.py", "Theta-Gamma/Gamma/gamma.py",
              "Theta-Gamma/Theta/theta.py", "Evaluation/metrics_em.py", "Evaluation/metrics_f1.py")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--thor-dir", type=Path, default=Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/baselines/thor"))
    p.add_argument("--thor-commit", default="d9ea2f212de416067e79b4c967b3f622388c9a90")
    p.add_argument("--max-steps", type=int, default=4); p.add_argument("--imax", type=int, default=3)
    p.add_argument("--top-k", type=int, default=3, help="THOR's HPC top-k (fixed at 3 in its code)")
    p.add_argument("--call-budget", type=int, default=30)
    p.add_argument("--think", choices=["default", "true", "false"], required=True)
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default="c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb")
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda", help="cross-encoder device (cpu only for tests)")
    p.add_argument("--ce-batch", type=int, default=8)
    p.add_argument("--limit-per-dataset", type=int, default=0)
    return p.parse_args()


def unfence(text: str) -> str:
    """Adaptation 7: strip the fence of a reply that is exactly one markdown code block; otherwise unchanged."""
    m = re.fullmatch(r"```[A-Za-z0-9_-]*[ \t]*\n(.*?)\n?[ \t]*```", text.strip(), flags=re.S)
    return m.group(1).strip() if (m and "```" not in m.group(1)) else text


def load_thor(thor_dir: Path, commit: str):
    """Import THOR's own modules from a clean clone at the pinned commit."""
    head = subprocess.run(["git", "-C", str(thor_dir), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(thor_dir), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    if head != commit or dirty:
        raise SystemExit(f"THOR clone at {thor_dir} is {head} (dirty={bool(dirty)}), expected clean {commit}")
    if "dotenv" not in sys.modules:                       # THOR calls load_dotenv(); no .env is used here
        stub = types.ModuleType("dotenv"); stub.load_dotenv = lambda *a, **k: False; sys.modules["dotenv"] = stub
    for p in (thor_dir, thor_dir / "Theta-Gamma"):
        sys.path.insert(0, str(p))
    import pipeline as thor_pipeline                     # THOR's runner (control loop run_one_example)
    import rhythm_oscillation as thor_rhythm
    gamma_mod, theta_mod = thor_pipeline.load_theta_gamma_modules(thor_dir / "Theta-Gamma")
    return thor_pipeline, thor_rhythm, gamma_mod, theta_mod


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else root / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    thor_dir = a.thor_dir.resolve()
    thor_pipeline, thor_rhythm, gamma_mod, theta_mod = load_thor(thor_dir, a.thor_commit)
    import requests
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker

    code = [HERE / "thor_v2_runner.py", HERE / "v2_common.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "thor_code": {f: sha_file(thor_dir / f) for f in THOR_FILES},
           "inputs": {ds: sha_file(f) for ds, f in files.items()}, "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    digest = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model).check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.thor_v2_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "none", "method": "thor",
                                  "official_source": f"github.com/ZaneLing/Theta-Gamma commit {a.thor_commit} (no licence; imported, not copied)",
                                  "retriever": "the shared cross-encoder over the question's pool (title pass, then title+text pass), top 3",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device=a.device, batch_size=a.ce_batch)
    invocation = time.strftime("%Y%m%dT%H%M%S") + f"-{__import__('os').getpid()}"; seq = [0]; lock = threading.Lock()
    state = {"log": [], "ce_pairs": 0, "ce_s": 0.0, "passes": [], "pool": [], "calls": 0}

    # ---- 3/4: every LLM call -> the pinned reader, greedy, logged; counts toward the call budget
    def generate(self, prompt: str, meta=None, temperature: float = 0.2) -> str:
        messages = [{"role": "system", "content": "You are a helpful assistant."}, {"role": "user", "content": prompt}]
        opts = {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": 42, "num_ctx": a.num_ctx}
        body = {"model": a.ollama_model, "messages": messages, "stream": False, "options": opts}
        if a.think != "default": body["think"] = a.think == "true"
        meta = meta or {}
        with lock:
            seq[0] += 1; rid = f"{invocation}-{seq[0]}"
        entry = {"request_id": rid, "model": a.ollama_model, "prompt": prompt, "prompt_sha256": sha_text(prompt),
                 "system": messages[0]["content"], "options": opts, "think": a.think,
                 "role": "thor_" + str(meta.get("kind") or meta.get("rhythm") or "call"), "thor_temperature": temperature}
        t0 = time.perf_counter()
        try:
            r = requests.post(f"{a.ollama_base_url}/api/chat", json=body, timeout=900); r.raise_for_status(); d = r.json()
        except Exception as exc:
            entry.update({"error": f"{type(exc).__name__}: {exc}", "wall_s": time.perf_counter() - t0})
            state["log"].append(entry); raise
        msg = d.get("message") or {}
        raw = msg.get("content", "") or ""
        text = unfence(raw)
        try:
            gamma_mod.extract_json_from_text(text); parsed = True
        except Exception:
            parsed = False
        entry.update({"raw": raw, "unfenced": text != raw, "thinking": msg.get("thinking"), "done_reason": d.get("done_reason"),
                      "prompt_eval_count": d.get("prompt_eval_count"), "eval_count": d.get("eval_count"),
                      "total_duration_ns": d.get("total_duration"), "load_duration_ns": d.get("load_duration"),
                      "prompt_eval_duration_ns": d.get("prompt_eval_duration"), "eval_duration_ns": d.get("eval_duration"),
                      "wall_s": time.perf_counter() - t0, "json_parsed": parsed})
        entry["context_overflow_risk"] = bool((d.get("prompt_eval_count") or 0) + (d.get("eval_count") or 0) >= a.num_ctx - 8)
        state["log"].append(entry); state["calls"] += 1
        return text

    gamma_mod.LLMClient.generate = generate

    # ---- 8: flatten nested selected_fact_indices in HPC's parsed JSON (THOR's _run_gamma_once hashes each item)
    orig_extract = gamma_mod.extract_json_from_text

    def extract_json_hpc(text):
        obj = orig_extract(text)
        idxs = obj.get("selected_fact_indices") if isinstance(obj, dict) else None
        if isinstance(idxs, list) and any(isinstance(x, (list, dict)) for x in idxs):
            flat = []
            for x in idxs:
                flat.extend(x if isinstance(x, list) else ([] if isinstance(x, dict) else [x]))
            obj["selected_fact_indices"] = [x for x in flat if not isinstance(x, (list, dict))]
            state["flattened"] = state.get("flattened", 0) + 1
        return obj

    gamma_mod.extract_json_from_text = extract_json_hpc

    # ---- 1/2: HPC facts = the pool; search = the shared cross-encoder, top-k
    class _TitleView:                                     # renders as the title alone in the cross-encoder
        def __init__(self, title): self.metadata = {"title": title}; self.text = ""; self.source_doc_id = title

    def build_facts(self, example):
        return [{"idx": p.pool_index, "title": p.title, "text": p.text} for p in state["pool"]]

    def _ce_top(facts, query, top_k, title_only):
        by_idx = {p.pool_index: p for p in state["pool"]}
        docs = [(_TitleView(by_idx[f["idx"]].title) if title_only else by_idx[f["idx"]].item) for f in facts]
        t0 = time.perf_counter(); reranker.batch_size = a.ce_batch
        scores = [float(s) for s in reranker.score(query, docs)] if facts else []
        state["ce_pairs"] += len(facts); state["ce_s"] += time.perf_counter() - t0
        order = sorted(range(len(facts)), key=lambda i: (-scores[i], facts[i]["idx"]))[:top_k]
        top = [facts[i] for i in order]
        state["passes"].append({"pass": "title" if title_only else "context", "query": query,
                                "hits": [by_idx[f["idx"]].pid for f in top], "scores": [scores[i] for i in order]})
        return top, [scores[i] for i in order], [f["idx"] for f in top]

    gamma_mod.HPC.build_facts = build_facts
    gamma_mod.HPC._retrieve_topk_title_bge = lambda self, facts, core_entity, top_k=3: _ce_top(facts, core_entity, a.top_k, True)
    gamma_mod.HPC._retrieve_topk_context_bge = lambda self, facts, core_entity, top_k=3: _ce_top(facts, core_entity, a.top_k, False)
    gamma_mod.HPC._write_local_gamma_memory = lambda self, memory, call_id: ""          # 6: no memory files
    theta_mod.PFC._write_global_theta_memory = lambda self, memory, dataset_name, example_index: ""

    # ---- 5: call budget -> the rhythm controller returns "continue"
    class BudgetedRhythm(thor_rhythm.RhythmOscillation):
        def update(self, checks):
            if state["calls"] >= a.call_budget:
                self.state = thor_rhythm.STATE_CONTINUE; self.retrieval_count = 0
                state["budget_hit"] = True
                return self._snapshot("call_budget_exhausted")
            return super().update(checks)

    rows_path, rq_path = out / "baseline_rows.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rows_path.open())} if rows_path.exists() else set()
    n_items = 0; t_job = time.perf_counter()
    for ds in DATASETS:
        ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
        if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
        gamma_llm = gamma_mod.LLMClient(call_log=[], model_name=a.ollama_model, api_url="unused")
        pfc = theta_mod.PFC(dataset_name=ds, llm_client=gamma_llm, theta_llm_client=gamma_llm)
        acc = gamma_mod.ACC(dataset_name=ds)
        for i, e in enumerate(ex):
            n_items += 1; key = (ds, str(e.example_id))
            if key in done: continue
            q = str(e.question); pool = closed_pool_passages(ds, e)
            state.update({"log": [], "ce_pairs": 0, "ce_s": 0.0, "passes": [], "pool": pool, "calls": 0, "budget_hit": False,
                          "flattened": 0})
            pfc._schema = pfc._schema_question = pfc._working_memory = pfc._wm_question = pfc._global_theta_memory = None
            gamma_llm.call_log = []
            example = {"question": q, "id": str(e.example_id), "_id": str(e.example_id)}
            crash = None
            try:
                result = thor_pipeline.run_one_example(example=example, example_index=i, dataset_label=ds, theta_dataset=ds,
                                                       pfc=pfc, acc=acc, oscillator=BudgetedRhythm(imax=a.imax),
                                                       max_steps=a.max_steps)
            except requests.RequestException:
                raise                                    # serving failures stop the run (resume later)
            except Exception as exc:                     # 8: a failure inside THOR's own code
                crash = f"{type(exc).__name__}: {exc}"; result = {"predicted_answer": "", "theta_gamma_trace": {}}
            log = state["log"]
            if result.get("skipped"):
                raise RuntimeError(f"THOR skipped {key}: {result.get('skip_reason')}")
            ans = str(result.get("predicted_answer") or "").strip() or "NOT_FOUND"
            tr = result.get("theta_gamma_trace", {})
            attempts = [{"step": g.get("step_index"), "attempt": g.get("attempt"), "subquestion": g.get("refined_subquestion"),
                         "core_entity_used": g.get("core_entity_used"), "expected_type": g.get("expected_answer_type"),
                         "actual_type": g.get("actual_answer_type"), "found": (g.get("gamma_result") or {}).get("found"),
                         "answer": (g.get("gamma_result") or {}).get("answer"),
                         "selected_fact_indices": (g.get("gamma_result") or {}).get("selected_fact_indices"),
                         "checks": g.get("acc_checks"), "decision": (g.get("acc_decision") or {}).get("reason")}
                        for g in tr.get("gamma_attempts", [])]
            for r in log: r["key"] = list(key); append_jsonl(rq_path, r)
            pids = []
            for s in state["passes"]:
                pids += [x for x in s["hits"] if x not in pids]
            append_jsonl(rows_path, {
                "method": "thor", "dataset": ds, "example_id": str(e.example_id), "question": q,
                "predicted_answer": ans, "abstained": is_nf(ans), "route": "", "turns": len(attempts),
                "searches": state["passes"], "selected_pids": pids, "pool_size": len(pool),
                "budget_hit": bool(state["budget_hit"]), "llm_calls": len(log), "thor_crash": crash,
                "flattened_index_lists": state["flattened"],
                "json_unparsed_calls": sum(1 for r in log if not r.get("json_parsed")),
                "plan_history": tr.get("plan_history") or [], "executed_subquestions": tr.get("executed_subquestions"),
                "gamma_attempts": attempts, "question_schema": {k: v for k, v in (tr.get("question_schema") or {}).items()
                                                                if k not in ("raw_text", "raw_json")},
                "final": {k: v for k, v in (tr.get("theta_final") or {}).items() if k != "raw_json"},
                "cost": {"ce_pairs": state["ce_pairs"], "ce_s": state["ce_s"], "retrieval_calls": len(state["passes"]),
                         **summarize_requests(log)}})
            done.add(key)
            print(f"PROGRESS {len(done)} {ds} {e.example_id} calls={len(log)} passes={len(state['passes'])} "
                  f"budget_hit={state['budget_hit']} answer={ans[:30]!r}", flush=True)
    nr = sum(1 for _ in rows_path.open()) if rows_path.exists() else 0
    complete = nr == n_items
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nMETHOD=thor\nQUESTIONS={n_items}\nROWS={nr}\n"
                                    f"GOLD_USED=NONE\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
