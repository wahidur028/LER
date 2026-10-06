"""Search-o1 (Li et al., EMNLP 2025), adapted to the closed-pool matched comparison of the LER-v2.0 rerun.

Official algorithm, prompts and settings for multi-hop QA (prompts in vendor/search_o1/prompts.py, verbatim from
github.com/RUC-NLPIR/Search-o1 commit c76a700, MIT License; settings from scripts/run_search_o1.py:
MAX_SEARCH_LIMIT=10, MAX_TURN=15, top_k=10 documents, max_doc_len=3000, max_tokens=8192):
  prompt = get_multiqa_search_o1_instruction + get_task_instruction_openqa (non-QwQ form). The model reasons; when
  it writes <|begin_search_query|> q <|end_search_query|>, generation stops (the stop tag is kept). A new query
  under the limit is searched (top_k documents), and a Reason-in-Documents call (get_webpage_to_reasonchain_
  instruction with the official truncated previous reasoning) extracts "**Final Information**", which is inserted
  as <|begin_search_result|>...<|end_search_result|>; the model continues. Past the limit, or on a repeated query,
  the official refusal message is inserted instead. The run ends when an output has no new query, or after
  MAX_TURN turns. Answer = extract_answer(output, mode="qa") (the last \\boxed{}).

Adaptations (fixed before any run; the same matched design as the IRCoT and Adaptive-RAG adaptation):
  1. Search = the backbone cross-encoder over the question's own pool, top_k by (-score, pool index), instead of
     Bing. Every policy in the comparison uses this retriever and pool. A document is {"id", "title", "context"},
     with context = passage text clipped at 2*max_doc_len (the official fallback); pool passages have no URL,
     site or snippet.
  2. Same reader as every other run: gemma4:latest at the pinned digest, greedy decoding for every call
     (temperature 0, top_p 1, top_k 1, seed 42), window 32,768. The official run samples.
  3. Continuing the reasoning after a search result: --continuation prefill sends the accumulated reasoning as a
     final assistant message to continue (the official single-sequence form); --continuation turns returns each
     result as a new user turn. --think sets the reader's thinking mode. Both are chosen on the live smoke test
     before the full run and recorded in the manifest.
  4. No \\boxed{} answer -> NOT_FOUND, counted as an abstention.
Every call, query, retrieved pid and extracted information is logged in full. Gold is never read.

    python tkde_validation/searcho1_v2_runner.py --root . --dataset-file hotpotqa=... (x3) --out ...
"""
from __future__ import annotations
import argparse, json, platform, re, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE / "vendor" / "search_o1"))
from v2_common import (METHOD_VERSION, Recorder, append_jsonl, ce_rank, closed_pool_passages, is_nf,  # noqa: E402
                       sha_file, sha_text, summarize_requests)
from prompts import (extract_answer, get_multiqa_search_o1_instruction, get_task_instruction_openqa,  # noqa: E402
                     get_webpage_to_reasonchain_instruction)

DATASETS = ("hotpotqa", "2wiki", "musique")
BEGIN_SEARCH_QUERY, END_SEARCH_QUERY = "<|begin_search_query|>", "<|end_search_query|>"
BEGIN_SEARCH_RESULT, END_SEARCH_RESULT = "<|begin_search_result|>", "<|end_search_result|>"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    p.add_argument("--dataset-file", action="append", default=[], help="DATASET=PATH (all three required)")
    p.add_argument("--max-search-limit", type=int, default=10); p.add_argument("--max-turn", type=int, default=15)
    p.add_argument("--top-k", type=int, default=10); p.add_argument("--max-doc-len", type=int, default=3000)
    p.add_argument("--max-tokens", type=int, default=8192)
    p.add_argument("--continuation", choices=["prefill", "turns"], required=True)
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


def extract_between(text: str, start_tag: str, end_tag: str):          # official (run_search_o1.py)
    matches = re.findall(re.escape(start_tag) + r"(.*?)" + re.escape(end_tag), text, flags=re.DOTALL)
    return matches[-1].strip() if matches else None


def truncated_prev_reasoning(output: str) -> str:                       # official (run_search_o1.py), unchanged
    all_reasoning_steps = output.replace('\n\n', '\n').split("\n")
    truncated = ""
    for i, step in enumerate(all_reasoning_steps):
        truncated += f"Step {i + 1}: {step}\n\n"
    prev_steps = truncated.split('\n\n')
    if len(prev_steps) <= 5:
        truncated = '\n\n'.join(prev_steps)
    else:
        truncated = ''
        for i, step in enumerate(prev_steps):
            if i == 0 or i >= len(prev_steps) - 4 or BEGIN_SEARCH_QUERY in step or BEGIN_SEARCH_RESULT in step:
                truncated += step + '\n\n'
            else:
                if truncated[-len('\n\n...\n\n'):] != '\n\n...\n\n':
                    truncated += '...\n\n'
    return truncated.strip('\n')


