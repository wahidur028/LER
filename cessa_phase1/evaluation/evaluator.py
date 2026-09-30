from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..agents.answer_agent import AnswerAgent
from ..agents.critic_agent import CriticAgent
from ..orchestration.pipeline import CESSAPipeline
from ..schemas import BenchmarkExample, EvidenceItem, SearchState
from ..utils import print_block
from .metrics_answer import aggregate_answer_metrics, answer_metrics
from .metrics_constraints import aggregate_constraint_metrics, constraint_metrics
from .metrics_retrieval import aggregate_retrieval_metrics, retrieval_metrics

try:
    from tqdm.auto import tqdm as _recover_tqdm
except Exception:
    def _recover_tqdm(iterable, *args, **kwargs):
        return iterable

from .standard_retrieval_metrics import (
    RetrievalMetricInput,
    compute_all_retrieval_metrics,
)


from .direct_and_rerank_baselines import run_direct_baseline, run_rerank_baseline
_METHOD_DISPLAY_MAP = {
    "CARE_Core": "CARE_Core",
    "CARE_Core_Theme": "CARE_Core_Theme",
    "CARE_Core_MemoryOnly": "CARE_Core_MemoryOnly",
    "CARE_Core_Theme_Memory": "CARE_Core_Theme_Memory",
    "CARE_Core_WarmStart": "CARE_Core_WarmStart",
    "CESSA_Core": "CARE_Core",
    "CESSA_Core_Theme": "CARE_Core_Theme",
    "CESSA_Core_Theme_Memory": "CARE_Core_Theme_Memory",
    "CESSA": "CARE_Core",
    "CESSA_Theme": "CARE_Core_Theme",
    "CESSA_Episode": "CARE_Core_MemoryOnly",
    "CESSA_Theme_Episode": "CARE_Core_Theme_Memory",
    "Sparse": "Sparse",
    "Semantic": "Semantic",
    "Hybrid": "Hybrid",
    "Iterative_Hybrid": "Iterative_Hybrid",
    "Beam_Retrieval": "Beam_Retrieval",
}


def canonical_method_name(method_name: str) -> str:
    return _METHOD_DISPLAY_MAP.get(str(method_name), str(method_name))


def _ensure_sentence_list(x: Any) -> list[str]:
    if x is None:
        return []
    if isinstance(x, list):
        return [str(v) for v in x if v is not None]
    if isinstance(x, str):
        return [x]
    return [str(x)]


def _context_docs_to_evidence_items(context_docs: list[Any]) -> list[EvidenceItem]:
    corpus: list[EvidenceItem] = []

    for i, doc in enumerate(context_docs):
        if isinstance(doc, EvidenceItem):
            corpus.append(doc)
            continue

        if isinstance(doc, dict):
            title = str(doc.get("title", f"doc_{i}"))

            if "sentences" in doc:
                text = " ".join(_ensure_sentence_list(doc.get("sentences"))).strip()
            elif "text" in doc:
                text = str(doc.get("text", "")).strip()
            elif "paragraphs" in doc:
                text = " ".join(_ensure_sentence_list(doc.get("paragraphs"))).strip()
            else:
                text = str(doc)

            corpus.append(
                EvidenceItem(
                    evidence_id=f"{title}_{i}",
                    text=text,
                    source_doc_id=title,
                    retriever_source="benchmark_context",
                    metadata=doc,
                )
            )
            continue

        corpus.append(
            EvidenceItem(
                evidence_id=f"context_{i}",
                text=str(doc),
                source_doc_id=f"context_{i}",
                retriever_source="benchmark_context",
                metadata={},
            )
        )

    return corpus


def _ranked_scores_from_state(state) -> list[float]:
    scores = []
    for idx, ev in enumerate(state.selected):
        score = (
            float(getattr(ev, "score_sparse", 0.0))
            + float(getattr(ev, "score_semantic", 0.0))
            + float(getattr(ev, "score_theme", 0.0))
            + float(getattr(ev, "score_episode", 0.0))
        )
        if score == 0.0:
            score = 1.0 / (idx + 1)
        scores.append(score)
    return scores


