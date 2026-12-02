from __future__ import annotations

import inspect
from typing import Any

from ..schemas import EvidenceItem, SearchState


_RERANKER_CACHE = {}


def _ev_key(ev: EvidenceItem) -> str:
    return str(ev.source_doc_id or ev.evidence_id).strip().lower()


def _evidence_text(ev: EvidenceItem) -> str:
    meta = ev.metadata or {}
    title = str(meta.get("title_clean") or meta.get("title") or ev.source_doc_id or "").strip()
    body = str(ev.text or "").strip()
    if title and body:
        return f"{title}. {body}"
    return title or body


def _normalize(vals: list[float]) -> list[float]:
    if not vals:
        return []
    lo, hi = min(vals), max(vals)
    if abs(hi - lo) < 1e-12:
        return [1.0 for _ in vals]
    return [(v - lo) / (hi - lo) for v in vals]


def _make_state(selected: list[EvidenceItem], feasible: bool = True, notes: dict[str, Any] | None = None):
    kwargs = dict(
        selected=selected,
        coverage_scores={},
        support_graph_components=0,
        bridge_score=0.0,
        theme_score=0.0,
        episodic_score=0.0,
        redundancy_score=0.0,
        total_cost=0.0,
        feasible=feasible,
        state_value=0.0,
        notes=notes or {},
    )

    sig = inspect.signature(SearchState)
    allowed = set(sig.parameters.keys())
    filtered = {k: v for k, v in kwargs.items() if k in allowed}
    return SearchState(**filtered)


def _dedup(items: list[EvidenceItem]) -> list[EvidenceItem]:
    best = {}
    for ev in items:
        k = _ev_key(ev)
        score = (
            float(getattr(ev, "score_sparse", 0.0))
            + float(getattr(ev, "score_semantic", 0.0))
            + float(getattr(ev, "score_theme", 0.0))
            + float(getattr(ev, "score_episode", 0.0))
        )
        old = best.get(k)
        if old is None:
            best[k] = ev
        else:
            old_score = (
                float(getattr(old, "score_sparse", 0.0))
                + float(getattr(old, "score_semantic", 0.0))
                + float(getattr(old, "score_theme", 0.0))
                + float(getattr(old, "score_episode", 0.0))
            )
            if score > old_score:
                best[k] = ev
    return list(best.values())


def run_direct_baseline(pipeline, question: str, mode: str):
    ctx = pipeline.build_context(question)

    pipeline_settings = getattr(pipeline, "pipeline_settings", None)
    runtime_settings = getattr(pipeline, "runtime_settings", None)

    final_top_k = int(getattr(pipeline_settings, "max_evidence", 4))
    candidate_top_k = int(getattr(runtime_settings, "baseline_candidate_top_k", 20))
    candidate_top_k = max(candidate_top_k, final_top_k)

    if mode == "bm25":
        selected = pipeline.sparse.search(question, top_k=final_top_k)
        for ev in selected:
            ev.retriever_source = "bm25"
            ev.metadata = dict(ev.metadata or {})
            ev.metadata["baseline_mode"] = "bm25"
        return ctx, _make_state(
            selected,
            notes={"baseline_mode": "bm25", "final_top_k": final_top_k},
        )

    if mode == "dense":
        selected = pipeline.semantic.search(question, top_k=final_top_k)
        for ev in selected:
            ev.retriever_source = "bge_dense"
            ev.metadata = dict(ev.metadata or {})
            ev.metadata["baseline_mode"] = "dense"
        return ctx, _make_state(
            selected,
            notes={"baseline_mode": "dense", "final_top_k": final_top_k},
        )

    if mode == "hybrid":
        sparse = pipeline.sparse.search(question, top_k=candidate_top_k)
        dense = pipeline.semantic.search(question, top_k=candidate_top_k)

        pool = {}
        for ev in sparse + dense:
            pool.setdefault(_ev_key(ev), ev)

        keys = list(pool.keys())
        sparse_raw = { _ev_key(ev): float(getattr(ev, "score_sparse", 0.0)) for ev in sparse }
        dense_raw = { _ev_key(ev): float(getattr(ev, "score_semantic", 0.0)) for ev in dense }

        sparse_norm = _normalize([sparse_raw.get(k, 0.0) for k in keys])
        dense_norm = _normalize([dense_raw.get(k, 0.0) for k in keys])

        alpha = float(getattr(runtime_settings, "hybrid_alpha", 0.5))

        ranked = []
        for k, sn, dn in zip(keys, sparse_norm, dense_norm):
            score = alpha * dn + (1.0 - alpha) * sn
            ev = pool[k]
            ev.retriever_source = "bge_m3_hybrid"
            ev.metadata = dict(ev.metadata or {})
            ev.metadata["baseline_mode"] = "hybrid"
            ev.metadata["hybrid_score"] = float(score)
            ev.metadata["hybrid_alpha"] = float(alpha)
            ev.metadata["sparse_score_norm"] = float(sn)
            ev.metadata["dense_score_norm"] = float(dn)
            ranked.append((score, ev))

        ranked.sort(key=lambda x: x[0], reverse=True)
        selected = [ev for _, ev in ranked[:final_top_k]]

        return ctx, _make_state(
            selected,
            notes={
                "baseline_mode": "hybrid",
                "final_top_k": final_top_k,
                "candidate_top_k": candidate_top_k,
                "hybrid_alpha": alpha,
            },
        )

    raise ValueError(f"Unknown direct baseline mode: {mode}")


