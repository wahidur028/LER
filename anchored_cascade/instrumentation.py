"""Cost instrumentation shared by every runner: tokens, calls, GPU memory, wall-clock.

Token counts come from Ollama's own accounting (`prompt_eval_count`, `eval_count`) rather than an
estimate, so the efficiency numbers are exact. The archived `OllamaClient.generate` returns only the
message content, so we patch it to record the full response's counters into a process-local accumulator.
The patch is transparent: the return value is unchanged, so the legacy AnswerAgent is instrumented too.

    with Cost() as c:
        ...run one question...
    row.update(c.snapshot())
"""
from __future__ import annotations

import contextlib
import time
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class Cost:
    """Accumulates the cost of one question. Reusable; call reset() between questions."""
    retrieval_calls: int = 0
    generation_calls: int = 0
    cross_encoder_pairs: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    prompt_chars: int = 0
    latency_ms: float = 0.0
    _t0: float = field(default=0.0, repr=False)

    def reset(self) -> None:
        self.retrieval_calls = self.generation_calls = self.cross_encoder_pairs = 0
        self.prompt_tokens = self.completion_tokens = self.prompt_chars = 0
        self.latency_ms = 0.0

    def __enter__(self) -> "Cost":
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.latency_ms += (time.perf_counter() - self._t0) * 1000.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def snapshot(self, prefix: str = "") -> dict:
        p = prefix
        return {f"{p}retrieval_calls": self.retrieval_calls,
                f"{p}generation_calls": self.generation_calls,
                f"{p}cross_encoder_pairs": self.cross_encoder_pairs,
                f"{p}prompt_tokens": self.prompt_tokens,
                f"{p}completion_tokens": self.completion_tokens,
                f"{p}total_tokens": self.total_tokens,
                f"{p}prompt_chars": self.prompt_chars,
                f"{p}latency_ms": self.latency_ms}


# --------------------------------------------------------------------------- Ollama token capture
_ACTIVE: list[Cost] = []          # innermost-last stack of accumulators to credit
_NUM_CTX: int | None = None       # served context window to request from Ollama, None = server default


def set_num_ctx(n: int | None) -> None:
    """Ask Ollama for a specific context window on every subsequent generate call.

    Ollama's default here is 32768 while gemma4 natively supports 131072 and qwen3 262144, so this
    is the knob that actually tests "give the model a bigger context window".
    """
    global _NUM_CTX
    _NUM_CTX = int(n) if n else None


@contextlib.contextmanager
def count_generation(cost: Cost) -> Iterator[None]:
    """Route every OllamaClient.generate call inside this block into `cost`, with token counts.

    Patches the class once and keeps a stack, so nesting is safe and the legacy AnswerAgent — which
    constructs its own client internally — is instrumented without touching the archived source.
    """
    try:
        from cessa_phase1.llm.ollama_client import OllamaClient
    except Exception:
        yield
        return

    if not hasattr(OllamaClient, "_cost_patched"):
        original = OllamaClient.generate

        def generate(self, prompt: str, system: str = "", seed: int = 42):  # noqa: ANN001
            import requests
            messages = ([{"role": "system", "content": system}] if system else []) + \
                       [{"role": "user", "content": prompt}]
            resp = requests.post(
                f"{self.base_url}/api/chat",
                json={"model": self.model, "messages": messages, "stream": False,
                      "options": ({"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": int(seed)}
                                  | ({"num_ctx": _NUM_CTX} if _NUM_CTX else {}))},
                timeout=self.timeout)
            resp.raise_for_status()
            payload = resp.json()
            if _ACTIVE:
                c = _ACTIVE[-1]
                c.generation_calls += 1
                c.prompt_tokens += int(payload.get("prompt_eval_count") or 0)
                c.completion_tokens += int(payload.get("eval_count") or 0)
                c.prompt_chars += len(prompt) + len(system)
            return payload["message"]["content"]

        generate.__doc__ = (original.__doc__ or "") + "\n(instrumented: records tokens into Cost)"
        OllamaClient.generate = generate
        OllamaClient._cost_patched = True      # type: ignore[attr-defined]

    _ACTIVE.append(cost)
    try:
        yield
    finally:
        _ACTIVE.pop()


@contextlib.contextmanager
def count_retrieval(pipeline: Any, cost: Cost) -> Iterator[None]:
    """Count calls to the pipeline's sparse and semantic search backends."""
    patched, seen = [], set()
    for name in ("sparse", "semantic"):
        backend = getattr(pipeline, name, None)
        if backend is None or id(backend) in seen or not hasattr(backend, "search"):
            continue
        seen.add(id(backend))
        original = backend.search

        def counted(*a: Any, _original=original, **k: Any):
            cost.retrieval_calls += 1
            return _original(*a, **k)
        backend.search = counted
        patched.append((backend, original))
    try:
        yield
    finally:
        for backend, original in patched:
            backend.search = original


@contextlib.contextmanager
def count_reranker(reranker: Any, cost: Cost) -> Iterator[None]:
    """Count (query, document) pairs scored by a cross-encoder."""
    if reranker is None or not hasattr(reranker, "score"):
        yield
        return
    original = reranker.score

    def counted(question: str, docs: list, *a: Any, **k: Any):
        cost.cross_encoder_pairs += len(docs)
        return original(question, docs, *a, **k)
    reranker.score = counted
    try:
        yield
    finally:
        reranker.score = original


# --------------------------------------------------------------------------- GPU memory
def gpu_memory_mb() -> dict:
    """Peak and current allocated/reserved GPU memory for this process, plus device-wide usage.

    Torch counters cover the reranker and any local model; the device-wide figure also captures the
    Ollama server, which is a separate process.
    """
    out = {}
    try:
        import torch
        if torch.cuda.is_available():
            out["torch_peak_alloc_mb"] = torch.cuda.max_memory_allocated() / 2**20
            out["torch_peak_reserved_mb"] = torch.cuda.max_memory_reserved() / 2**20
            out["torch_current_alloc_mb"] = torch.cuda.memory_allocated() / 2**20
    except Exception:
        pass
    try:
        import subprocess
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15)
        if r.returncode == 0 and r.stdout.strip():
            used, total = r.stdout.strip().splitlines()[0].split(",")
            out["device_used_mb"] = float(used)
            out["device_total_mb"] = float(total)
    except Exception:
        pass
    return out


def reset_gpu_peak() -> None:
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
    except Exception:
        pass