def _retrieved_texts_from_state(state) -> list[str]:
    return [str(getattr(ev, "text", "")) for ev in state.selected]


def _metric_input_from_example_state(example, state) -> RetrievalMetricInput:
    return RetrievalMetricInput(
        query_id=str(example.example_id),
        gold_doc_ids=[str(x) for x in example.supporting_facts],
        ranked_doc_ids=[str(ev.source_doc_id) for ev in state.selected],
        ranked_scores=_ranked_scores_from_state(state),
        question=str(example.question),
        answer=str(example.answer) if getattr(example, "answer", None) is not None else None,
        retrieved_texts=_retrieved_texts_from_state(state),
    )

# -------------------------------------------------------------------------
# Cross-encoder rerank baselines
# -------------------------------------------------------------------------
_RERANKER_CACHE = {}


def _evidence_text_for_reranker(ev: EvidenceItem) -> str:
    meta = ev.metadata or {}
    title = str(meta.get("title_clean") or meta.get("title") or ev.source_doc_id or "").strip()
    body = str(ev.text or "").strip()
    if title and body:
        return f"{title}. {body}"
    return title or body


class _ManualCrossEncoderReranker:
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

        scores: list[float] = []
        texts = [_evidence_text_for_reranker(d) for d in docs]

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

                # Most BGE rerankers produce shape [B, 1].
                # If shape is [B, 2], use the positive/relevant logit.
                if logits.ndim == 2 and logits.shape[-1] > 1:
                    vals = logits[:, -1]
                else:
                    vals = logits.view(-1)

                scores.extend([float(x) for x in vals.detach().cpu().tolist()])

        return scores


def _get_reranker(runtime_settings) -> _ManualCrossEncoderReranker:
    model_name = getattr(runtime_settings, "reranker_model_name", "BAAI/bge-reranker-v2-m3")
    device = getattr(runtime_settings, "reranker_device", None) or getattr(runtime_settings, "dense_device", None)
    batch_size = getattr(runtime_settings, "reranker_batch_size", 8)
    max_length = getattr(runtime_settings, "reranker_max_length", 512)

    key = (model_name, device, int(batch_size), int(max_length))
    if key not in _RERANKER_CACHE:
        _RERANKER_CACHE[key] = _ManualCrossEncoderReranker(
            model_name=model_name,
            device=device,
            batch_size=batch_size,
            max_length=max_length,
        )
    return _RERANKER_CACHE[key]


def _doc_key(ev: EvidenceItem) -> str:
    return str(ev.source_doc_id or ev.evidence_id).strip().lower()


def _combined_base_score(ev: EvidenceItem) -> float:
    return (
        float(getattr(ev, "score_sparse", 0.0))
        + float(getattr(ev, "score_semantic", 0.0))
        + float(getattr(ev, "score_theme", 0.0))
        + float(getattr(ev, "score_episode", 0.0))
    )


def _dedup_candidates(candidates: list[EvidenceItem]) -> list[EvidenceItem]:
    best = {}
    for ev in candidates:
        k = _doc_key(ev)
        if k not in best or _combined_base_score(ev) > _combined_base_score(best[k]):
            best[k] = ev
    return list(best.values())


