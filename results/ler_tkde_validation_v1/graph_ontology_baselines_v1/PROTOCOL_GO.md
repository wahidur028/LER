# GO-v1: Graph RAG (HippoRAG 2) and ontology RAG (OG-RAG) as adapted baselines on the 900-question set

**Status:** version 1.2, frozen (SHA-256 in `PROTOCOL_GO.sha256`).
- Version 1.0 (SHA-256 `df761e31d0fd05d025934c4f1d9ccee09d660099bc6b74253db7e9b12411c340`) was frozen on 2026-11-30
  at 09:28 UTC.
- Version 1.1 (`cc485c2e351a6000…`) added Amendment 1 (section 11).
- Version 1.2 adds Amendment 2 (section 12).
- Both amendments came before any gate decision, and no test question has run.
**Author request (2026-11-30):**
- "we need to compare our system with ontology and graph rag … as adapted baseline";
- "design both carefully and compare with our system";
- the whole-pool run (WP-v1) is paused, so that this study has priority.

## 1. Question
How do the two methods compare with LER, and with the 6 adapted baselines already measured, on the same 900
questions, with the same evidence, the same model and the same scoring?
- **Graph RAG:** HippoRAG 2, Gutiérrez et al., 2025.
- **Ontology RAG:** OG-RAG, Sharma, Kumar and Li, EMNLP 2025.

The comparison covers accuracy, and cost in two parts: indexing and query.

## 2. Methods and code
| Method | Official code | Commit | License | How it is used |
|---|---|---|---|---|
| HippoRAG 2 | `OSU-NLP-Group/HippoRAG` (cloned to `external_baselines/HippoRAG`) | `d5c8329422e0a0b834a15874545cb6a74b4f9b26` (2026-10-06) | MIT | The package is installed unchanged (`pip install --no-deps -e`), in the separate environment `graphrag`. That environment is a copy of `care` and has the same torch 2.5.1 and transformers 5.7.0. Our adapter only injects the language model and the embedding model through the public constructor (section 4) |
| OG-RAG | `microsoft/ograg2` (cloned to `external_baselines/ograg2`) | `768048b92bd74049d2c64627fab7327f6d5ff2bd` (2025-11-04) | MIT | Three repository files do not parse on Python 3.10, and the package imports llama-index and LangChain. Thus the method core is **copied verbatim** into `ograg_core.py`, with file and line provenance and a test that compares the text with the source: `RAG_QUERY_PROMPT`, `ONTOLOGY_JSONLD_DATA_CREATE_TMPL`, `HyperNode`, `HyperEdge`, `OntoHyperGraph` (`from_fact_lists`, `get_relevant_hyperedges`, `get_relevant_hypernodes`, `retrieve_context`), the body of `OntoHyperGraphQueryEngine.from_ontology_path`, `flatten_tree` and `cosine_similarity` |

**HippoRAG 2 version.** The commit is the authors' current code, not the paper release `191f281` (2025-02-27). The
current code differs from the paper release in three rules: phrase-seed weights are averaged over facts, there is one
canonical edge for each node pair with `max()` weights, and the text normalization uses Unicode casefold. The default
hyperparameters are the same. We use the current official code and report the commit.

**OG-RAG method class.** The method is `OntoHyperGraphQueryEngine` (method `ontohypergraph-rag` in `query_llm.py`).
`ontograph_query_engine_copy.py` is an earlier variant with known errors, and it is not used.

## 3. Common frame (the same as the 900-question study, `adapted_baselines_900_v1/PROTOCOL.md`)
- **Questions:** the 900 questions of `adapted_baselines_900_v1/manifest/manifest_900.csv`: cohorts 101, 102 and 103 ×
  100 questions of each dataset.
- **Evidence:** each question's closed pool (`v2_common.closed_pool_passages`), which is the same evidence as LER and
  all the other baselines. In total there are 11,998 pool passages, of which 10,087 are unique. Each method builds
  **one graph for each question, from that question's pool only**. No method sees another question's passages.
- **Model:** `gemma4:latest`, digest `c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb`, Ollama 0.34.2,
  `OLLAMA_NUM_PARALLEL=1`.
  - Every call goes to the native `/api/chat` with `temperature` 0, `top_p` 1, `top_k` 1, `seed` 42, `num_ctx` 32,768
    and `stream` false.
  - Calls run one at a time. There is no SDK retry and no hidden cache.
  - The reasoning mode is fixed by the dev gate (section 6).
