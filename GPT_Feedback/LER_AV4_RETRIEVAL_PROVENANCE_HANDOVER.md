# Handover: provenance of the BM25 + BGE-M3 candidate pools in the cohort-1 open-retrieval experiment (AV4, P = 20 and P = 50)

**Date:** 2026-11-30.
**Prepared by:** Claude Code (Opus 5.5).
**Audience:** a person or agent who must check these answers without access to the conversation.
**Study folder (server):** `RECOVER/reports/ler_tkde_validation_v1/av4_retrieval_provenance_nov30/`.
**Package:** `LER/GPT_Feedback/LER_AV4_RETRIEVAL_PROVENANCE_2026-11-30.zip`. It contains this file, the evidence
copies, the executed code, the corpus, the saved retrieval lists, two check scripts and `MANIFEST.sha256`.

**Method:**
- Only saved run records and code were used.
- No retrieval model, no cross-encoder and no reader was run.
- The only computation was a CPU recomputation of BM25, with the executed class on the saved corpus, and of the
  fusion function, on the saved score lists. Its purpose was to compare with the saved scores and pools.

---

## 0. Key findings
1. **The run.** The experiment is **AV4** (`reports/ler_tkde_validation_v1/AV4/`), started by `run_av4.sh`, with
   runner `opendomain_v2_runner.py`.
   - P = 20: 711 initial abstentions (`AV4/P20`).
   - P = 50: 707 initial abstentions (`AV4/P50`).
   - Both used cohort 101: 1,500 questions, 500 for each dataset.
2. **BM25** is the project's own Python class (`cessa_phase1/retrieval/bm25_retriever.py`, SHA-256 `4dd7f118…`), not a
   library.
   - It indexed the **body text only**, with no title.
   - Tokenization: lowercase, then the regex `[A-Za-z0-9_]+`, for queries and passages. There is no stemming and no
     stopword list.
   - **k1 = 1.5, b = 0.75** (effective values, recorded in the manifest).
   - The saved BM25 list equals a body-only recomputation on **3,000 of 3,000** saved rows, and a title-plus-body
     recomputation on 0 of 3,000.
3. **BGE-M3 dense:**
   - **Checkpoint:** `models/hf/bge-m3-safetensors-tokfix`. The weights are a symbolic link to
     `bge-m3-safetensors-complete/model.safetensors`. Its SHA-256 `993b2248…` is the `BAAI/bge-m3` blob of Hugging Face
     snapshot `9a0624b8…`. The tokenizer and config match snapshot `5617a9f6…` (`refs/main`).
   - **The run recorded no revision and no weight hash [Missing in run records].**
   - **Encoded text:** the body text only, with no title, truncated at 512 tokens.
   - **Embedding:** mean pooling over the non-padding tokens of `last_hidden_state`, then L2 normalization. Queries are
     encoded in the same way, with no instruction prefix.
   - **Ranking:** dot product, which is the cosine.
4. **Fusion (both pool sizes):** min-max normalization over the union of the BM25 top P and the dense top P, with
   absent = 0. Then 0.5·dense + 0.5·BM25, and the top P by (−fused, cpid). The saved pool equals this computation on
   3,000 of 3,000 rows.
5. **P20 and P50 used the same settings.** Their manifests differ only in `config.pool_size`, `fingerprint` and
   `started`. They used the same code hashes and a byte-identical corpus.
6. **No cached index or ranking was loaded.**
   - Each run built its corpus from the cohort-101 question files, built the BM25 index in memory and computed the
     dense embeddings in memory.
   - Each pool size ran in one attempt, with no resume.
7. **Not established [Missing / Unverified]:**
   - the library versions at run time;
   - the effective load dtype of the dense model;
   - fast or slow tokenizer.

   See section 4. Also, if the published BGE-M3 dense rule is the [CLS] vector, the mean pooling of this run is a
   difference from that rule [Unverified from the local files; section 4].

---