def _run_rerank_baseline(pipeline, question: str, mode: str):
    ctx = pipeline.build_context(question)

    runtime_settings = getattr(pipeline, "runtime_settings", None)
    pipeline_settings = getattr(pipeline, "pipeline_settings", None)

    final_top_k = int(getattr(pipeline_settings, "max_evidence", 4))
    candidate_top_k = int(getattr(runtime_settings, "rerank_candidate_top_k", 20))
    candidate_top_k = max(candidate_top_k, final_top_k)

    if mode == "bm25_rerank":
        candidates = pipeline.sparse.search(question, top_k=candidate_top_k)

    elif mode == "dense_rerank":
        candidates = pipeline.semantic.search(question, top_k=candidate_top_k)

    elif mode == "hybrid_rerank":
        sparse = pipeline.sparse.search(question, top_k=candidate_top_k)
        dense = pipeline.semantic.search(question, top_k=candidate_top_k)
        candidates = _dedup_candidates(sparse + dense)

    else:
        raise ValueError(f"Unknown rerank mode: {mode}")

    candidates = _dedup_candidates(candidates)

    if not candidates:
        return ctx, SearchState(
            selected=[],
            feasible=False,
            notes={
                "baseline_rerank_mode": mode,
                "rerank_candidate_top_k": candidate_top_k,
                "rerank_empty": True,
            },
        )

    reranker = _get_reranker(runtime_settings)
    scores = reranker.score(question, candidates)

    ranked = []
    for idx, (ev, score) in enumerate(zip(candidates, scores)):
        ev.metadata = dict(ev.metadata or {})
        ev.metadata["reranker_score"] = float(score)
        ev.metadata["rerank_candidate_rank"] = int(idx + 1)
        ev.metadata["rerank_candidate_top_k"] = int(candidate_top_k)
        ev.metadata["reranker_model"] = getattr(runtime_settings, "reranker_model_name", "BAAI/bge-reranker-v2-m3")
        ev.retriever_source = mode
        ranked.append((float(score), ev))

    ranked.sort(key=lambda x: x[0], reverse=True)
    selected = [ev for _, ev in ranked[:final_top_k]]

    return ctx, SearchState(
        selected=selected,
        feasible=True,
        notes={
            "baseline_rerank_mode": mode,
            "rerank_candidate_top_k": candidate_top_k,
            "final_top_k": final_top_k,
            "reranker_model": getattr(runtime_settings, "reranker_model_name", "BAAI/bge-reranker-v2-m3"),
        },
    )


@dataclass
class RetrievalEvalRow:
    example_id: str
    question: str
    selected_doc_ids: list[str]
    support_hit: float
    support_recall: float
    support_precision: float
    exact_support_set: float
    evidence_set_size: float
    coverage: float
    must_cover_rate: float
    feasible_rate: float
    bridge_score: float
    theme_score: float
    episodic_score: float
    redundancy_score: float


@dataclass
class EndToEndEvalRow(RetrievalEvalRow):
    predicted_answer: str
    gold_answer: str
    em: float
    f1: float
    support_consistency: float