- **Embedding model:** BGE-M3, with the weights of `models/hf/bge-m3-safetensors-complete/model.safetensors` (SHA-256
  `993b2248…`) and the tokenizer of `bge-m3-safetensors-tokfix`.
  - Pooling: dense **[CLS] vector, then L2 normalization**, with no instruction prefix, which is the dense method of
    the model card.
  - Maximum length: 2,048 tokens (HippoRAG's `embedding_max_seq_len` default). Float32 on the GPU.
  - Both methods use the same embedding wrapper.
- **Gold use:** none at run time. The methods' gold arguments (`gold_docs`, `gold_answers`) are always `None`.
- **Scoring:** variant B (project EM/F1 with the 2Wiki alias references), the same as `analyze_900.py`. NOT_FOUND or
  an empty answer is scored 0.
- **Executions:** one for each method, as for the 6 earlier adapted baselines.
- **Recorded for each call:** phase (`index` or `query`), purpose (`ner`, `triples`, `filter`, `qa`, `map`, `answer`,
  `reader`), prompt SHA-256, prompt and completion tokens, Ollama durations, wall time, `done_reason`, error, and
  extraction-cache hit (section 3.1).

### 3.1 Extraction cache (indexing only)
- An identical passage that occurs in two questions gives an identical extraction prompt. With temperature 0 and a
  fixed seed, it gives the same output.
- Thus an extraction output is cached by the SHA-256 of the exact prompt, and it is reused when the same prompt occurs
  again. This is standard offline indexing.
- The first call is logged with its cost. A reuse is logged as a cache hit.
- Indexing cost is reported two ways: (a) the real cost, with each unique prompt once; (b) the cost with no sharing,
  where each reuse is counted at its first cost.
- No query-time call is ever cached.

## 4. HippoRAG 2 adaptation
- **Documents:** each pool passage as `f"{title}\n{text}"`, following the repository's `main.py:93`. The passage text
  is not cut.
- **One graph for each question:** a new `HippoRAG` object with its own `save_dir` (`runs/hipporag/graphs/<cohort>/<dataset>/<id>/`).
  The language model and the embedding model are shared objects that are injected.
- **Configuration:** all repository defaults (`utils/config_utils.py`), except the settings that the frame requires:

| Key | Value | Note |
|---|---|---|
| `retrieval_top_k`, `linking_top_k`, `qa_top_k` | 200, 5, 5 | The paper settings (`main.py:117-120`). With 10–20 passages, `retrieval_top_k` has no effect |
| `damping`, `passage_node_weight` | 0.5, 0.05 | Defaults |
| `synonymy_edge_topk`, `synonymy_edge_sim_threshold` | 2047, 0.8 | Defaults. The number of synonymy edges is logged, because the cosine scale of BGE-M3 differs from that of NV-Embed-v2 |
| `max_qa_steps` | 1 | HippoRAG 2 without IRCoT |
| `openie_mode` | `online` | No vLLM |
| `openie_max_workers` | 1 | One request at a time |
| `max_retry_attempts` | 0 | Failures are recorded, not hidden |
| `max_new_tokens` (QA), `openie_ner_max_tokens`, `openie_triple_max_tokens`, filter limit | 2048, 2048, 4096, 512 | Defaults. In mode T, each limit gets 8,192 tokens more (section 6) |
| `rerank_dspy_file_path` | None | The built-in filter prompt, which is identical to `filter_llama3.3-70B-Instruct.json` |
| embedding / LLM | injected objects; `index_identity="gemma4-bge-m3-cls"` | — |

- **Model calls for each question:** 2 indexing calls for each unique passage (NER, then triples), then 1 filter call
  (recognition memory) and 1 QA call. In total 2N + 2, before the extraction cache.
- **QA:** the repository's QA step (`rag_qa_musique` template, top 5 passages, the answer is the text after
  "Answer:"), without change.
- **Failure policy:**
  - If a model call returns an error or empty content, the adapter returns an empty string to the library. The
    library then has no entities or triples from that passage, and the case is counted.
  - A filter failure gives the library's own fallback (dense passage ranking), and it is counted.
  - A question is never skipped.