## 1. Request (2026-11-30) and scope
The request was to find the code and saved configuration of the cohort-1 open-retrieval experiment and trace the run
that produced its candidate pools. The experiment had 1,500 questions, 500 each from HotpotQA, 2WikiMultihopQA and
MuSiQue. It combined BM25 and BGE-M3 retrieval. It recorded 711 initial abstentions for the top-20 pool and 707 for the
top-50 pool.

The report has to give three things:
1. **BM25:** implementation and version; indexed text; tokenization; effective k1 and b.
2. **BGE-M3:** checkpoint and revision; encoded text; how the embeddings were obtained and normalized; similarity.
3. **Run evidence:** the same settings for both pool sizes; the file and line or the configuration key for each
   answer, with an excerpt.

**Rules of the request:**
- Report a library default only if the executed call and the package version establish it.
- Mark anything else [Missing / Unverified].
- Use the existing run records only.

---

## 2. Run identification
| Item | Value | Evidence |
|---|---|---|
| Run folders | `AV4/P20`, `AV4/P50` | `AV4/P20/status.txt`: `STATUS=COMPLETE`, `P=20`, `QUESTIONS=1500`, `TRIGGERS=711`; `AV4/P50/status.txt`: `P=50`, `TRIGGERS=707` |
| Initial abstentions | 711 (P20), 707 (P50) | `AV4/P2x/scores/scores.json`: `"triggers": 711` / `707`; the `trigger` flags of `backbone.jsonl` give the same counts (check C1) |
| Command | `opendomain_v2_runner.py --root . --pool-size $P --out $OUT/P$P` | `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/run_av4.sh:19` (copy in `code_snapshot/`). All other options are runner defaults, recorded in `run_manifest.json` → `config` |
| Questions | `reports/recover_untouched_test_v1/cohorts/seed101/{dataset}_test500_seed101.jsonl` | Runner line 100; manifest `config.cohort_seed: 101`, `inputs` (file hashes) |
| Times (UTC) | P20: 2026-10-03 21:31:15 to 2026-10-04 02:48:37. P50: 2026-10-04 02:48:54 to 08:08:37 | Manifest `started`; `status.txt` `FINISHED`; `AV4/logs/driver.log` |
| Attempts | One for each pool size, both rc = 0 | `driver.log`: `P=20 attempt 1 rc=0`, `P=50 attempt 1 rc=0` (check C4) |
| Code identity | The 7 code files hashed in the manifests are byte-identical today | Check C2. Thus all line references below are to the executed code |

---

## 3. Answers with evidence
The verbatim excerpts with line numbers are in `outputs/EXCERPTS.md`, which the script generated from the files. The
links below are relative to `RECOVER/`.

