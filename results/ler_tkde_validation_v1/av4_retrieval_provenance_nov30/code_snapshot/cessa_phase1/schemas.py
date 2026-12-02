from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SupportUnit:
    unit_id: str
    text: str
    unit_type: str
    weight: float
    must_cover: bool
    parent_id: str | None = None

    # New fields for deterministic requirement extraction
    query_text: str | None = None
    unit_role: str | None = None
    hop_index: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def retrieval_text(self) -> str:
        return self.query_text or self.text


@dataclass
class EvidenceItem:
    evidence_id: str
    text: str
    source_doc_id: str
    retriever_source: str = "corpus"
    score_sparse: float = 0.0
    score_semantic: float = 0.0
    score_theme: float = 0.0
    score_episode: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def short(self, n: int = 100) -> str:
        preview = self.text[:n].replace("\n", " ")
        preview = self.text[:n].replace("\n", " ")
        return preview + ("..." if len(self.text) > n else "")


@dataclass
class SearchState:
    selected: list[EvidenceItem] = field(default_factory=list)
    coverage_scores: dict[str, float] = field(default_factory=dict)
    support_graph_components: int = 0
    bridge_score: float = 0.0
    theme_score: float = 0.0
    episodic_score: float = 0.0
    redundancy_score: float = 0.0
    total_cost: float = 0.0
    feasible: bool = True
    state_value: float = 0.0
    notes: dict[str, Any] = field(default_factory=dict)

    @property
    def selected_ids(self) -> list[str]:
        return [e.evidence_id for e in self.selected]


@dataclass
class QueryContext:
    query_id: str
    question: str
    support_units: list[SupportUnit]
    query_gist: str
    query_signature: dict[str, Any]
    raw_candidates: list[EvidenceItem] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ThemeScore:
    gist_similarity: float
    support_compatibility: float
    off_theme_penalty: float
    final_theme_score: float
    reason: str


@dataclass
class EpisodePrior:
    similarity_to_past: float
    positive_pattern_score: float
    negative_pattern_score: float
    final_prior: float
    matched_episode_count: int
    reason: str


@dataclass
class EpisodeRecord:
    query_id: str
    question: str
    query_signature: dict[str, Any]
    selected_evidence_features: list[dict[str, Any]]
    final_answer_score: float
    coverage_final: float
    bridge_final: float
    theme_final: float
    notes: dict[str, Any] = field(default_factory=dict)


@dataclass
class BenchmarkExample:
    example_id: str
    question: str
    answer: str
    supporting_facts: list[str] | None
    context_docs: list[EvidenceItem]
    metadata: dict[str, Any] = field(default_factory=dict)
