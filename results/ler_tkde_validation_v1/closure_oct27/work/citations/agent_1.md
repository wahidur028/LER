# Group 1 (18 keys) — checked directly by the main session on 2026-10-27 after the delegated check was stopped

Sources: OpenAlex API (arXiv-DOI and DOI records), Semantic Scholar API, Hugging Face paper pages/model card, the authors' GitHub README (PathRetriever venue). arxiv.org, aclanthology.org, api.crossref.org, doi.org, openreview.net and proceedings.iclr.cc were unreachable from this host.

Identity: 18 ok, 0 discrepancies. Claims: 15 accurate, 2 partly (barnett2024sevenfailure: failure points are in the body, not the abstract; fang2025kirag: conditioning implied, not stated), 1 not_checkable (chu2024beamaggr: no abstract on the reachable record). Fix suggested: add the CAIN 2024 DOI 10.1145/3644815.3644945 to barnett2024sevenfailure. The Oct-27 Bouchard title matches the posted arXiv title.
