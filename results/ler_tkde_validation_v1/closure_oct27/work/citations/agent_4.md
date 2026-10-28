# Agent 4 citation check (19 keys) - 2026-10-27

## Counts

- identity_verdict: ok=19
- claim_verdict: accurate=18, partly=1
- fetch_status: fetched=16, fetched_via_search=3

## Bibliographic discrepancies

- None. All 19 entries match the fetched OpenAlex records (title, author list/order/count, year, venue, volume, pages, DOI/eprint) and, where OpenAlex lacked the published record (tang2025mbarag COLING, wang2026targ TMLR, xiong2021mdr ICLR), the search snippets of the publisher pages.

## Claim-check issues

- wang2025deepnote (partly): main:275: 'use distinct correction mechanisms' -> 'use distinct correction or note-refinement mechanisms'

## Caveats (read before acting)

- Environment: aclanthology.org (and its preview mirror), arxiv.org, export.arxiv.org, neurips.cc, papers.nips.cc, iclr.cc, ojs.aaai.org, api.crossref.org, doi.org, dblp.org and jmlr.org were connection-refused from this sandbox; openreview.net served a bot-check page; Semantic Scholar rate-limited most calls; a read-proxy route was denied by policy and not used. Verification therefore relies on OpenAlex (Crossref-derived metadata and abstracts) plus search-engine snippets of the publisher pages. No field was taken from memory.
- OpenAlex page ranges for the two EMNLP 2025 main entries (taguchi2025adaptivek 20116--20141, wang2025proprag 6223--6238) differ from the bib by a constant +11; the Anthology records (via search snippets) agree with the bib, so this is treated as an OpenAlex artifact, not a bib error. A direct Anthology check is recommended if the environment allows it.
- fetched_via_search (3): tang2025mbarag (COLING record), wang2026targ (TMLR record), xiong2021mdr (ICLR record) - the published-venue facts come from search snippets of aclanthology.org / jmlr.org / iclr.cc, with title and authors confirmed against OpenAlex arXiv records.
- Preprints (wu2025srrag v3 2026-01-06; yan2024crag v3 2024-10-07): no published version found on the pages checked. Version numbers/dates come from search snippets because arxiv.org could not be loaded.
- Optional enrichments (not discrepancies): sun2025dynamicrag doi 10.52202/085713-5620 (OpenAlex); wang2025corag pages 66673--66700 (OpenAlex).
- Claims verified against abstracts only; details that live in paper bodies (HotpotQA hyperlink-based bridge construction, MDR hop conditioning, CRAG three-way action mapping, MuSiQue answer aliases) are marked as such in claim_evidence and were not contradicted by anything fetched.

## Per-key table

| key | identity | claim | fetch | note |
|---|---|---|---|---|
| sun2025dynamicrag | ok | accurate | fetched | NeurIPS 2025; vol 38 via snippet |
| taguchi2025adaptivek | ok | accurate | fetched | OpenAlex pages +11 offset (artifact) |
| tang2025mbarag | ok | accurate | fetched_via_search | COLING record via snippet only |
| trivedi2022musique | ok | accurate | fetched | - |
| trivedi2023ircot | ok | accurate | fetched | - |
| wang2025astuterag | ok | accurate | fetched | - |
| wang2025corag | ok | accurate | fetched | OpenReview URL unverifiable (bot check) |
| wang2025deepnote | ok | partly | fetched | 'correction' is a loose label; suggest 'correction or note-refinement' |
| wang2025proprag | ok | accurate | fetched | OpenAlex pages +11 offset (artifact) |
| wang2026targ | ok | accurate | fetched_via_search | TMLR record via snippet only; arXiv v1 had different title |
| wen2025knowyourlimits | ok | accurate | fetched | - |
| wu2025srrag | ok | accurate | fetched | preprint v3 (2026-01-06); no published version found |
| xiong2021mdr | ok | accurate | fetched_via_search | ICLR venue via snippet; hop-conditioning from paper body |
| yan2024crag | ok | accurate | fetched | preprint v3 (2024-10-07); no published version found |
| yang2018hotpotqa | ok | accurate | fetched | hyperlink claim from paper body |
| zhang2024beamretrieval | ok | accurate | fetched | Anthology prints 'Liu Yong'; bib form fine |
| zhang2026weakestlink | ok | accurate | fetched | arXiv title variant ('Law'); bib uses published title |
| zhou2026ralmsknow | ok | accurate | fetched | - |
| zhuang2024efficientrag | ok | accurate | fetched | - |
