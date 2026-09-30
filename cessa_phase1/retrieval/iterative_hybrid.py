from __future__ import annotations

from dataclasses import replace

from ..schemas import QueryContext, EvidenceItem


class IterativeHybridRetriever:
    """
    A stronger baseline than single-shot Hybrid.

    Procedure:
    1) Run hybrid retrieval on the original question.
    2) Use the top retrieved titles as expansion hints.
    3) Run hybrid retrieval again on the expanded query.
    4) Merge + deduplicate results.
    5) Build a final SearchState by replaying the selected docs
       through the existing scorer, without using CARE beam search.
    """

    def __init__(
        self,
        pipeline,
        first_hop_top_k: int = 6,
        second_hop_top_k: int = 6,
        seed_docs: int = 2,
        final_top_k: int | None = None,
        verbose: bool = False,
    ):
        self.pipeline = pipeline
        self.first_hop_top_k = first_hop_top_k
        self.second_hop_top_k = second_hop_top_k
        self.seed_docs = seed_docs
        self.final_top_k = final_top_k or int(self.pipeline.pipeline_settings.max_evidence)
        self.verbose = verbose

    def _title_text(self, ev: EvidenceItem) -> str:
        meta = ev.metadata or {}
        return str(
            meta.get("title_clean")
            or meta.get("title")
            or ev.source_doc_id
            or ""
        ).strip()

    def _hybrid_score(self, ev: EvidenceItem) -> float:
        return (
            float(getattr(ev, "score_sparse", 0.0))
            + float(getattr(ev, "score_semantic", 0.0))
        )

    def _merge(self, groups: list[list[EvidenceItem]]) -> list[EvidenceItem]:
        """
        Deduplicate by source_doc_id to avoid spending budget on repeated docs.
        Keep the strongest sparse/semantic scores seen for that doc.
        """
        merged: dict[str, EvidenceItem] = {}

        for group in groups:
            for item in group:
                key = str(item.source_doc_id)
                if key not in merged:
                    merged[key] = replace(item)
                else:
                    cur = merged[key]
                    cur.score_sparse = max(float(cur.score_sparse), float(item.score_sparse))
                    cur.score_semantic = max(float(cur.score_semantic), float(item.score_semantic))
                    cur.score_theme = max(float(cur.score_theme), float(item.score_theme))
                    cur.score_episode = max(float(cur.score_episode), float(item.score_episode))
                    cur.metadata.update(item.metadata)

        out = list(merged.values())
        out.sort(key=self._hybrid_score, reverse=True)
        return out

    def _hybrid_search(self, query: str, top_k: int) -> list[EvidenceItem]:
        sparse = self.pipeline.sparse.search(query, top_k=top_k)
        semantic = self.pipeline.semantic.search(query, top_k=top_k)
        return self._merge([sparse, semantic])

    def _build_context(self, question: str) -> QueryContext:
        if hasattr(self.pipeline, "build_context"):
            return self.pipeline.build_context(question)

        units, gist, signature = self.pipeline.support_extractor.extract(question)
        return QueryContext(
            query_id=f"q_{abs(hash(question)) % 10**8}",
            question=question,
            support_units=units,
            query_gist=gist,
            query_signature=signature,
        )

    def _expanded_query(self, question: str, first_hop: list[EvidenceItem]) -> str:
        seeds = []
        for ev in first_hop[: self.seed_docs]:
            title = self._title_text(ev)
            if title and title not in seeds:
                seeds.append(title)

        if not seeds:
            return question
        return f"{question} {' '.join(seeds)}".strip()

    def retrieve(self, question: str):
        ctx = self._build_context(question)

        first_hop = self._hybrid_search(question, top_k=self.first_hop_top_k)
        expanded_query = self._expanded_query(question, first_hop)
        second_hop = self._hybrid_search(expanded_query, top_k=self.second_hop_top_k)

        merged = self._merge([first_hop, second_hop])
        selected = merged[: self.final_top_k]

        # Reuse CARE's scorer to build comparable diagnostics,
        # but do NOT use beam search for this baseline.
        state = self.pipeline.beam_search._empty_state(ctx)
        for ev in selected:
            state = self.pipeline.scorer.expand_state(ev, ctx, state)

        state.feasible = self.pipeline.scorer.check_feasible(ctx, state, final=True)
        return ctx, state