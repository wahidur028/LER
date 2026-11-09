# Evaluation inputs for cohorts 2 and 3 (seeds 102 and 103)

| Cohort | Questions (HotpotQA / 2Wiki / MuSiQue) | 2Wiki alias references | MuSiQue aliases |
|---|---|---|---|
| 102 | 500 / 500 / 500 | 288 of 500 have extra 2Wiki references | 145 of 500 MuSiQue questions have `answer_aliases` |
| 103 | 500 / 500 / 500 | 283 of 500 have extra 2Wiki references | 138 of 500 MuSiQue questions have `answer_aliases` |

**What each file holds** (original fields and identifiers, unchanged):

* HotpotQA (`id`): question, `answer`, `supporting_facts`, `context` (titles and sentences), `type`, `level`.
* 2Wiki (`_id`): question, `answer`, `supporting_facts`, `evidences`, `context` (stored as JSON-encoded strings
  in the original file), `type`.
* MuSiQue (`id`): question, `answer`, `answer_aliases`, `paragraphs` (with `is_supporting`),
  `question_decomposition`, `answerable`.
* `*_ids_seedNNN.txt`: question ids in file order.

**2Wiki aliases.** The cohort files carry only the 2Wiki `answer`. The alias references used by the adopted
scoring (variant B) come from the official 2Wiki release (`data_ids.zip`, SHA-256 664013d34f169ed5223aedde0c8f013ac6be9568426966319240f722867c5b2d) through
`shared/2wiki_alias_mapping/alias_refs.json` ({_id: [extra reference strings]}); `reference_mapping.csv` gives
per-question provenance (answer_id, alias and demonym counts). These two files cover cohorts 101-103 together.
To keep populations separate, `cohortNNN/2wiki_alias_refs_seedNNN.json` and
`cohortNNN/2wiki_reference_mapping_seedNNN.csv` are per-cohort subsets (kind `generated`, values unchanged).
`data_ids.zip` itself is not included.

**Hash checks.** Every question file matches the hash in `cohort_manifest.json` and the `inputs` hashes of every
AV2_AV3, four-policy and CR-v1 run of its cohort; `alias_refs.json` matches `join_report.json`. 2Wiki id order in
each `_ids_` file equals the order in the question file. See `MANIFEST.tsv`.

**Reference code** (not inputs): `score_v2.py` (GoldV2) and `alias_patch.py`.

**Scope.** Byte copies of existing files plus a few generated descriptive files (kind `generated` in
`MANIFEST.tsv`). No inference, retrieval, encoding or scoring was run; no frozen code or result was changed;
no manuscript was edited; nothing was committed or pushed.

**Manifest.** `MANIFEST.tsv` maps every packaged file to its original source path (relative to
`/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/`), size, SHA-256 and line count, and lists every recorded hash
the file was checked against. The build stops on any mismatch, so every listed check passed.