### 3.1 BM25
| Question | Answer | File:line or key | Excerpt |
|---|---|---|---|
| Implementation and version | The project's own class `BM25Retriever`; no library. Version = the file hash `4dd7f118c125b451c7c598d30ac90f78abefb7ae942d902fd5faf30bc9309c7a` | `opendomain_v2_runner.py:92`, `:148`; manifest `code."cessa_phase1/retrieval/bm25_retriever.py"` | `bm = BM25Retriever(idx, name="bm25", k1=k1, b=b_, verbose=False)` |
| What the runner gives to BM25 | For each corpus passage: `text` = the body; the title only in `metadata` | `opendomain_v2_runner.py:147` | `idx = [EvidenceItem(evidence_id=p.pid, text=p.text, source_doc_id=p.pid, metadata={"title": p.title}) for p in corpus]` |
| Indexed text | **Body only.** The class looks for a `title` / `title_clean` attribute. `EvidenceItem` has neither, so the title is `""` and `full_text = text` | `bm25_retriever.py:78-81`; `schemas.py:27-37` (fields: evidence_id, text, source_doc_id, retriever_source, score_*, metadata) | `title = str(_get_any(doc, ["title", "title_clean"], ""))` … `full_text = f"{title}. {text}" if title else text` |
| Check of the indexed text | Saved BM25 list = body-only recomputation: P20 1,500/1,500, P50 1,500/1,500. Title + body: 0/1,500 and 0/1,500 | `outputs/verification.json` check C8; standalone check R7 | — |
| Tokenization (passages and queries) | Lowercase, then the regex `[A-Za-z0-9_]+`. No stemming, no stopword list. Characters that are not ASCII letters are dropped (for example "Beyoncé" → `beyonc`). A query term that occurs two times counts two times | `bm25_retriever.py:12-16`, `:82`, `:121`, `:109` | `_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")` / `return _TOKEN_RE.findall(str(text or "").lower())` |
| Effective k1, b | **k1 = 1.5, b = 0.75** | Manifest `bm25.k1`, `bm25.b` (both runs); `opendomain_v2_runner.py:119` and `:122`; check C6: `RuntimeConfig` has no `bm25_k1` / `bm25_b` | `k1, b_ = getattr(rc, "bm25_k1", 1.5), getattr(rc, "bm25_b", 0.75)` → manifest `"bm25": {"b": 0.75, "k1": 1.5}` |
| Scoring formula | idf = log(1 + (N − df + 0.5)/(df + 0.5)); term score = idf·f·(k1 + 1)/(f + k1·(1 − b + b·dl/avgdl)) | `bm25_retriever.py:99`, `:115-116` | `self.idf[term] = math.log(1.0 + (self.n_docs - freq + 0.5) / (freq + 0.5))` |
| Returned list | Only documents with a score above 0, in a stable sort by score, then the top P | `bm25_retriever.py:129-133`; runner `:160` | `scored.sort(key=lambda x: x[0], reverse=True)` |
| Corpus | One corpus for each dataset: every passage of the 500 cohort-101 questions of that dataset, with exact duplicates (same title and text) merged. Sizes: HotpotQA 4,933, 2Wiki 3,341, MuSiQue 6,897 | `opendomain_v2_runner.py:30-54`, `:141-145`; `corpus_stats.json`; `AV4_CORPUS_MANIFEST.json` | `cpid = <ds>:c:sha256(title NUL text)[:16]` |