class ManualCrossEncoderReranker:
    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        device: str | None = None,
        batch_size: int = 8,
        max_length: int = 512,
    ):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.model_name = model_name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.batch_size = int(batch_size)
        self.max_length = int(max_length)

        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
        self.model.to(self.device)
        self.model.eval()

    def score(self, question: str, docs: list[EvidenceItem]) -> list[float]:
        import torch

        texts = [_evidence_text(ev) for ev in docs]
        scores = []

        with torch.no_grad():
            for start in range(0, len(texts), self.batch_size):
                batch_texts = texts[start:start + self.batch_size]
                pairs = [(question, t) for t in batch_texts]

                batch = self.tokenizer(
                    pairs,
                    padding=True,
                    truncation=True,
                    max_length=self.max_length,
                    return_tensors="pt",
                )
                batch = {k: v.to(self.device) for k, v in batch.items()}

                logits = self.model(**batch).logits
                if logits.ndim == 2 and logits.shape[-1] > 1:
                    vals = logits[:, -1]
                else:
                    vals = logits.view(-1)

                scores.extend([float(x) for x in vals.detach().cpu().tolist()])

        return scores


def _get_reranker(runtime_settings) -> ManualCrossEncoderReranker:
    model_name = getattr(runtime_settings, "reranker_model_name", "BAAI/bge-reranker-v2-m3")
    device = getattr(runtime_settings, "reranker_device", None) or getattr(runtime_settings, "dense_device", None)
    batch_size = int(getattr(runtime_settings, "reranker_batch_size", 8))
    max_length = int(getattr(runtime_settings, "reranker_max_length", 512))

    key = (model_name, device, batch_size, max_length)

    if key not in _RERANKER_CACHE:
        _RERANKER_CACHE[key] = ManualCrossEncoderReranker(
            model_name=model_name,
            device=device,
            batch_size=batch_size,
            max_length=max_length,
        )

    return _RERANKER_CACHE[key]


def run_rerank_baseline(pipeline, question: str, mode: str):
    ctx = pipeline.build_context(question)

    pipeline_settings = getattr(pipeline, "pipeline_settings", None)
    runtime_settings = getattr(pipeline, "runtime_settings", None)

    final_top_k = int(getattr(pipeline_settings, "max_evidence", 4))
    candidate_top_k = int(getattr(runtime_settings, "rerank_candidate_top_k", 20))
    candidate_top_k = max(candidate_top_k, final_top_k)

    if mode == "bm25_rerank":
        candidates = pipeline.sparse.search(question, top_k=candidate_top_k)
        baseline_name = "bm25_rerank"

    elif mode == "dense_rerank":
        candidates = pipeline.semantic.search(question, top_k=candidate_top_k)
        baseline_name = "bge_dense_rerank"

    elif mode == "hybrid_rerank":
        sparse = pipeline.sparse.search(question, top_k=candidate_top_k)
        dense = pipeline.semantic.search(question, top_k=candidate_top_k)
        candidates = _dedup(sparse + dense)
        baseline_name = "bge_m3_hybrid_rerank"

    else:
        raise ValueError(f"Unknown rerank mode: {mode}")

    candidates = _dedup(candidates)

    if not candidates:
        return ctx, _make_state(
            [],
            feasible=False,
            notes={
                "baseline_mode": baseline_name,
                "rerank_empty": True,
                "candidate_top_k": candidate_top_k,
                "final_top_k": final_top_k,
            },
        )

    reranker = _get_reranker(runtime_settings)
    scores = reranker.score(question, candidates)

    ranked = []
    for i, (ev, score) in enumerate(zip(candidates, scores), start=1):
        ev.retriever_source = baseline_name
        ev.metadata = dict(ev.metadata or {})
        ev.metadata["baseline_mode"] = baseline_name
        ev.metadata["reranker_score"] = float(score)
        ev.metadata["rerank_candidate_rank"] = i
        ev.metadata["rerank_candidate_top_k"] = int(candidate_top_k)
        ev.metadata["reranker_model"] = getattr(runtime_settings, "reranker_model_name", "BAAI/bge-reranker-v2-m3")
        ranked.append((float(score), ev))

    ranked.sort(key=lambda x: x[0], reverse=True)
    selected = [ev for _, ev in ranked[:final_top_k]]

    return ctx, _make_state(
        selected,
        feasible=True,
        notes={
            "baseline_mode": baseline_name,
            "candidate_top_k": candidate_top_k,
            "final_top_k": final_top_k,
            "reranker_model": getattr(runtime_settings, "reranker_model_name", "BAAI/bge-reranker-v2-m3"),
        },
    )
