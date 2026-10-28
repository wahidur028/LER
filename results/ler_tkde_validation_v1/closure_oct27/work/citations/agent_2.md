# Agent 2 citation check (18 keys) - 2026-10-27

Keys: gutierrez2024hipporag, gutierrez2025hipporag2, he2024covrag, ho2020twowikimultihopqa, java2026frugalrag, jeong2024adaptiverag, jiang2023flare, jiao2026doctorrag, jin2025longcontextrag, jin2025searchr1, joren2025sufficientcontext, kirichenko2025abstentionbench, lahmy2025sealrag, lee2025setr, leung2026ragerrors, lewis2020retrieval, li2021hopretriever, li2023fe2h

## Counts

- identity_verdict: ok=18, discrepancy=0, UNVERIFIED=0
- claim_verdict: accurate=17, partly=1, inaccurate=0, not_checkable=0
- fetch_status: fetched=1, fetched_via_search=17, unreachable=0

## Keys with field discrepancies

None. All titles, author lists (surnames, order, count), years, venues, volumes, pages, DOIs and eprint numbers in the bib matched the records checked.

## Items needing attention (no bib change required)

- jiao2026doctorrag: arXiv page unreachable. OpenAlex metadata for arXiv:2604.00865 matches the bib exactly (9 authors, title 'Doctor-RAG: A Failure-Aware Repair Framework for ...'), but a v1 mirror listing shows a shorter title ('Doctor-RAG: Failure-Aware Repair for ...') and one search summary claimed six authors. Re-check arxiv.org/abs/2604.00865 (latest version, title, author count) before camera-ready.
- leung2026ragerrors (claim: partly): abstract confirms a taxonomy of RAG error types but does not itself mention 'support lost during ranking' or 'failures despite high recall'; fine as a grouped citation if another cited work carries that specific point, otherwise soften.
- java2026frugalrag / jin2025searchr1: OpenReview ids (uQKtwdJN0o, Rwhi91ideu) could not be verified (bot challenge); venues confirmed via ICLR 2026 proceedings/poster listings and the official COLM 2025 accepted-papers page respectively.
- kirichenko2025abstentionbench: optional pages = {190800--190850} (OpenAlex); volume 38 not confirmable from reachable pages.
- java2026frugalrag: optional eprint = {2507.07634}.

## Method / access note

Access note: from this sandbox arxiv.org/export.arxiv.org, aclanthology.org (incl. preview host), proceedings.neurips.cc/papers.nips.cc, proceedings.iclr.cc/iclr.cc, api.crossref.org, doi.org, dblp.org, ojs.aaai.org, ieeexplore.ieee.org, mlanthology.org, openreview.net (bot challenge) were unreachable; verification used OpenAlex records (DOI / arXiv-DOI lookups), HuggingFace arXiv mirrors (full text), PMLR, colmweb.org and WebSearch listings.

fetch_status 'fetched' = the bib URL itself was fetched (PMLR). 'fetched_via_search' = the primary host was unreachable and the entry was verified against an alternative authoritative record (OpenAlex DOI/arXiv-DOI record, HuggingFace arXiv mirror with full text, official COLM accepted list) plus the WebSearch listing of the primary page. No key was left unreachable.
