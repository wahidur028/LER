from __future__ import annotations

from .schemas import EvidenceItem


def build_demo_corpus() -> list[EvidenceItem]:
    texts = {
        "p1": "Thomas worked as a professor at Stanford University and studies neuroscience.",
        "p2": "Alzheimer's disease is studied by many neuroscience researchers across several universities.",
        "p3": "Thomas leads a neuroscience lab focused on Alzheimer's disease and memory decline.",
        "p4": "Stanford employs many professors in medicine, computer science, and neuroscience.",
        "p5": "IRCoT performs iterative retrieval for multi-hop question answering.",
        "p6": "HippoRAG builds a knowledge graph from passages and uses Personalized PageRank for associative retrieval.",
        "p7": "Cog-RAG uses a theme hypergraph and an entity hypergraph to guide retrieval from themes to details.",
        "p8": "CogitoRAG constructs gist memory and uses global semantic diffusion for retrieval.",
        "p9": "Bridge-aware retrieval treats an intermediate passage as a clue for finding later-hop evidence.",
        "p10": "ETS searches over evidence sets rather than ranking documents independently.",
        "p11": "Professor Maria works at MIT and researches brain imaging.",
        "p12": "Stanford researchers investigate memory, cognition, and neurodegenerative disease.",
    }
    return [EvidenceItem(evidence_id=k, text=v, source_doc_id=k) for k, v in texts.items()]