### 3.2 BGE-M3 dense retrieval (it builds the candidate pool, before the cross-encoder)
| Question | Answer | File:line or key | Excerpt |
|---|---|---|---|
| Checkpoint (path) | `models/hf/bge-m3-safetensors-tokfix` | Manifest `config.dense_model`; `opendomain_v2_runner.py:81` | `ap.add_argument("--dense-model", default="models/hf/bge-m3-safetensors-tokfix")` |
| What the folder holds | The weights and config are symbolic links to `bge-m3-safetensors-complete`. The tokenizer files were added on 2026-10-03 at 21:22–21:23 UTC, after the first AV4 attempt failed (its folder had no tokenizer, and every word became `<unk>`) | `evidence/MODEL_AND_CACHE_FACTS.json`; `evidence/AV4_invalid_missing_tokenizer_README.md`; runner `:79-80` | `tokfix = same weights + the official BGE-M3 tokenizer` |
| Revision | **[Missing in run records]**: the manifest records the path and the tokenizer hashes only. **Linked by hash in the local Hugging Face cache:** (1) the SHA-256 of `model.safetensors` is `993b2248881724788dcab8c644a91dfd63584b6e5604ff2037cb5541e1e38e7e`, the `BAAI/bge-m3` blob under snapshot `9a0624b896d81da7492a910ffa53731274b6cf3d`; (2) `config.json`, `tokenizer_config.json`, `tokenizer.json` and `sentencepiece.bpe.model` match snapshot `5617a9f61b028005a4858fdac845db406aefb181` (`refs/main`). **[Inferred]** that these weights ran: the file is dated 2026-06-11, before the run, but no hash was recorded at run time | Check C12, C13; manifest `dense_tokenizer.files` (`sentencepiece.bpe.model` `cfc8146a…`, `tokenizer.json` `21106b6d…`, `tokenizer_config.json` `a62b2b67…`, `special_tokens_map.json` `8c785abe…`), `dense_tokenizer.vocab_size: 250002` | — |
| Model architecture (stored) | `XLMRobertaModel`, 24 layers, hidden size 1,024, `torch_dtype` float32, saved with transformers 4.33.0 | `evidence/bge-m3-safetensors-complete_config.json` | `"architectures": ["XLMRobertaModel"]`, `"torch_dtype": "float32"` |
| Encoded passage text | **Body only.** It uses the same `_get_any` title rule as BM25, and `EvidenceItem` has no title attribute | `hf_dense_retriever.py:81-83`; `schemas.py:27-37`; runner `:147`, `:149` | `full_text = f"{title}. {text}" if title else text` |
| Loading | `AutoTokenizer.from_pretrained(path)`; `AutoModel.from_pretrained(path, use_safetensors=True)`; `.eval()`. No dtype argument | `hf_dense_retriever.py:99-104` | `model = AutoModel.from_pretrained(model_name, use_safetensors=True,).to(self.device)` |
| Tokenization | `padding=True, truncation=True, max_length=512`; batch 64; the same for queries and passages; **no query instruction prefix** | `hf_dense_retriever.py:127-133`, `:154`; runner `:149-150` | `HFDenseRetriever(idx, …, batch_size=64, normalize_embeddings=True, max_length=512, …)` |
| Embedding | **Mean pooling** over the non-padding tokens of `last_hidden_state` | `hf_dense_retriever.py:137-141` | `emb = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)` |
| Normalization | **L2** (`normalize_embeddings=True`) | `hf_dense_retriever.py:143-144`; runner `:150` | `emb = F.normalize(emb, p=2, dim=1)` |
| Similarity | **Dot product** of the normalized vectors (= cosine); top P by `np.argsort(-scores)` | `hf_dense_retriever.py:156-157`, `:164` | `scores = self.doc_embeddings @ q` |
| When the embeddings were made | At construction, in each run and for each dataset; no disk cache. A module dictionary keeps only the loaded model weights in one process | `hf_dense_retriever.py:11`, `:96-109` | `self.doc_embeddings = self._encode(self.full_texts)` |
| Saved score check | All dense lists have P entries, sorted descending; scores 0.618–0.948, inside [−1, 1] | Check C10 | — |
| Guards in the run | The run stops if the tokenizer vocabulary is smaller than 1,000 or if the dense scores are degenerate | Runner `:101-105`, `:151-153` | `REFUSING: dense tokenizer vocabulary …` |

### 3.3 Fusion into the candidate pool (both pool sizes)
| Item | Answer | Evidence |
|---|---|---|
| Rule | Union of the BM25 top P and the dense top P; min-max normalization of each score list over the union (absent = 0; if all values are equal, all become 1.0); fused = 0.5·dense + 0.5·BM25; sort by (−fused, cpid); keep the top P | `opendomain_v2_runner.py:57-67`; `direct_and_rerank_baselines.py:25-31`; manifest `config.alpha: 0.5`, `fusion_version` |
| Check | `fuse(saved BM25 list, saved dense list, P, 0.5)` = saved fused list = saved pool on 1,500/1,500 (P20) and 1,500/1,500 (P50) | Check C9; standalone R8 |
| Unit tests at build time | 8 of 8 pass (fusion before truncation, the documented formula, and others) | `evidence/AV4_AV4_FUSION_TESTS.json` |

### 3.4 Run evidence: the same settings for both pool sizes, and no cache
| Claim | Evidence |
|---|---|
| The same settings | Every manifest key is equal except `config.pool_size` (20 / 50), `fingerprint` and `started` (check C3). Equal keys include the 7 code hashes, `bm25`, `config.alpha`, `config.dense_model`, `dense_tokenizer` and `fusion_version` |
| The same corpus | The corpus files, the passage maps and `corpus_stats.json` are byte-identical in P20 and P50 (check C5) |
| The same command | `run_av4.sh:19` with only `$P` changed |
| No cached index or ranking | The corpus is built and written in the run (runner `:141-145`). The BM25 index is built in memory (`:148`). The dense embeddings are computed in memory (`hf_dense_retriever.py:109`). Saved pools are used only on a resume (runner `:136`, `:157`), and there was no resume (check C4) |