class RetrievalEvaluator:
    def __init__(
        self,
        verbose: bool = True,
        memory_dir: str | Path | None = None,
        enable_theme: bool = False,
        enable_episode: bool = False,
        use_ollama: bool = False,
        pipeline_settings=None,
        runtime_settings=None,
        retrieval_mode: str = "cessa",
        external_result_path: str | Path | None = None,
        external_result_top_k: int | None = None,
        support_extractor_type: str = "heuristic",
        learned_su_model_dir: str | Path | None = None,
        learned_su_fallback_to_heuristic: bool = True,
        support_extractor_instance=None,
    ):
        self.verbose = verbose
        self.memory_dir = Path(memory_dir or "./data/runs/eval_memory")
        self.enable_theme = enable_theme
        self.enable_episode = enable_episode
        self.use_ollama = use_ollama
        self.pipeline_settings = pipeline_settings
        self.runtime_settings = runtime_settings
        self.retrieval_mode = retrieval_mode
        self.external_result_path = Path(external_result_path) if external_result_path is not None else None
        self.external_result_top_k = external_result_top_k
        self.support_extractor_type = support_extractor_type
        self.learned_su_model_dir = str(learned_su_model_dir) if learned_su_model_dir is not None else None
        self.learned_su_fallback_to_heuristic = learned_su_fallback_to_heuristic
        self.support_extractor_instance = support_extractor_instance

    def make_pipeline(self, corpus):
        normalized_corpus = _context_docs_to_evidence_items(corpus)

        import inspect

        kwargs = dict(
            corpus=normalized_corpus,
            verbose=False,
            memory_dir=self.memory_dir,
            enable_theme=self.enable_theme,
            enable_episode=self.enable_episode,
            use_ollama=self.use_ollama,
            pipeline_settings=self.pipeline_settings,
            runtime_settings=self.runtime_settings,
            retrieval_mode="hybrid" if self.retrieval_mode == "iterative_hybrid" else self.retrieval_mode,
        )

        sig = inspect.signature(CESSAPipeline.__init__)
        if "support_extractor_type" in sig.parameters:
            kwargs["support_extractor_type"] = getattr(self, "support_extractor_type", "heuristic")
        if "learned_su_model_dir" in sig.parameters:
            kwargs["learned_su_model_dir"] = getattr(self, "learned_su_model_dir", None)
        if "learned_su_fallback_to_heuristic" in sig.parameters:
            kwargs["learned_su_fallback_to_heuristic"] = getattr(self, "learned_su_fallback_to_heuristic", True)
        if "support_extractor_instance" in sig.parameters:
            kwargs["support_extractor_instance"] = getattr(self, "support_extractor_instance", None)

        return CESSAPipeline(**kwargs)

    def _run_example(self, pipeline, example: BenchmarkExample, update_memory: bool = False):
        # Direct baselines: original question only.
        # These do NOT use support-unit decomposition, beam search, or LLM repair.
        if self.retrieval_mode in {"bm25", "dense", "hybrid"}:
            return run_direct_baseline(pipeline, example.question, self.retrieval_mode)

        # Rerank baselines: original question candidate pool + cross-encoder reranker.
        # These also do NOT use support-unit decomposition or coverage-aware beam search.
        if self.retrieval_mode in {"bm25_rerank", "dense_rerank", "hybrid_rerank"}:
            return run_rerank_baseline(pipeline, example.question, self.retrieval_mode)

        if self.retrieval_mode == "iterative_hybrid":
            try:
                from ..retrieval.iterative_hybrid import IterativeHybridRetriever
            except ImportError as e:
                raise ImportError(
                    "Iterative_Hybrid mode requires cessa_phase1/retrieval/iterative_hybrid.py"
                ) from e

            retriever = IterativeHybridRetriever(
                pipeline,
                first_hop_top_k=getattr(self.pipeline_settings, "candidate_top_k", 6),
                second_hop_top_k=getattr(self.pipeline_settings, "candidate_top_k", 6),
                seed_docs=2,
                final_top_k=getattr(self.pipeline_settings, "max_evidence", 4),
                verbose=self.verbose,
            )
            return retriever.retrieve(example.question)

        if self.retrieval_mode == "beam_retrieval":
            if self.external_result_path is None:
                raise ValueError(
                    "Beam_Retrieval requires external_result_path. "
                    "Provide a Beam output file in the config."
                )
            try:
                from ..retrieval.beam_retrieval_adapter import BeamRetrievalAdapter
            except ImportError as e:
                raise ImportError(
                    "Beam_Retrieval mode requires cessa_phase1/retrieval/beam_retrieval_adapter.py"
                ) from e

            retriever = BeamRetrievalAdapter(
                pipeline,
                result_path=self.external_result_path,
                final_top_k=self.external_result_top_k or getattr(self.pipeline_settings, "max_evidence", 4),
                verbose=self.verbose,
            )
            return retriever.retrieve(example)

        return pipeline.run_query(example.question, update_memory=update_memory)

    def evaluate(
        self,
        examples: list[BenchmarkExample],
        method_name: str = "CARE_Core",
        update_memory: bool = False,
    ):
        display_method = canonical_method_name(method_name)

        rows: list[RetrievalEvalRow] = []
        retrieval_parts = []
        constraint_parts = []
        standard_metric_rows: list[RetrievalMetricInput] = []

        for idx, example in enumerate(examples, start=1):
            pipeline = self.make_pipeline(example.context_docs)
            ctx, state = self._run_example(pipeline, example, update_memory=update_memory)

            ret = retrieval_metrics(example, state)
            con = constraint_metrics(ctx, state)

            retrieval_parts.append(ret)
            constraint_parts.append(con)
            standard_metric_rows.append(_metric_input_from_example_state(example, state))

            rows.append(
                RetrievalEvalRow(
                    example_id=example.example_id,
                    question=example.question,
                    selected_doc_ids=[ev.source_doc_id for ev in state.selected],
                    support_hit=ret["support_hit"],
                    support_recall=ret["support_recall"],
                    support_precision=ret["support_precision"],
                    exact_support_set=ret["exact_support_set"],
                    evidence_set_size=ret["evidence_set_size"],
                    coverage=con["coverage"],
                    must_cover_rate=con["must_cover_rate"],
                    feasible_rate=con["feasible_rate"],
                    bridge_score=con["bridge_score"],
                    theme_score=con["theme_score"],
                    episodic_score=con["episodic_score"],
                    redundancy_score=con["redundancy_score"],
                )
            )

            if self.verbose:
                print_block(
                    "RetrievalEvaluator Example",
                    [
                        f"Example {idx}/{len(examples)} | id={example.example_id}",
                        f"Method: {display_method}",
                        f"Retrieval mode: {self.retrieval_mode}",
                        f"Question: {example.question}",
                        f"Gold support docs: {example.supporting_facts}",
                        f"Selected docs: {[ev.source_doc_id for ev in state.selected]}",
                        f"LLM repair used: {(state.notes or {}).get('llm_repair_used', False)}",
                        f"LLM repair queries: {(state.notes or {}).get('llm_repair_queries', [])}",
                        f"LLM repair rejected: {(state.notes or {}).get('llm_repair_rejected', False)}",
                        f"support_recall={ret['support_recall']:.4f} exact_support_set={ret['exact_support_set']:.4f}",
                        f"coverage={con['coverage']:.4f} feasible={con['feasible_rate']:.4f} bridge={con['bridge_score']:.4f}",
                    ],
                )

        summary = aggregate_retrieval_metrics(retrieval_parts)
        summary.update(aggregate_constraint_metrics(constraint_parts))
        summary.update(
            compute_all_retrieval_metrics(
                standard_metric_rows,
                k_values=(1, 3, 5, 10),
                use_ragas_id_metrics=False,
                use_ragas_entity_recall=False,
            )
        )
        summary["num_examples"] = float(len(examples))

        if "avg_evidence_set_size" not in summary:
            summary["avg_evidence_set_size"] = summary.get("evidence_set_size", 0.0)

        if self.verbose:
            print_block(
                "RetrievalEvaluator Summary",
                [
                    f"Method: {display_method}",
                    f"Retrieval mode: {self.retrieval_mode}",
                    f"Examples processed: {len(examples)}",
                    f"NDCG@5: {summary.get('ndcg_cut_5', 0.0):.4f}",
                    f"NDCG@10: {summary.get('ndcg_cut_10', 0.0):.4f}",
                    f"MRR: {summary.get('recip_rank', 0.0):.4f}",
                    f"Recall@5: {summary.get('recall_5', 0.0):.4f}",
                    f"Recall@10: {summary.get('recall_10', 0.0):.4f}",
                    f"P@5: {summary.get('P_5', 0.0):.4f}",
                    f"P@10: {summary.get('P_10', 0.0):.4f}",
                    f"Hit@5: {summary.get('hit_rate_5', 0.0):.4f}",
                    f"Hit@10: {summary.get('hit_rate_10', 0.0):.4f}",
                    f"MAP@10: {summary.get('map_cut_10', 0.0):.4f}",
                    f"Support hit: {summary['support_hit']:.4f}",
                    f"Support recall: {summary['support_recall']:.4f}",
                    f"Support precision: {summary['support_precision']:.4f}",
                    f"Exact support set: {summary['exact_support_set']:.4f}",
                    f"Coverage: {summary['coverage']:.4f}",
                    f"Must-cover rate: {summary['must_cover_rate']:.4f}",
                    f"Feasible retrieval rate: {summary['feasible_rate']:.4f}",
                    f"Bridge score: {summary['bridge_score']:.4f}",
                    f"Theme score: {summary['theme_score']:.4f}",
                    f"Episodic score: {summary['episodic_score']:.4f}",
                    f"Redundancy score: {summary['redundancy_score']:.4f}",
                    f"Average evidence set size: {summary.get('avg_evidence_set_size', summary.get('evidence_set_size', 0.0)):.4f}",
                ],
            )

        return rows, summary