- **Leakage check (done):** the 10 example questions of the fact filter (2Wiki style) are not among the 4,500 test
  questions or the 1,738 dev questions, and none of their 11 key entity names occurs in a test question.

## 5. OG-RAG adaptation
- **Ontology:** `ontology/wikidata_general_ontology_jsonld.json`.
  - It is a JSON-LD `@context` in the format of the repository's farm ontology.
  - It has 7 classes: Person, CreativeWork, Organization, Place, Country, Event and Award, with readable ids
    (`wdx:…`).
  - The properties come from the Wikidata relations of 2WikiMultihopQA (director, date and place of birth and death,
    spouse, father, mother, child, country of citizenship, educated at, award received, performer, composer, producer,
    …) and from common Wikidata properties of the same classes.
  - Object properties have a class range, so that the model nests the linked object with its name.
  - It was written before any test run and without any look at test questions. It is frozen with this protocol.
  - The ontology is a necessary adaptation, because the method needs a domain ontology and these datasets have none.
- **Document and chunks:**
  - The document of a question is its pool passages in pool order, each as `Title: <title>\n<text>`, with blank lines
    between passages.
  - The chunk size is **2,048 tokens**, with the `cl100k_base` tokenizer. The repository's configurations use 4,096.
    - Reason: in the plumbing test, a 10-passage HotpotQA pool (about 1,400 data tokens) gave 4,906 JSON-LD output
      tokens.
    - A 20-passage MuSiQue pool in one 4,096-token chunk would therefore exceed the 10,000-token mapping limit. The
      cut JSON would then lose all its facts.
    - With 2,048, HotpotQA and 2Wiki pools stay in one chunk, and MuSiQue pools get about 2 chunks.
  - A pool that is longer than one chunk is split at passage boundaries. This differs from the llama-index sentence
    splitter, and it is disclosed.
  - One mapping call is made for each chunk.
- **Mapping call:** `ONTOLOGY_JSONLD_DATA_CREATE_TMPL` verbatim, with `{context_definition}` = the ontology file text
  and `{data}` = the chunk. The call uses JSON output (`format: "json"`, which is the Ollama form of
  `response_format=json_object`) and a limit of 10,000 tokens (`MAX_TOKENS`).
- **Hypergraph:**
  - `load_graph_nodes` (every `@graph` item), `flatten_tree`, the exact-duplicate filter, `str()` values and
    `from_fact_lists`, all verbatim.
  - The order is deterministic: chunks in order, items in order, and unique texts sorted. The original uses
    `os.listdir` and `set()` order.
  - Embeddings: BGE-M3 of every unique key and value string.
  - **Null values are removed before `flatten_tree`.** This follows JSON-LD semantics, where a property with the value
    `null` has no value. The removals are counted.
    - Reason: in the plumbing test, gemma4 wrote every ontology property and gave `null` to 107 of 232 values.
    - The source code turns each `null` into the text `"None"`. That made facts like "director: None", which the
      retrieval preferred, and the answer was "None".
    - Models that leave out unknown properties never produce these values.
  - **Failure policy:** invalid JSON, no `@graph`, or an item that `flatten_tree` cannot read (for example a list
    `@type`) gives no facts from that chunk or item, and the case is counted. A `@graph` that is one object is put into
    a list. A question with no facts gets an empty context.