---

## 4. [Missing / Unverified]
| Item | Status | What is known |
|---|---|---|
| Library versions at run time (transformers, tokenizers, torch, numpy) | **[Missing]** | The run recorded only `python` 3.10.19 and `platform`. Today: transformers 5.7.0 (installed 2026-04-29), tokenizers 0.22.2 (2026-04-29), torch 2.5.1 (CUDA 12.4), numpy 2.2.5 (2026-06-09) (`evidence/LIBRARY_FACTS.json`). The install dates are before the run, but this does not prove the version that ran |
| Effective load dtype of the dense model | **[Unverified]** | The call gives no dtype. `config.json` stores `torch_dtype` float32. The default rule depends on the transformers version, which is not recorded |
| Fast or slow tokenizer | **[Unverified]** | `AutoTokenizer` defaults depend on the library version. `tokenizer.json` is present, and `tokenizer_config.json` names `XLMRobertaTokenizer` |
| Model revision | **[Missing in run records]**, linked by hash | Section 3.2: the weight hash and the Hugging Face cache snapshot ids were found after the run, not recorded by it |
| Pooling compared with the published BGE-M3 dense rule | **[Unverified]** | To my knowledge, the published BGE-M3 dense mode uses the normalized [CLS] vector. The local model folder cannot confirm it: `modules.json` names a `1_Pooling` folder that is missing (`MODEL_AND_CACHE_FACTS.json`: `complete_has_1_Pooling_folder: false`). The code comment says the SentenceTransformer loader "hits a broken/incompatible pooling config" (`hf_dense_retriever.py:43-44`). This run used mean pooling. If the published rule is [CLS], that difference must be disclosed |
| `schemas.py` and `config.py` unchanged since the run | Date evidence only | They are not in the manifest hash list. Their file dates (2026-04-29 and 2026-05-03) are before the run (check C13). Check C8 confirms the effect of `schemas.py` on the BM25 indexed text. The dense indexed text depends on the same file |

---

## 5. Verification done
### 5.1 Server script `code/verify_av4_retrieval.py` (`outputs/verification.json`: 13 of 13 pass, 173 s)
| Id | Check |
|---|---|
| C1 | 711 / 707 in `status.txt`, `scores.json` and the backbone trigger flags; 1,500 questions; status COMPLETE |
| C2 | The 7 hashed code files are byte-identical today |
| C3 | The manifests differ only in pool_size, fingerprint and started |
| C4 | One attempt for each pool size, rc = 0; no REFUSING or Traceback in the run logs |
| C5 | The corpus, passage maps and corpus stats are identical in P20 and P50, and they agree with `AV4_CORPUS_MANIFEST.json` |
| C6 | `RuntimeConfig` has no `bm25_k1` / `bm25_b`; the manifests record 1.5 / 0.75 |
| C7 | `EvidenceItem` has no `title` / `title_clean` attribute |
| C8 | BM25 body-only recomputation = saved list on 3,000 / 3,000 rows; title + body on 0 / 3,000 |
| C9 | Fusion recomputation = saved fused list = saved pool on 3,000 / 3,000 rows |
| C10 | The dense lists have P entries, sorted, in [−1, 1] |
| C11 | The `tokfix` tokenizer files = the manifest hashes; vocabulary 250,002 |
| C12 | Weight SHA-256 = cache blob of snapshot `9a0624b8…`; config and tokenizer = snapshot `5617a9f6…` (refs/main); symbolic links as stated |
| C13 | The weights, config, `tokfix` files, `schemas.py` and `config.py` are dated before the P20 start |
| C14 | Library facts (informational) |