class EndToEndEvaluator(RetrievalEvaluator):
    def __init__(
        self,
        verbose: bool = True,
        memory_dir: str | Path | None = None,
        enable_theme: bool = False,
        enable_episode: bool = False,
        use_ollama: bool = False,
        pipeline_settings=None,
        runtime_settings=None,
        retrieval_mode: str = "cessa",
        external_result_path: str | Path | None = None,
        external_result_top_k: int | None = None,
        support_extractor_type: str = "heuristic",
        learned_su_model_dir: str | Path | None = None,
        learned_su_fallback_to_heuristic: bool = True,
        support_extractor_instance=None,
    ):
        super().__init__(
            verbose=verbose,
            memory_dir=memory_dir,
            enable_theme=enable_theme,
            enable_episode=enable_episode,
            use_ollama=use_ollama,
            pipeline_settings=pipeline_settings,
            runtime_settings=runtime_settings,
            retrieval_mode=retrieval_mode,
            external_result_path=external_result_path,
            external_result_top_k=external_result_top_k,
            support_extractor_type=support_extractor_type,
            learned_su_model_dir=learned_su_model_dir,
            learned_su_fallback_to_heuristic=learned_su_fallback_to_heuristic,
            support_extractor_instance=support_extractor_instance,
        )

        model = (
            getattr(runtime_settings, "ollama_model", "llama3.2")
            if runtime_settings is not None
            else "llama3.2"
        )
        base_url = (
            getattr(runtime_settings, "ollama_base_url", "http://localhost:11434")
            if runtime_settings is not None
            else "http://localhost:11434"
        )

        self.answer_agent = AnswerAgent(
            verbose=False,
            use_ollama=use_ollama,
            model=model,
            base_url=base_url,
        )
        self.critic = CriticAgent(verbose=False)

    def evaluate(
        self,
        examples: list[BenchmarkExample],
        method_name: str = "CARE_Core",
        update_memory: bool = False,
    ):
        display_method = canonical_method_name(method_name)

        rows: list[EndToEndEvalRow] = []
        retrieval_parts = []
        constraint_parts = []
        answer_parts = []
        standard_metric_rows: list[RetrievalMetricInput] = []

        progress_enabled = os.environ.get("RECOVER_PROGRESS", "1").lower() not in {
            "0", "false", "no", "off"
        }

        progress_desc = f"{display_method} | {self.retrieval_mode}"

        progress_iter = _recover_tqdm(
            examples,
            total=len(examples),
            desc=progress_desc,
            dynamic_ncols=True,
            disable=not progress_enabled,
        )

        for idx, example in enumerate(progress_iter, start=1):
            if progress_enabled and hasattr(progress_iter, "write"):
                q_preview = str(example.question).replace("\n", " ")[:90]
                progress_iter.write(
                    f"[START] {display_method} | {self.retrieval_mode} | "
                    f"{idx}/{len(examples)} | id={example.example_id} | q={q_preview}"
                )
            pipeline = self.make_pipeline(example.context_docs)
            ctx, state = self._run_example(pipeline, example, update_memory=False)

            ans = self.answer_agent.answer(ctx, state)

            # print("\n[SELECTED EVIDENCE]")
            # for rank, ev in enumerate(state.selected, start=1):
            #     print(f"\n--- Rank {rank}: {ev.source_doc_id} ---")
            #     print(ev.text[:1500])
            # print(f"[ANSWER DEBUG] method={ans.method}")
            # print(f"[ANSWER DEBUG] answer={ans.answer}")
            # print(f"[ANSWER DEBUG] reason={ans.reasoning}")

            crit = self.critic.critique(example, ans.answer, ctx, state)

            if update_memory and self.enable_episode and self.retrieval_mode not in {"iterative_hybrid", "beam_retrieval"}:
                pipeline.update_memory(
                    ctx,
                    state,
                    outcome={
                        "overall_score": crit.overall_score,
                        "em": crit.em,
                        "f1": crit.f1,
                        "support_consistency": crit.support_consistency,
                    },
                )

            ret = retrieval_metrics(example, state)
            con = constraint_metrics(ctx, state)
            ansm = answer_metrics(example, ans.answer, ctx, state)

            if ans.answer.strip() == "NOT_FOUND":
                ansm["em"] = 0.0
                ansm["f1"] = 0.0

            retrieval_parts.append(ret)
            constraint_parts.append(con)
            answer_parts.append(ansm)
            standard_metric_rows.append(_metric_input_from_example_state(example, state))

            rows.append(
                EndToEndEvalRow(
                    example_id=example.example_id,
                    question=example.question,
                    selected_doc_ids=[ev.source_doc_id for ev in state.selected],
                    support_hit=ret["support_hit"],
                    support_recall=ret["support_recall"],
                    support_precision=ret["support_precision"],
                    exact_support_set=ret["exact_support_set"],
                    evidence_set_size=ret["evidence_set_size"],
                    coverage=con["coverage"],
                    must_cover_rate=con["must_cover_rate"],
                    feasible_rate=con["feasible_rate"],
                    bridge_score=con["bridge_score"],
                    theme_score=con["theme_score"],
                    episodic_score=con["episodic_score"],
                    redundancy_score=con["redundancy_score"],
                    predicted_answer=ans.answer,
                    gold_answer=example.answer,
                    em=ansm["em"],
                    f1=ansm["f1"],
                    support_consistency=ansm["support_consistency"],
                )
            )

            if self.verbose:
                print_block(
                    "EndToEndEvaluator Example",
                    [
                        f"Example {idx}/{len(examples)} | id={example.example_id}",
                        f"Method: {display_method}",
                        f"Retrieval mode: {self.retrieval_mode}",
                        f"Question: {example.question}",
                        f"Predicted answer: {ans.answer}",
                        f"Gold answer: {example.answer}",
                        f"EM={ansm['em']:.4f} F1={ansm['f1']:.4f} SupportConsistency={ansm['support_consistency']:.4f}",
                    ],
                )

        summary = aggregate_retrieval_metrics(retrieval_parts)
        summary.update(aggregate_constraint_metrics(constraint_parts))
        summary.update(aggregate_answer_metrics(answer_parts))
        summary.update(
            compute_all_retrieval_metrics(
                standard_metric_rows,
                k_values=(1, 3, 5, 10),
                use_ragas_id_metrics=False,
                use_ragas_entity_recall=False,
            )
        )
        summary["num_examples"] = float(len(examples))

        if "avg_evidence_set_size" not in summary:
            summary["avg_evidence_set_size"] = summary.get("evidence_set_size", 0.0)

        if self.verbose:
            print_block(
                "EndToEndEvaluator Summary",
                [
                    f"Method: {display_method}",
                    f"Retrieval mode: {self.retrieval_mode}",
                    f"Examples processed: {len(examples)}",
                    f"NDCG@5: {summary.get('ndcg_cut_5', 0.0):.4f}",
                    f"NDCG@10: {summary.get('ndcg_cut_10', 0.0):.4f}",
                    f"MRR: {summary.get('recip_rank', 0.0):.4f}",
                    f"Recall@5: {summary.get('recall_5', 0.0):.4f}",
                    f"Recall@10: {summary.get('recall_10', 0.0):.4f}",
                    f"P@5: {summary.get('P_5', 0.0):.4f}",
                    f"Hit@5: {summary.get('hit_rate_5', 0.0):.4f}",
                    f"MAP@10: {summary.get('map_cut_10', 0.0):.4f}",
                    f"EM: {summary['em']:.4f}",
                    f"F1: {summary['f1']:.4f}",
                    f"Support consistency: {summary['support_consistency']:.4f}",
                    f"Coverage: {summary['coverage']:.4f}",
                    f"Feasible retrieval rate: {summary['feasible_rate']:.4f}",
                ],
            )

        return rows, summary