- **Retrieval:** `retrieve_context` verbatim, with `top_k` = **5** hyperedges (the larger value of the paper's sweep) and
  `nodes_top_k` = **20** (the value that the repository code really uses).
- **Answer:**
  - `RAG_QUERY_PROMPT` verbatim, with `context` = the Python repr of the list of retrieved fact dictionaries, as in the
    repository, and `rules` = [].
  - `query_str` = the question followed by the line `Answer with a short phrase only.`. This format instruction is an
    adaptation for EM/F1 scoring, and it is disclosed. The original prompt has no answer-length rule, and its paper
    used an LLM judge.
  - Limit: 1,024 tokens (`MAX_TOKENS`).
- **Model calls for each question:** about 1 mapping call (more for long pools) and 1 answer call.

## 6. Dev gate: reasoning mode (decided before any test question)
**Why the gate is needed.**
- gemma4 has a hidden reasoning mode. It is the default, and LER's reader uses it.
- The reasoning tokens count against the output limit. A test on 2026-11-30 with a limit of 64 tokens gave empty
  content with reasoning, and a correct answer without it.
- The two methods were designed with models that do not reason, and their limits (for example 512 tokens for the
  HippoRAG filter) assume that.

**Modes:**
- **N:** `think: false` for every call of the method, with the method's own limits.
- **T:** the default reasoning for every call, with each limit raised by 8,192 tokens.

**Dev set:** 30 dev questions, 10 from each dataset. They are drawn with `random.Random(20261130)` from the 1,738
unique dev questions of seeds 43 and 44 (`LER/results/baselines/seed4x/strong_baselines_verified_full300`). There is no
overlap with the test cohorts.

**Rule, for each method separately:**
1. Run both modes on the 30 dev questions.
2. Choose the mode with the higher dev macro F1 (variant-B scorer, dev gold).
3. If the difference is smaller than 0.02 F1, choose the mode with fewer total tokens.

**Also recorded:** format failures, empty contents and filter fallbacks. The rule helps the baselines, because it
takes their better mode. The dev results are reported.

**Gate runs:**
- They use the native pipeline only, without the common reader.
- Command: `go_runner.py --split dev30 --mode {N,T}`, output to `gate/{method}_{mode}/`.
- The decision script is `go_gate.py`, which writes `gate/GATE_DECISION.json`. The test runner refuses any mode other
  than the decided one.

## 7. Secondary variant: common final reader
For each method, the selected evidence is also read by the same final reader as IRCoT and Adaptive-RAG in the
900-question study (`AnswerAgent`, as called by `e4_v2_runner.py:131`, with default settings):
- for HippoRAG 2, its top 5 passages;
- for OG-RAG, each retrieved fact dictionary as one evidence text.

This is 1 more call for each question. It separates the effect of the evidence from the effect of each method's
answer prompt. The native pipeline (sections 4–5) is the primary result.

## 8. Analysis (only after all 900 questions are complete for both methods)
- **Method:** the 900-question analysis (`analyze_900.py` rules), extended to two new methods: HippoRAG 2 and OG-RAG,
  each native, plus the two common-reader variants as secondary rows.
- **Accuracy:** EM and F1 for each cohort, the cohort mean and SD; dataset rows.
- **Contrasts:**
  - **Pre-specified:** LER − HippoRAG 2 and LER − OG-RAG (native), macro F1, paired bootstrap over questions with the
    same draw rules as the 900-question study.
  - **Multiplicity:** the earlier family had 8 contrasts. These 2 are added, so the Bonferroni level is 99.5% for
    10 contrasts. The 95% intervals are also given.
- **Cost:** for each question, query tokens, calls and time. Indexing is given separately: tokens, calls and time, as
  the real and the no-sharing cost. LER has no indexing step, so its indexing cost is 0.
- **Diagnostics:**
  - failure counts;
  - synonymy-edge counts;
  - graph sizes (nodes, facts, hyperedges);
  - gold-passage recall of the HippoRAG 2 top 5 (analysis only, never at run time);
  - the share of empty OG-RAG contexts.

## 9. Order and time
- **GPU:** one job at a time. The paused WP-v1 run continues only after this study.
- **Steps:**
  1. Freeze this protocol.
  2. Run the dev gate: about 2–3 GPU hours.
  3. Run the 900 test questions for OG-RAG, then HippoRAG 2.
  4. Run the common-reader variants.
  5. Analyze, then write the handover and the ZIP.
- **Estimates (planning only, from the plumbing test in mode N):**
  - HippoRAG 2: 2.4 s of model time for each passage (2 calls), so about 7 h of indexing for the 10,087 unique
    passages. Each query takes about 2.3 s.
  - OG-RAG: about 40 s for each 10-passage chunk, so about 13 h.
  - Mode T takes several times longer.
  - The common reader takes about 3–8 s for each question.

## 9a. Plumbing test before the freeze (1 dev question per method; never used for the gate)
**Folder:** `plumbing/`. The runner allows at most 3 dev questions without a frozen protocol, and it marks such runs
`plumbing_before_freeze`.

**HippoRAG 2:**
- 20 indexing calls (NER and triples), no errors.
- Graph: 84 phrase nodes, 85 triples, 7 synonymy edges.
- The fact filter worked, with no fallback.
- The answer was correct, from both the native QA and the common reader.

**OG-RAG:**
- The mapping output was valid JSON-LD with 10 items. The second run was served from the extraction cache.
- This test led to the two OG-RAG design changes above: null removal and chunks of 2,048 tokens.
- After them, the hypergraph had 62 nodes and 50 hyperedges. The answer was the director of the 2015 sequel, not the
  2013 film, which is a method error.

No test question was run.

## 10. Limits stated in advance
1. The ontology is ours, because the method needs a domain ontology. Its quality affects OG-RAG.
2. The graphs are built for each question on 10–20 passages, which is the closed-pool setting shared by all compared
   systems. Both methods were designed for larger corpora.
3. The language and embedding models are the frame's models, not the ones in the original papers
   (Llama-3.3-70B-Instruct with NV-Embed-v2 for HippoRAG 2; GPT-4-class models for OG-RAG).
4. The OG-RAG answer has a short-answer instruction for EM/F1.
5. There is one execution. Run-to-run variation is not estimated for these two methods.

## 11. Amendment 1 (version 1.1, 2026-11-30, before any gate decision)
**What happened.**
- The first gate run (`hipporag_N`, version 1.0) stopped at dev question 7 of 30.
- For one passage, the model's triple output missed a comma between two list items, so it was invalid JSON.
- HippoRAG's `batch_openie` then raises `RuntimeError("Triple extraction failed …")` (`openie_openai.py:279-281`).
  That stops indexing for the whole question.

**Why this is a gap in version 1.0.** Section 4 defines the failure policy for an error or an empty output ("this
passage adds no entities or triples; the question is never skipped"), but it does not cover an output that the
library cannot parse.

**Rule added.** The policy of section 4 now also covers an NER or triple output that the library's own parser cannot
read.
- **How the adapter tests an output:** it uses the library's own steps, in the same order:
  - `fix_broken_generated_json` when the output stopped at the length limit;
  - then `_extract_ner_from_response` for NER, or `_extract_json_list_field(…, "triples")` for triples.
- **What it gives the library:** if the parser raises, the adapter gives an empty result (`{"named_entities": []}` or
  `{"triples": []}`). That passage then adds no entities or triples, and the question continues.
- **What it records:** each replacement, with its request id and reason, in `result.openie_outputs_replaced`.
- **The library stays unchanged.**

**Data excluded.** The 6 dev rows of the stopped run are kept in `gate/_stopped_protocol_v1_hipporag_N/` and are not
used. The gate starts again with all 4 runs under version 1.1.

## 12. Amendment 2 (version 1.2, 2026-11-30, before any gate decision)
**What happened.**
- The gate run `hipporag_N` under version 1.1 stopped at dev question 29 of 30.
- One NER output was `{"named_entities": [["21st century", "13th century", "15th century"], ["Europe"]]}`, which has
  lists inside the list.
- The library's parser accepts it. But the next step inside the library's `try` block,
  `list(dict.fromkeys(entities))`, cannot hash a list. The error then stopped the question
  (`openie_openai.py:241-243`).
- The test of Amendment 1 covered only the parser.

**Rule (replaces the test of Amendment 1).** The adapter runs the **complete list of steps** inside the library's
`try` blocks:
- `ner()`: the length fix, `_extract_ner_from_response`, then `list(dict.fromkeys(…))`;
- `triple_extraction()`: the length fix, `_extract_json_list_field(…, "triples")`, then `filter_invalid_triples`.

If any step raises, the empty result of Amendment 1 is given, and the case is recorded. All later library steps
convert values to strings (`filter_invalid_triples`, `text_processing`), so OpenIE output can no longer stop a
question. Test cases that pass: lists inside the NER list; a triple list with a non-list item; a missing comma; good
NER and good triples are unchanged.

**Safety rule (both methods).**
- If a method's pipeline still raises an unexpected error for one question, the runner gives that question an empty
  answer (scored 0).
- It records the error text in `result.pipeline_error`, and the run continues.
- The number of such questions is reported, so this rule cannot hide a systematic failure.

**Data excluded.** The 28 dev rows of the stopped version-1.1 run are kept in `gate/_stopped_protocol_v1.1_hipporag_N/`
and are not used. The gate starts again with all 4 runs under version 1.2.