### 5.2 Standalone script `code/recheck_from_package.py` (10 checks, package files only)
**Checks:**
- R1: the code snapshot equals the manifest hashes.
- R2: the manifest difference.
- R3: 711 / 707.
- R4: corpus identity.
- R5: no title attribute.
- R6: no bm25 attributes in `RuntimeConfig` (needs PyYAML).
- R7: BM25 body only.
- R8: fusion.
- R9: the dense lists.
- R10: the model and cache facts agree.

**Result:** all 10 pass on the unzipped package (section 6).

---

## 6. How to validate
**With the ZIP only** (Python 3.9+; standard library; PyYAML optional):
```bash
unzip LER_AV4_RETRIEVAL_PROVENANCE_2026-11-30.zip && cd LER_AV4_RETRIEVAL_PROVENANCE_2026-11-30
LC_ALL=C sha256sum -c MANIFEST.sha256                          # expect every line "OK"
python3 code/recheck_from_package.py --root . --sample 50      # quick: about 10 s
python3 code/recheck_from_package.py --root .                  # all 3,000 rows: about 3 min; expect all_pass true, 10 checks
```

**On the server** (full chain, including the weight hash and the Hugging Face cache):
```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
/home/jovyan/anaconda3/envs/care/bin/python -I reports/ler_tkde_validation_v1/av4_retrieval_provenance_nov30/code/verify_av4_retrieval.py
```

**Manual spot checks:**
- Open `outputs/EXCERPTS.md`. Each excerpt has the file SHA-256 and the file's own line numbers.
- Compare one row of `export/retrieval_lists_P20.jsonl` with `AV4/P20/backbone.jsonl` on the server.

---

## 7. Package contents
| Folder | Content |
|---|---|
| `/` | `HANDOVER.md`, `MANIFEST.sha256` |
| `outputs/` | `verification.json` (server checks), `EXCERPTS.md` (verbatim code with line numbers), `outputs_run.log` |
| `evidence/` | Copies of: both run manifests, `status.txt`, `scores.json`, `corpus_stats.json`, `AV4_CORPUS_MANIFEST.json`, `AV4_FUSION_TESTS.json`, `driver.log`, `smoke.log`, the README of the invalid first attempt, the model-folder config files, `DOWNLOAD_NOTE.txt`, the `tokfix` tokenizer config files, `MODEL_AND_CACHE_FACTS.json` (file sizes, dates, symbolic links, hashes, cache snapshot map) and `LIBRARY_FACTS.json` |
| `code_snapshot/` | Copies of the executed code, with their original paths: the 7 hashed files, `run_av4.sh`, `cessa_phase1/__init__.py`, `schemas.py`, `config.py`, `retrieval/__init__.py` |
| `export/` | `corpus_{hotpotqa,2wiki,musique}.jsonl` (one copy; identical in P20 and P50) and `retrieval_lists_P20.jsonl` / `retrieval_lists_P50.jsonl`. Each line holds: question, saved BM25 list, saved dense list, fused list, pool ids, trigger flag |
| `code/` | `verify_av4_retrieval.py` (server) and `recheck_from_package.py` (standalone) |

**Not included:** the model weights (2.27 GB) and the raw `backbone.jsonl` files (14 MB and 34 MB). Their retrieval
fields are in `export/`.

## 8. Notes for the manuscript (no text drafted)
These facts may need disclosure where the open-retrieval setup is described:
1. BM25 and BGE-M3 indexed the **passage body without the title**.
2. BM25 is an in-house implementation, with k1 = 1.5, b = 0.75 and an ASCII regex tokenizer.
3. The dense vectors use **mean pooling**, with L2 normalization and cosine similarity, and no query instruction.
4. The "open" corpus for each dataset is the union of the passages of the 500 cohort questions of that dataset
   (4,933 / 3,341 / 6,897 passages). It is not an external corpus.
5. The hybrid is 0.5/0.5 over min-max normalized scores, with fusion before the cut to P.