class WarmStartEvaluator:
    def __init__(
        self,
        verbose: bool = True,
        memory_dir: str | Path | None = None,
        enable_theme: bool = False,
        use_ollama: bool = False,
        pipeline_settings=None,
        runtime_settings=None,
        retrieval_mode: str = "cessa",
    ):
        self.verbose = verbose
        self.memory_dir = Path(memory_dir or "./data/runs/warmstart_eval")
        self.enable_theme = enable_theme
        self.use_ollama = use_ollama
        self.pipeline_settings = pipeline_settings
        self.runtime_settings = runtime_settings
        self.retrieval_mode = retrieval_mode

    def evaluate(
        self,
        examples: list[BenchmarkExample],
        method_name: str = "CARE_Core_WarmStart",
        warmup_examples: list[BenchmarkExample] | None = None,
    ) -> dict[str, float]:
        display_method = canonical_method_name(method_name)

        if self.memory_dir.exists():
            shutil.rmtree(self.memory_dir)

        cold_eval = EndToEndEvaluator(
            verbose=False,
            memory_dir=self.memory_dir,
            enable_theme=self.enable_theme,
            enable_episode=False,
            use_ollama=self.use_ollama,
            pipeline_settings=self.pipeline_settings,
            runtime_settings=self.runtime_settings,
            retrieval_mode=self.retrieval_mode,
        )
        _, cold = cold_eval.evaluate(examples, method_name=display_method + "_cold", update_memory=False)

        warmup_examples = warmup_examples or examples

        warm_train_eval = EndToEndEvaluator(
            verbose=False,
            memory_dir=self.memory_dir,
            enable_theme=self.enable_theme,
            enable_episode=True,
            use_ollama=self.use_ollama,
            pipeline_settings=self.pipeline_settings,
            runtime_settings=self.runtime_settings,
            retrieval_mode=self.retrieval_mode,
        )
        warm_train_eval.evaluate(warmup_examples, method_name=display_method + "_warmup", update_memory=True)

        warm_eval = EndToEndEvaluator(
            verbose=False,
            memory_dir=self.memory_dir,
            enable_theme=self.enable_theme,
            enable_episode=True,
            use_ollama=self.use_ollama,
            pipeline_settings=self.pipeline_settings,
            runtime_settings=self.runtime_settings,
            retrieval_mode=self.retrieval_mode,
        )
        _, warm = warm_eval.evaluate(examples, method_name=display_method + "_warm", update_memory=False)

        summary = {
            "cold_coverage": cold["coverage"],
            "warm_coverage": warm["coverage"],
            "cold_feasible_rate": cold["feasible_rate"],
            "warm_feasible_rate": warm["feasible_rate"],
            "cold_support_recall": cold["support_recall"],
            "warm_support_recall": warm["support_recall"],
            "cold_em": cold["em"],
            "warm_em": warm["em"],
            "cold_f1": cold["f1"],
            "warm_f1": warm["f1"],
            "coverage_gain": round(warm["coverage"] - cold["coverage"], 4),
            "feasible_gain": round(warm["feasible_rate"] - cold["feasible_rate"], 4),
            "support_recall_gain": round(warm["support_recall"] - cold["support_recall"], 4),
            "em_gain": round(warm["em"] - cold["em"], 4),
            "f1_gain": round(warm["f1"] - cold["f1"], 4),
        }

        if self.verbose:
            print_block(
                "WarmStartEvaluator Summary",
                [
                    f"Method: {display_method}",
                    f"Retrieval mode: {self.retrieval_mode}",
                    f"Cold-start feasible rate: {summary['cold_feasible_rate']:.4f}",
                    f"Warm-start feasible rate: {summary['warm_feasible_rate']:.4f}",
                    f"Coverage gain: {summary['coverage_gain']:+.4f}",
                    f"Feasible gain: {summary['feasible_gain']:+.4f}",
                    f"Support recall gain: {summary['support_recall_gain']:+.4f}",
                    f"EM gain: {summary['em_gain']:+.4f}",
                    f"F1 gain: {summary['f1_gain']:+.4f}",
                ],
            )

        return summary