def main() -> int:
    a = parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    files = dict(x.split("=", 1) for x in a.dataset_file)
    files = {ds: (Path(p) if Path(p).is_absolute() else root / p) for ds, p in files.items()}
    assert set(files) == set(DATASETS), f"need --dataset-file for {DATASETS}"
    import requests
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker

    code = [HERE / "searcho1_v2_runner.py", HERE / "v2_common.py", HERE / "vendor/search_o1/prompts.py"]
    config = {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(a).items() if k not in ("root", "out")}
    src = {"config": config, "code": {str(p.relative_to(root)): sha_file(p) for p in code},
           "inputs": {ds: sha_file(f) for ds, f in files.items()}, "method_version": METHOD_VERSION}
    fp = sha_text(json.dumps(src, sort_keys=True)); mp = out / "run_manifest.json"
    if mp.exists() and json.loads(mp.read_text()).get("fingerprint") != fp:
        print("REFUSING TO RESUME: fingerprint differs", file=sys.stderr); return 4
    digest = Recorder(a.num_ctx, a.expected_digest, a.ollama_base_url, a.ollama_model).check_digest()
    if not mp.exists():
        mp.write_text(json.dumps({"schema_version": "ler_tkde_validation.searcho1_v2_manifest.v1", "fingerprint": fp, **src,
                                  "model_digest": digest, "gold_use": "none", "method": "search_o1",
                                  "official_source": "github.com/RUC-NLPIR/Search-o1 commit c76a700 (MIT)",
                                  "retriever": "the backbone cross-encoder over the question's pool (passage identity)",
                                  "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": sys.version,
                                  "platform": platform.platform()}, indent=2, sort_keys=True))
    reranker = ManualCrossEncoderReranker(model_name=str(root / a.reranker_model), device=a.device, batch_size=a.ce_batch)
    invocation = time.strftime("%Y%m%dT%H%M%S") + f"-{__import__('os').getpid()}"; seq = [0]; lock = threading.Lock()

    def chat(messages: list[dict], log: list, role: str, stop: list[str] | None = None) -> str:
        """One logged request with the pinned greedy options (same fields as v2_common.Recorder)."""
        opts = {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": 42, "num_ctx": a.num_ctx, "num_predict": a.max_tokens}
        if stop: opts["stop"] = stop
        body = {"model": a.ollama_model, "messages": messages, "stream": False, "options": opts}
        if a.think != "default": body["think"] = a.think == "true"
        with lock:
            seq[0] += 1; rid = f"{invocation}-{seq[0]}"
        prompt = json.dumps(messages, ensure_ascii=False)
        entry = {"request_id": rid, "model": a.ollama_model, "prompt": prompt, "prompt_sha256": sha_text(prompt), "system": "",
                 "options": opts, "think": a.think, "role": role}
        t0 = time.perf_counter()
        try:
            r = requests.post(f"{a.ollama_base_url}/api/chat", json=body, timeout=900); r.raise_for_status(); d = r.json()
        except Exception as exc:
            entry.update({"error": f"{type(exc).__name__}: {exc}", "wall_s": time.perf_counter() - t0}); log.append(entry); raise
        msg = d.get("message") or {}
        entry.update({"raw": msg.get("content", ""), "thinking": msg.get("thinking"), "done_reason": d.get("done_reason"),
                      "prompt_eval_count": d.get("prompt_eval_count"), "eval_count": d.get("eval_count"),
                      "total_duration_ns": d.get("total_duration"), "load_duration_ns": d.get("load_duration"),
                      "prompt_eval_duration_ns": d.get("prompt_eval_duration"), "eval_duration_ns": d.get("eval_duration"),
                      "wall_s": time.perf_counter() - t0})
        entry["context_overflow_risk"] = bool((d.get("prompt_eval_count") or 0) + (d.get("eval_count") or 0) >= a.num_ctx - 8)
        log.append(entry)
        return msg.get("content", "") or ""

    rows_path, rq_path = out / "baseline_rows.jsonl", out / "requests.jsonl"
    done = {(r["dataset"], r["example_id"]) for r in map(json.loads, rows_path.open())} if rows_path.exists() else set()
    n_items = 0; t_job = time.perf_counter()
    instruction = get_multiqa_search_o1_instruction(a.max_search_limit)
    for ds in DATASETS:
        ex = load_benchmark(ds, files[ds], limit=None, seed=42, shuffle=False)
        if a.limit_per_dataset: ex = ex[: a.limit_per_dataset]
        for e in ex:
            n_items += 1; key = (ds, str(e.example_id))
            if key in done: continue
            q = str(e.question); pool = closed_pool_passages(ds, e)
            log, searches, ce = [], [], {"pairs": 0, "s": 0.0}
            user = {"role": "user", "content": instruction + get_task_instruction_openqa(q)}
            output, turns_msgs = "", []            # output: the official single sequence; turns_msgs: the turn form
            executed, search_count, turn, finished = set(), 0, 0, False
            while not finished and turn < a.max_turn:
                turn += 1
                if a.continuation == "prefill":
                    msgs = [user] + ([{"role": "assistant", "content": output}] if output else [])
                else:
                    msgs = [user] + turns_msgs
                text = chat(msgs, log, "search_o1_reason", stop=[END_SEARCH_QUERY])
                tail = text.rsplit(BEGIN_SEARCH_QUERY, 1)
                if len(tail) == 2 and END_SEARCH_QUERY not in tail[1]:
                    text += END_SEARCH_QUERY                 # Ollama drops the stop string; official keeps it
                output += text
                if a.continuation == "turns": turns_msgs.append({"role": "assistant", "content": text})
                query = extract_between(text, BEGIN_SEARCH_QUERY, END_SEARCH_QUERY)
                if query and output.rstrip().endswith(END_SEARCH_QUERY):
                    if search_count < a.max_search_limit and query not in executed:
                        t0 = time.perf_counter(); ranking = ce_rank(reranker, query, pool, a.ce_batch)
                        ce["pairs"] += len(pool); ce["s"] += time.perf_counter() - t0
                        hits = [p for p, _ in ranking[: a.top_k]]
                        docs = ""
                        for i, p in enumerate(hits):
                            docs += f"**Web Page {i + 1}:**\n"
                            docs += json.dumps({"id": i + 1, "title": p.title, "context": p.text[: a.max_doc_len * 2]},
                                               ensure_ascii=False, indent=2) + "\n"
                        prev = truncated_prev_reasoning(output)
                        raw = chat([{"role": "user", "content": get_webpage_to_reasonchain_instruction(prev, query, docs)}],
                                   log, "search_o1_reason_in_documents")
                        info = extract_answer(raw, mode="infogen")
                        append = f"\n\n{BEGIN_SEARCH_RESULT}{info}{END_SEARCH_RESULT}\n\n"
                        search_count += 1; executed.add(query)
                        searches.append({"query": query, "hits": [p.pid for p in hits], "final_information": info})
                    elif search_count >= a.max_search_limit:
                        append = f"\n{BEGIN_SEARCH_RESULT}\nThe maximum search limit is exceeded. You are not allowed to search.\n{END_SEARCH_RESULT}\n"
                        searches.append({"query": query, "refused": "limit"})
                    else:
                        append = f"\n{BEGIN_SEARCH_RESULT}\nYou have searched this query. Please refer to previous results.\n{END_SEARCH_RESULT}\n"
                        searches.append({"query": query, "refused": "repeated"})
                    output += append
                    if a.continuation == "turns": turns_msgs.append({"role": "user", "content": append.strip()})
                else:
                    finished = True
            boxed = extract_answer(output, mode="qa")
            ans = str(boxed).strip() or "NOT_FOUND"
            for r in log: r["key"] = list(key); append_jsonl(rq_path, r)
            pids = []
            for s in searches:
                pids += [x for x in s.get("hits", []) if x not in pids]
            append_jsonl(rows_path, {"method": "search_o1", "dataset": ds, "example_id": str(e.example_id), "question": q,
                                     "predicted_answer": ans, "abstained": is_nf(ans), "route": "", "turns": turn,
                                     "finished": finished, "searches": searches, "output": output, "selected_pids": pids,
                                     "pool_size": len(pool),
                                     "cost": {"ce_pairs": ce["pairs"], "ce_s": ce["s"],
                                              "retrieval_calls": sum(1 for s in searches if "hits" in s), **summarize_requests(log)}})
            done.add(key)
            print(f"PROGRESS {len(done)} {ds} {e.example_id} turns={turn} searches={len(searches)} answer={ans[:30]!r}", flush=True)
    nr = sum(1 for _ in rows_path.open()) if rows_path.exists() else 0
    complete = nr == n_items
    (out / "status.txt").write_text(f"STATUS={'COMPLETE' if complete else 'INCOMPLETE'}\nMETHOD=search_o1\nQUESTIONS={n_items}\nROWS={nr}\n"
                                    f"GOLD_USED=NONE\nJOB_WALL_S_THIS_INVOCATION={time.perf_counter() - t_job:.1f}\n"
                                    f"FINISHED={time.strftime('%Y-%m-%dT%H:%M:%S%z')}\n")
    print((out / "status.txt").read_text()); return 0 if complete else 3


if __name__ == "__main__":
    raise SystemExit(main())
