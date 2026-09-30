from __future__ import annotations

from pathlib import Path

from ..config import PipelineConfig, RuntimeConfig
from ..demo_data import build_demo_corpus
from ..evaluation.metrics_episode import summarize_episode_priors
from ..evaluation.metrics_theme import summarize_theme_scores
from ..retrieval.base_retrievers import TfidfRetriever, SentenceTransformerRetriever
from ..retrieval.bm25_retriever import BM25Retriever
from ..retrieval.hf_dense_retriever import HFDenseRetriever
from ..retrieval.beam_search import ConstraintAwareBeamSearch
from ..retrieval.candidate_generator import CandidateGenerator
from ..retrieval.constraint_scorer import ConstraintScorer
from ..retrieval.episode_memory_adapter import EpisodeMemoryAdapter
from ..retrieval.evidence_set_retriever import EvidenceSetRetriever
from ..retrieval.search_trace import SearchTraceLogger
from ..retrieval.support_aligner import SupportAligner
from ..retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
from ..retrieval.learned_support_unit_extractor import LearnedSupportUnitExtractor
from ..retrieval.theme_calibrator import ThemeCalibrator
from ..schemas import QueryContext
from ..utils import print_block


class CESSAPipeline:
    def __init__(
        self,
        corpus=None,
        verbose: bool = True,
        memory_dir: str | None = None,
        enable_theme: bool = True,
        enable_episode: bool = True,
        use_ollama: bool = False,
        pipeline_settings: PipelineConfig | None = None,
        runtime_settings: RuntimeConfig | None = None,
        retrieval_mode: str = "cessa",
        support_extractor_type: str = "heuristic",
        learned_su_model_dir: str | None = None,
        learned_su_fallback_to_heuristic: bool = True,
        support_extractor_instance=None,
    ):
        self.pipeline_settings = pipeline_settings or PipelineConfig()
        self.runtime_settings = runtime_settings or RuntimeConfig(
            verbose=verbose,
            use_ollama=use_ollama,
        )

        self.verbose = verbose
        self.enable_theme = enable_theme
        self.enable_episode = enable_episode
        self.use_ollama = use_ollama
        self.retrieval_mode = retrieval_mode
        self.support_extractor_type = support_extractor_type
        self.learned_su_model_dir = learned_su_model_dir
        self.learned_su_fallback_to_heuristic = learned_su_fallback_to_heuristic
        self.corpus = corpus or build_demo_corpus()
        self.memory_dir = Path(memory_dir or "./data/runs/episode_memory")

        # ---------------------------------------------------------------------
        # Support-unit extractor
        # ---------------------------------------------------------------------
        # Important:
        # Old YAML/config files may contain weights for old roles only:
        # relation, constraint, bridge_target, etc.
        # If passed directly, new roles fall back to 0.75.
        # So we merge config weights into the new default role weights.
        default_support_unit_weights = {
            "answer_type": 0.30,
            "anchor": 0.90,
            "relation_step": 1.00,
            "bridge_requirement": 0.90,
            "comparison_target": 0.90,
            "comparison_attribute": 1.00,
            "constraint": 0.60,
            "fallback_relation": 0.80,

            # Backward compatibility
            "relation": 1.00,
            "bridge_target": 0.90,
        }

        config_weights = getattr(self.pipeline_settings, "support_unit_weights", None) or {}
        support_unit_weights = {
            **default_support_unit_weights,
            **config_weights,
        }

        # If the config has no new-role keys, force the new defaults to remain active.
        # This prevents all new roles from silently becoming 0.75.
        for key, val in default_support_unit_weights.items():
            if key not in config_weights:
                support_unit_weights[key] = val

        if support_extractor_instance is not None:
            self.support_extractor = support_extractor_instance
        elif support_extractor_type == "heuristic":
            self.support_extractor = HeuristicSupportUnitExtractor(
                verbose=verbose,
                unit_weights=support_unit_weights,
                max_constraint_phrases=self.pipeline_settings.max_constraint_phrases,
                max_bridge_targets=self.pipeline_settings.max_bridge_targets,
                question_content_words=self.pipeline_settings.question_content_words,
            )
        elif support_extractor_type == "learned":
            if learned_su_model_dir is None:
                raise ValueError("learned_su_model_dir must be provided when support_extractor_type='learned'.")

            self.support_extractor = LearnedSupportUnitExtractor(
                model_dir=learned_su_model_dir,
                fallback_to_heuristic=learned_su_fallback_to_heuristic,
                verbose=verbose,
            )
        else:
            raise ValueError(
                "support_extractor_type must be either 'heuristic' or 'learned', "
                f"but got: {support_extractor_type}"
            )

        # ---------------------------------------------------------------------
        # Retriever backends
        # ---------------------------------------------------------------------
        self.sparse = BM25Retriever(
            self.corpus,
            name="bm25",
            k1=getattr(self.runtime_settings, "bm25_k1", 1.5),
            b=getattr(self.runtime_settings, "bm25_b", 0.75),
            verbose=False,
        )

        dense_model_name = getattr(
            self.runtime_settings,
            "dense_model_name",
            "sentence-transformers/all-mpnet-base-v2",
        )
        dense_device = getattr(self.runtime_settings, "dense_device", None)
        dense_batch_size = getattr(self.runtime_settings, "dense_batch_size", 32)
        dense_normalize_embeddings = getattr(
            self.runtime_settings,
            "dense_normalize_embeddings",
            True,
        )
        dense_fallback_to_tfidf = getattr(
            self.runtime_settings,
            "dense_fallback_to_tfidf",
            True,
        )

        semantic_backend = "hf_dense"

        try:
            self.semantic = HFDenseRetriever(
                self.corpus,
                model_name=dense_model_name,
                name="semantic",
                device=dense_device,
                batch_size=dense_batch_size,
                normalize_embeddings=dense_normalize_embeddings,
                max_length=getattr(self.runtime_settings, "dense_max_length", 512),
                verbose=False,
            )

        except Exception as e:
            if not dense_fallback_to_tfidf:
                raise

            self.semantic = TfidfRetriever(
                self.corpus,
                name="semantic",
                analyzer="char_wb",
                ngram_range=(3, 5),
                verbose=False,
            )
            semantic_backend = f"tfidf_fallback ({type(e).__name__})"

        # ---------------------------------------------------------------------
        # Alignment / theme / candidate generation
        # ---------------------------------------------------------------------
        self.aligner = SupportAligner(verbose=verbose)

        self.theme_calibrator = (
            ThemeCalibrator(
                self.aligner,
                alpha_t=self.pipeline_settings.theme_alpha,
                lambda_t=self.pipeline_settings.theme_lambda,
                gist_threshold=self.pipeline_settings.theme_gist_threshold,
                verbose=verbose,
            )
            if enable_theme
            else None
        )

        self.candidate_generator = CandidateGenerator(
            self.sparse,
            self.semantic,
            theme_calibrator=self.theme_calibrator,
            verbose=verbose,
            uncovered_threshold=self.pipeline_settings.uncovered_threshold,
            sparse_top_k=self.pipeline_settings.sparse_top_k,
            semantic_top_k=self.pipeline_settings.semantic_top_k,
            theme_top_k=self.pipeline_settings.theme_top_k,
            support_unit_top_k=self.pipeline_settings.support_unit_top_k,
            bridge_top_k=self.pipeline_settings.bridge_top_k,
            retrieval_mode=self.retrieval_mode,
        )

        # ---------------------------------------------------------------------
        # Memory / trace / scoring / search
        # ---------------------------------------------------------------------
        self.episode_adapter = (
            EpisodeMemoryAdapter(self.memory_dir, self.aligner, verbose=verbose)
            if enable_episode
            else None
        )

        self.trace_logger = SearchTraceLogger(self.memory_dir / "search_trace.json")

        self.scorer = ConstraintScorer(
            self.aligner,
            episode_adapter=self.episode_adapter,
            max_evidence=self.pipeline_settings.max_evidence,
            cover_threshold=self.pipeline_settings.cover_threshold,
            soft_cover_threshold=self.pipeline_settings.soft_cover_threshold,
            support_edge_threshold=self.pipeline_settings.support_edge_threshold,
            theme_floor=0.05,
            score_weights=self.pipeline_settings.score_weights,
            verbose=verbose,

            anchor_hit_threshold=self.pipeline_settings.anchor_hit_threshold,
            relation_hit_threshold=self.pipeline_settings.relation_hit_threshold,
            bridge_hit_threshold=self.pipeline_settings.bridge_hit_threshold,

            chain_must_progress_threshold=self.pipeline_settings.chain_must_progress_threshold,
            chain_soft_hit_threshold=self.pipeline_settings.chain_soft_hit_threshold,
            chain_hard_hit_threshold=self.pipeline_settings.chain_hard_hit_threshold,

            comparison_target_hit_threshold=self.pipeline_settings.comparison_target_hit_threshold,
            comparison_attribute_hit_threshold=self.pipeline_settings.comparison_attribute_hit_threshold,
            comparison_must_progress_threshold=self.pipeline_settings.comparison_must_progress_threshold,
            comparison_soft_hit_threshold=self.pipeline_settings.comparison_soft_hit_threshold,

            simple_hard_hit_threshold=self.pipeline_settings.simple_hard_hit_threshold,
            simple_must_progress_threshold=self.pipeline_settings.simple_must_progress_threshold,
        )

        self.beam_search = ConstraintAwareBeamSearch(
            self.candidate_generator,
            self.scorer,
            beam_size=self.pipeline_settings.beam_size,
            max_steps=self.pipeline_settings.max_steps,
            candidate_top_k=self.pipeline_settings.candidate_top_k,
            verbose=verbose,
            trace_logger=self.trace_logger,
            min_stop_step=getattr(self.pipeline_settings, "min_stop_step", 2),
            early_stop_final=False,
        )

        ollama_model = getattr(self.runtime_settings, "ollama_model", None)
        ollama_base_url = getattr(
            self.runtime_settings,
            "ollama_base_url",
            "http://localhost:11434",
        )

        use_llm_repair = (
            self.retrieval_mode == "cessa"
            and getattr(self.runtime_settings, "use_llm_repair", self.use_ollama)
        )

        self.retriever = EvidenceSetRetriever(
            self.support_extractor,
            self.beam_search,
            verbose=verbose,
            use_llm_repair=use_llm_repair,
            llm_model=ollama_model,
            llm_base_url=ollama_base_url,
            repair_max_additions=getattr(self.runtime_settings, "repair_max_additions", 2),
        )

        if self.verbose:
            print_block(
                "CESSAPipeline.__init__",
                [
                    f"Retrieval mode: {self.retrieval_mode}",
                    f"Enable theme: {self.enable_theme}",
                    f"Enable episode: {self.enable_episode}",
                    f"Corpus size: {len(self.corpus)}",
                    "Sparse backend: BM25",
                    f"Semantic backend: {semantic_backend}",
                    (
                        f"Dense model: {dense_model_name}"
                        if semantic_backend == "sentence_transformer"
                        else "Dense model: fallback"
                    ),
                    f"Dense device: {dense_device}",
                    f"Dense batch size: {dense_batch_size}",
                    f"Dense normalize embeddings: {dense_normalize_embeddings}",
                    f"Dense fallback enabled: {dense_fallback_to_tfidf}",
                    f"Support extractor type: {self.support_extractor_type}",
                    f"Learned SU model dir: {self.learned_su_model_dir}",
                    f"Learned SU fallback: {self.learned_su_fallback_to_heuristic}",
                    f"Support-unit weights: {support_unit_weights}",
                    f"Beam early stop final: False",
                    f"Use LLM repair: {use_llm_repair}",
                    f"LLM repair model: {ollama_model}",
                    f"LLM repair base URL: {ollama_base_url}",
                ],
            )

    def build_context(self, question: str):
        units, gist, signature = self.support_extractor.extract(question)

        return QueryContext(
            query_id=f"q_{abs(hash(question)) % 10**8}",
            question=question,
            support_units=units,
            query_gist=gist,
            query_signature=signature,
        )

    def inspect_candidates(self, question: str, top_k: int = 8):
        ctx = self.build_context(question)
        candidates = self.candidate_generator.generate(ctx, state=None, top_k=top_k)
        theme_metrics = summarize_theme_scores(candidates)

        if self.enable_episode and self.episode_adapter is not None:
            for item in candidates:
                prior = self.episode_adapter.prior(
                    item,
                    ctx,
                    self.beam_search._empty_state(ctx),
                )
                item.score_episode = prior.final_prior
                item.metadata["episode_reason"] = prior.reason
                item.metadata["matched_episode_count"] = prior.matched_episode_count

        episode_metrics = summarize_episode_priors(candidates)

        if self.verbose:
            lines = [
                f"Question: {question}",
                f"Retrieval mode: {self.retrieval_mode}",
                f"Candidates produced: {len(candidates)}",
                f"Average theme score: {theme_metrics['avg_theme_score']:.4f}",
                f"Off-theme rate: {theme_metrics['off_theme_rate']:.4f}",
                f"Average episode prior: {episode_metrics['avg_episode_prior']:.4f}",
                f"Positive prior rate: {episode_metrics['positive_prior_rate']:.4f}",
            ]

            for item in candidates[:5]:
                lines.append(
                    f"- {item.evidence_id}: "
                    f"theme={item.score_theme:.3f} "
                    f"episode={item.score_episode:.3f} "
                    f"text={item.short(70)}"
                )

            print_block("CESSAPipeline.inspect_candidates", lines)

        return ctx, candidates, theme_metrics, episode_metrics

    def inspect_episode_priors(self, question: str, top_k: int = 8):
        ctx = self.build_context(question)
        candidates = self.candidate_generator.generate(ctx, state=None, top_k=top_k)

        if self.enable_episode and self.episode_adapter is not None:
            for item in candidates:
                prior = self.episode_adapter.prior(
                    item,
                    ctx,
                    self.beam_search._empty_state(ctx),
                )
                item.score_episode = prior.final_prior
                item.metadata["episode_reason"] = prior.reason
                item.metadata["matched_episode_count"] = prior.matched_episode_count

        episode_metrics = summarize_episode_priors(candidates)

        if self.verbose:
            lines = [
                f"Question: {question}",
                f"Retrieval mode: {self.retrieval_mode}",
                f"Candidates produced: {len(candidates)}",
                f"Average episode prior: {episode_metrics['avg_episode_prior']:.4f}",
                f"Positive prior rate: {episode_metrics['positive_prior_rate']:.4f}",
                "Top candidate priors:",
            ]

            for item in candidates[:5]:
                lines.append(
                    f"- {item.evidence_id}: "
                    f"prior={item.score_episode:.3f} "
                    f"reason={item.metadata.get('episode_reason', '')}"
                )

            print_block("CESSAPipeline.inspect_episode_priors", lines)

        return ctx, candidates, episode_metrics

    def run_query(self, question: str, update_memory: bool = False):
        ctx, state = self.retriever.retrieve(question)

        if update_memory and self.enable_episode and self.episode_adapter is not None:
            self.update_memory(ctx, state)

        return ctx, state

    def update_memory(self, ctx, state, outcome: dict | None = None):
        if self.enable_episode and self.episode_adapter is not None:
            self.episode_adapter.update(ctx, state, outcome or {})