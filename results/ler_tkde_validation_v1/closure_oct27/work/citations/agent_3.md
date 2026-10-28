# Citation check, agent 3 (18 keys) — 2026-10-27

## Counts

- identity_verdict: ok=17, discrepancy=1, UNVERIFIED=0
- claim_verdict: accurate=15, partly=2, inaccurate=0, not_checkable=1
- fetch_status: fetched=17, fetched_via_search=1, unreachable=0

## Network caveat

arxiv.org, export.arxiv.org, aclanthology.org, api.crossref.org, doi.org and proceedings.iclr.cc were unreachable from this environment (connection refused / timeout on every attempt, both via WebFetch and curl). ACL entries were therefore verified against the ACL Anthology's own XML data files (acl-org/acl-anthology on GitHub) plus OpenAlex DOI records; arXiv entries against OpenAlex (DOI 10.48550/arXiv.*), Semantic Scholar and Hugging Face records of the arXiv entries; the FnT IR article against OpenAlex; the ICLR paper against its OpenReview note (ICLR 2025 Oral); Ollama against GitHub and its release API. Consequence: all bibliographic fields were checked, but the *latest arXiv version number/date* for the five arXiv preprints (li2026stec, mo2026factgrounding, qian2026budgetaware, qwenteam2025qwen3, song2025r1searcher) is UNVERIFIED; only first-posting dates are confirmed, and no published version was found for any of them on the pages checked.

## Keys with discrepancies (bib fields)

- ling2026thor: author 'Xu, Ronald' -> 'Xu, Ronald X.' (Anthology record); title 'Theta--Gamma' -> 'Theta-Gamma' (plain hyphen). Fix: `author = {Ling, Ziyang and Xu, Ronald X. and Sun, Mingzhai}`, `title = {{THOR}: A Theta-Gamma Hierarchical Oscillatory Reasoning Framework for Multi-hop {QA}}`. Pages/DOI/venue all correct.
- qwenteam2025qwen3 (convention only, identity ok): arXiv lists 60 named authors; bib's '{Qwen Team}' follows the authors' official BibTeX. No change required.

## Keys with claim issues

- shao2023iterretgen (partly): the Iter-RetGen abstract explicitly contrasts itself with 'recent work which interleaves retrieval with generation when completing a single output'; main text l.117/l.235 call Iter-RetGen 'interleav[ing]'. Fix: say Iter-RetGen 'alternates/iterates retrieval and generation' (the supplement row already does). Minor wording.
- ling2026thor (partly): abstract supports the iterative planner/local-retrieval/verification-repair description; 'training-free' is not stated in the abstract and the full text was unreachable, so it is unconfirmed (not contradicted). Confirm from the THOR paper.
- mavi2024multihop (not_checkable): 'Such artifacts can bias HotpotQA' is not addressed by the abstract; full text unreachable.

## Special-care items

- li2026stec: manuscript 'STEC compresses evidence for final answer selection' matches the abstract verbatim: 'we propose STEC, an evidence compression framework for final answer selection in multi-hop QA ... (1) Answer-Level Evidence Compression ... (2) Evidence-Guided Answer Verification, which compares these representations and selects the final answer from the candidate set.' Identity ok (6 authors, title, eprint 2607.10795, posted 2026-07-12). Verdict: accurate.
- ling2026thor: Anthology record 2026.acl-long.935 = 'THOR: A Theta-Gamma Hierarchical Oscillatory Reasoning Framework for Multi-hop QA', Ziyang Ling, Ronald X. Xu, Mingzhai Sun, ACL 2026 Long Papers, pp. 20410-20437, DOI 10.18653/v1/2026.acl-long.935. Only the middle initial and the dash differ from the bib (see above).

## All other keys

li2024selfroute, li2025searcho1, li2026s2grag, mo2026factgrounding, moskvoretskii2025adaptive, muhamed2026refusalbench, ollama2026software, qian2026budgetaware, song2025r1searcher, song2025trustalign, srinivasan2024recoverr, su2024dragin, sun2023rankgpt: identity ok, claim accurate, no replacement needed. Ollama v0.34.2 release confirmed (2026-09-15).
