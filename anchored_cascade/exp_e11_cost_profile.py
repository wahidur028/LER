"""E11a — micro-benchmark: what does a longer prompt actually cost?

The aggregate runs conflate three things: prompt length, generation length and the reranker. This
isolates prompt length. It sends synthetic prompts of controlled token length to the reader and
measures, for each length, the GPU memory the serving process holds, the time to first token
(prefill, which scales with prompt length) and the total latency. It also varies the configured
context window at fixed prompt length, to separate "memory reserved by configuration" from "memory
used by content".

Two things the manuscript needs from this:
  * whether long context costs MEMORY (reserved by num_ctx) or TIME (prefill compute), and
  * the per-token prefill cost, so aggregate token counts can be converted into seconds.

    python exp_e11_cost_profile.py --out reports/exp_e11_cost_profile --model gemma4:latest
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import time
from pathlib import Path

import requests

# Prompt-cache defeat: every prompt must be unique, or the server reuses a cached KV prefix and
# prefill time appears flat regardless of length. Content is generated from a seeded RNG per call.
_WORDS = ("parliament provision statute amendment tribunal covenant appellant respondent clause "
          "schedule enactment repeal proviso recital jurisdiction remittal affidavit deponent "
          "indenture chattel easement covenantor lessee bailment tortfeasor quantum estoppel").split()


def unique_text(n_words: int, rng) -> str:
    return " ".join(rng.choice(_WORDS) for _ in range(n_words))


def device_mb() -> float:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return float("nan")


def settle(url: str, model: str, num_ctx: int | None, pause: float = 6.0) -> None:
    """Changing num_ctx makes the server reload the model. Warm it at this setting, then wait for
    allocation to stabilise, so the memory reading belongs to the configuration under test."""
    try:
        call(model, url, "Reply READY", num_ctx)
    except Exception:
        pass
    time.sleep(pause)


def call(model: str, url: str, prompt: str, num_ctx: int | None, timeout: int = 900) -> dict:
    opts = {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": 42, "num_predict": 16}
    if num_ctx:
        opts["num_ctx"] = num_ctx
    t0 = time.perf_counter()
    r = requests.post(f"{url}/api/chat",
                      json={"model": model, "stream": False,
                            "messages": [{"role": "user", "content": prompt}], "options": opts},
                      timeout=timeout)
    r.raise_for_status()
    wall = time.perf_counter() - t0
    d = r.json()
    ns = lambda k: (d.get(k) or 0) / 1e9
    return {"wall_s": wall,
            "prompt_tokens": d.get("prompt_eval_count") or 0,
            "completion_tokens": d.get("eval_count") or 0,
            "prefill_s": ns("prompt_eval_duration"),
            "decode_s": ns("eval_duration"),
            "load_s": ns("load_duration"),
            "total_s": ns("total_duration")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--model", default="gemma4:latest")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--require-idle", action="store_true",
                    help="refuse to run while another GPU job is active")
    a = ap.parse_args()
    out = a.out
    out.mkdir(parents=True, exist_ok=True)

    if a.require_idle:
        import subprocess as _sp
        busy = _sp.run(["pgrep", "-f", "backbone_runner.py|cascade_runner.py|opendomain_runner.py"],
                       capture_output=True, text=True)
        if busy.stdout.strip():
            raise SystemExit("ERROR: another GPU job is running; timings would be contaminated. "
                             "Wait for it to finish, or drop --require-idle to accept noise.")
    # warm the model so load time is excluded
    call(a.model, a.url, "Reply READY", None)
    time.sleep(3)
    base_mb = device_mb()
    print(f"model {a.model} resident; device memory with model loaded: {base_mb:.0f} MiB\n")

    results = {"model": a.model, "baseline_device_mb": base_mb, "length_sweep": [], "ctx_sweep": []}

    # ---- A. prompt length at the server's default context window ------------------------------
    print("A. prompt length vs cost (default context window)")
    print(f"  {'target words':>13} {'prompt tok':>11} {'prefill s':>10} {'decode s':>9} "
          f"{'wall s':>8} {'device MiB':>11} {'ms/1k prompt tok':>17}")
    import random as _rnd
    for words in (100, 400, 1000, 2000, 4000, 8000):
        runs = []
        for rep in range(a.repeats):
            rng = _rnd.Random(hash((words, rep)) & 0xFFFFFFFF)
            prompt = (f"Document {rng.randrange(10**9)}. Answer in one word: what is this about?\n\n"
                      + unique_text(words, rng))
            runs.append(call(a.model, a.url, prompt, None))
        mb = device_mb()
        pt = statistics.median(r["prompt_tokens"] for r in runs)
        pf = statistics.median(r["prefill_s"] for r in runs)
        dc = statistics.median(r["decode_s"] for r in runs)
        wl = statistics.median(r["wall_s"] for r in runs)
        per1k = pf / max(pt, 1) * 1000 * 1000
        print(f"  {words:13d} {pt:11.0f} {pf:10.3f} {dc:9.3f} {wl:8.3f} {mb:11.0f} {per1k:17.1f}")
        results["length_sweep"].append({"target_words": words, "prompt_tokens": pt,
                                        "prefill_s": pf, "decode_s": dc, "wall_s": wl,
                                        "device_mb": mb, "ms_per_1k_prompt_tokens": per1k})

    # ---- B. configured context window at a fixed short prompt ----------------------------------
    print("\nB. configured context window vs memory (prompt held at ~1k tokens)")
    print(f"  {'num_ctx':>9} {'prompt tok':>11} {'prefill s':>10} {'wall s':>8} {'device MiB':>11} "
          f"{'delta vs 4k':>12}")
    first = None
    for ctx in (4096, 8192, 32768, 131072):
        settle(a.url, a.model, ctx)          # reload at this window, then let memory stabilise
        try:
            runs = []
            for rep in range(a.repeats):
                rng = _rnd.Random(hash((ctx, rep)) & 0xFFFFFFFF)
                prompt = (f"Document {rng.randrange(10**9)}. Answer in one word: what is this about?"
                          f"\n\n" + unique_text(950, rng))
                runs.append(call(a.model, a.url, prompt, ctx))
        except Exception as exc:
            print(f"  {ctx:9d}  failed: {type(exc).__name__}")
            continue
        mb = max(device_mb() for _ in range(3))
        first = mb if first is None else first
        pt = statistics.median(r["prompt_tokens"] for r in runs)
        pf = statistics.median(r["prefill_s"] for r in runs)
        wl = statistics.median(r["wall_s"] for r in runs)
        print(f"  {ctx:9d} {pt:11.0f} {pf:10.3f} {wl:8.3f} {mb:11.0f} {mb - first:+12.0f}")
        results["ctx_sweep"].append({"num_ctx": ctx, "prompt_tokens": pt, "prefill_s": pf,
                                     "wall_s": wl, "device_mb": mb, "delta_mb": mb - first})

    # ---- interpretation -------------------------------------------------------------------------
    ls = results["length_sweep"]
    cs = results["ctx_sweep"]
    print("\nINTERPRETATION")
    if len(ls) >= 2:
        lo, hi = ls[0], ls[-1]
        dtok = hi["prompt_tokens"] - lo["prompt_tokens"]
        dpf = hi["prefill_s"] - lo["prefill_s"]
        dmb = hi["device_mb"] - lo["device_mb"]
        print(f"  prompt length {lo['prompt_tokens']:.0f} -> {hi['prompt_tokens']:.0f} tokens "
              f"({dtok:+.0f}):")
        print(f"    prefill time {lo['prefill_s']:.3f}s -> {hi['prefill_s']:.3f}s ({dpf:+.3f}s), "
              f"i.e. {dpf / max(dtok, 1) * 1e6:.1f} microseconds per extra prompt token")
        print(f"    device memory {dmb:+.0f} MiB")
        print("    -> longer prompts cost TIME, not memory."
              if abs(dmb) < 500 else "    -> longer prompts also cost memory.")
    if len(cs) >= 2:
        span = max(c["device_mb"] for c in cs) - min(c["device_mb"] for c in cs)
        print(f"  configured window 4k -> 131k changes device memory by {span:.0f} MiB")
        print("    -> memory is reserved by the configured window, independent of what the prompt uses."
              if span > 500 else "    -> the window setting does not change resident memory here.")
    (out / "e11a_micro_benchmark.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nwritten -> {out / 'e11a_micro_benchmark.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
