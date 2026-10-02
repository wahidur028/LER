# LER source evidence

Extracted read-only from the supplied LER-main.zip. Each block uses line numbers from the source file, not this document. Quoted comments are repository statements, not independent audit conclusions.

## A01 Reader contract

`anchored_cascade/reader.py`

SHA-256: `3fbf799d7dc8f3209aaee69410bf62922785376d7a268120132b9b2966b8c502`

```text
  24 | def _norm(t: Any) -> str:
  25 |     t = str(t or "").lower().strip()
  26 |     t = re.sub(r"\b(a|an|the)\b", " ", t)
  27 |     t = re.sub(r"[^a-z0-9\s]", " ", t)
  28 |     return re.sub(r"\s+", " ", t).strip()
  29 | 
  30 | 
  31 | def is_not_found(v: Any) -> bool:
  32 |     return str(v or "").strip().upper() == "NOT_FOUND"
```

```text
  64 | class GroundedReader:
  65 |     def __init__(self, client: Any, legacy_agent: Any, max_chars_per_doc: int = 1800,
  66 |                  max_docs: int = 8, verify: bool = False, allow_retry: bool = True):
  67 |         self.client = client                 # OllamaClient-compatible: .generate(prompt) -> str
  68 |         self.legacy = legacy_agent           # archived AnswerAgent instance (for post-processing parity)
  69 |         self.max_chars_per_doc = int(max_chars_per_doc)
  70 |         self.max_docs = int(max_docs)
  71 |         self.verify = bool(verify)
  72 |         self.allow_retry = bool(allow_retry)
  73 | 
  74 |     # ------------------------------------------------------------------
  75 |     def format_evidence(self, docs: list) -> str:
  76 |         blocks = []
  77 |         for i, d in enumerate(docs[: self.max_docs], start=1):
  78 |             text = str(getattr(d, "text", "") or "")
  79 |             if len(text) > self.max_chars_per_doc:
  80 |                 text = text[: self.max_chars_per_doc] + "..."
  81 |             blocks.append(f"[{i}] {d.source_doc_id}\n{text}")
  82 |         return "\n\n".join(blocks) if blocks else "No evidence."
  83 | 
  84 |     def build_prompt(self, question: str, evidence: str, answer_type: str, family: str, options: list[str],
  85 |                      retry: bool = False) -> str:
  86 |         opt = ""
  87 |         if options:
  88 |             opt = ("This question asks you to choose between named options. The answer must be exactly one of: "
  89 |                    + " | ".join(options) + "\n")
  90 |         retry_line = ("A previous attempt answered NOT_FOUND. Re-read every document, combine facts across documents "
  91 |                       "(for example: find the person in one document, then find the fact about that person in another), "
  92 |                       "and answer if the evidence supports it.\n") if retry else ""
  93 |         return (
  94 |             "You are a careful multi-hop question answering system.\n"
  95 |             "Use ONLY the evidence documents below. Do not use outside knowledge.\n"
  96 |             "Most questions need facts from two or more documents combined.\n"
  97 |             f"{opt}{retry_line}"
  98 |             "First copy the sentence(s) from the evidence that support the answer, verbatim.\n"
  99 |             "Then give the shortest exact answer: a name, title, date, number, place, or yes/no.\n"
 100 |             "If the evidence really does not contain the answer, write NOT_FOUND as the answer.\n\n"
 101 |             "Output format (two lines, nothing else):\n"
 102 |             "Support: <verbatim sentence(s) from the evidence>\n"
 103 |             "Answer: <short answer or NOT_FOUND>\n\n"
 104 |             f"Expected answer type: {answer_type} ({family})\n\n"
 105 |             f"Question: {question}\n\n"
 106 |             f"Evidence:\n{evidence}\n\n"
 107 |             "Support:"
 108 |         )
```

```text
 125 |     def grounding(self, answer: str, quote: str, evidence_text: str, options: list[str]) -> tuple[bool, bool]:
 126 |         ev = _norm(evidence_text)
 127 |         q = _norm(quote)
 128 |         quote_found = bool(q) and (q in ev or (len(q) > 60 and q[:60] in ev))
 129 |         a = _norm(answer)
 130 |         if a in {"yes", "no"}:
 131 |             return quote_found, True
 132 |         grounded = bool(a) and (a in ev or any(a == _norm(o) for o in options))
 133 |         return quote_found, grounded
```

```text
 144 |     def read(self, question: str, docs: list, answer_type: str = "fact", family: str = "unknown") -> ReadResult:
 145 |         t0 = time.perf_counter()
 146 |         res = ReadResult()
 147 |         options = question_options(question)
 148 |         evidence = self.format_evidence(docs)
 149 |         ev_text = " ".join(f"{d.source_doc_id} {d.text}" for d in docs[: self.max_docs])
 150 |         prompt = self.build_prompt(question, evidence, answer_type, family, options)
 151 |         res.prompt_chars = len(prompt)
 152 |         raw = self.client.generate(prompt)
 153 |         res.generation_calls += 1
 154 |         quote, ans = self.parse(raw)
 155 |         ans = self.legacy._clean_answer(ans)
 156 |         ans = self.legacy._canonicalize_answer_for_em(ans, question, answer_type)
 157 |         if is_not_found(ans) and self.allow_retry:
 158 |             raw2 = self.client.generate(self.build_prompt(question, evidence, answer_type, family, options, retry=True))
 159 |             res.generation_calls += 1
 160 |             q2, a2 = self.parse(raw2)
 161 |             a2 = self.legacy._canonicalize_answer_for_em(self.legacy._clean_answer(a2), question, answer_type)
 162 |             if not is_not_found(a2):
 163 |                 raw, quote, ans = raw2, q2, a2
 164 |                 res.notes["recovered_by_retry"] = True
 165 |         res.raw, res.quote = raw, quote
 166 |         if is_not_found(ans):
 167 |             res.answer = "NOT_FOUND"; res.reason = "model_abstained"
 168 |         else:
 169 |             # snap to a named option when the model paraphrases one
 170 |             if options:
 171 |                 for o in options:
 172 |                     if _norm(o) and (_norm(o) in _norm(ans) or _norm(ans) in _norm(o)):
 173 |                         ans = o; break
 174 |             qf, gr = self.grounding(ans, quote, ev_text, options)
 175 |             res.quote_found, res.grounded = qf, gr
 176 |             if not gr:
 177 |                 res.answer = "NOT_FOUND"; res.reason = "rejected_ungrounded"; res.notes["rejected_answer"] = ans
 178 |             else:
 179 |                 if self.verify:
 180 |                     v = self.client.generate(self.verify_prompt(question, ans, quote or evidence[:1500]))
 181 |                     res.generation_calls += 1
 182 |                     res.verify_pass = str(v).strip().lower().startswith("yes")
 183 |                     if not res.verify_pass:
 184 |                         res.answer = "NOT_FOUND"; res.reason = "rejected_by_verifier"; res.notes["rejected_answer"] = ans
 185 |                     else:
 186 |                         res.answer = ans; res.reason = "answered_verified"
 187 |                 else:
 188 |                     res.answer = ans; res.reason = "answered_grounded"
 189 |         res.latency_ms = (time.perf_counter() - t0) * 1000.0
 190 |         return res
```

## A02 Passage identity and manifest routing

`anchored_cascade/cascade_runner.py`

SHA-256: `c426326f03b9d5b923c41aa472d01bc5ed12c1940face5c0d90e161ddf458d08`

```text
 105 |     return p.parse_args()
 106 | 
 107 | 
 108 | def load_examples(root: Path, dataset_files: dict, needed: set):
 109 |     from cessa_phase1.evaluation.benchmark_loader import load_benchmark
 110 |     ex = {}
 111 |     for ds, path in dataset_files.items():
 112 |         for e in load_benchmark(ds, root / path if not Path(path).is_absolute() else path):
 113 |             if (ds, str(e.example_id)) in needed:
 114 |                 ex[(ds, str(e.example_id))] = e
 115 |     return ex
 116 | 
 117 | 
 118 | def write_line(path: Path, row: dict):
 119 |     with path.open("a", encoding="utf-8") as h:
 120 |         h.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
 121 | 
```

```text
 140 |         if args.limit > 0:
 141 |             manifest = manifest[: args.limit]
 142 |         dataset_files = parse_dataset_files(args.dataset_file)
 143 |         needed = {(m["dataset"], m["example_id"]) for m in manifest}
 144 |         examples = load_examples(root, dataset_files, needed)
 145 |         missing = [k for k in needed if k not in examples]
 146 |         if missing:
 147 |             raise RuntimeError(f"{len(missing)} manifest rows not found in dataset files, e.g. {missing[:3]}")
 148 | 
 149 |         existing = set()
 150 |         if rows_path.exists():
 151 |             for l in rows_path.open(encoding="utf-8"):
 152 |                 if l.strip():
 153 |                     r = json.loads(l); existing.add((r["dataset"], r["example_id"]))
 154 | 
 155 |         (out / "run_manifest.json").write_text(json.dumps({
 156 |             "schema_version": "recover.anchored_cascade.run_manifest.v1",
 157 |             "root": str(root), "manifest": str(args.manifest), "dataset_files": {k: str(v) for k, v in dataset_files.items()},
 158 |             "stages": sorted(stages), "k_add": args.k_add, "reader": args.reader, "verify": args.verify,
 159 |             "retry": not args.no_retry, "link_first": not args.no_link_first,
 160 |             "k_adaptive": args.k_adaptive, "k_add_max": args.k_add_max,
 161 |             "reader_max_docs": args.reader_max_docs,
 162 |             "reader_simple_prompt": args.reader_simple_prompt,
 163 |             "rank_mode": args.rank_mode, "gold_used": args.rank_mode in NEEDS_GOLD,
 164 |             "ollama_model": args.ollama_model, "reranker_model": args.reranker_model, "seed": args.seed,
 165 |             "trigger_source": "frozen manifest of backbone NOT_FOUND triggers; gold never loaded",
 166 |             "incumbent_evidence_policy": "never removed (monotone augmentation)",
 167 |             "corpus_mode": "union_corpus" if args.corpus_file else "example_context_docs",
 168 |             "python": sys.version, "platform": platform.platform(),
 169 |         }, indent=2, sort_keys=True), encoding="utf-8")
 170 | 
 171 |         client = OllamaClient(model=args.ollama_model, base_url=args.ollama_base_url, timeout=600)
 172 |         _lk = {"verbose": False, "use_ollama": True,
 173 |                "model": args.ollama_model, "base_url": args.ollama_base_url}
 174 |         if args.reader_max_docs is not None:
 175 |             _lk["max_docs_for_prompt"] = int(args.reader_max_docs)
 176 |         if args.reader_max_spans is not None:
 177 |             _lk["max_candidate_spans"] = int(args.reader_max_spans)
 178 |         legacy = AnswerAgent(**_lk)
 179 |         if args.reader_simple_prompt:
 180 |             import os as _os
 181 |             _os.environ["RECOVER_SIMPLE_EXTRACTIVE_QA_PROMPT"] = "1"
 182 |         _rk = {"verify": args.verify, "allow_retry": not args.no_retry}
 183 |         if args.reader_max_docs is not None:
 184 |             _rk["max_docs"] = int(args.reader_max_docs)
```

```text
 226 |             """returns (answer, meta dict) for the chosen reader arm, with exact token counts"""
 227 |             c = Cost()
 228 |             t0 = time.perf_counter()
 229 |             if reader_name == "grounded":
 230 |                 with count_generation(c):
 231 |                     r = reader.read(ctx.question, docs, answer_type=answer_type, family=family)
 232 |                 meta = {"raw": r.raw[:600], "quote": r.quote[:400], "grounded": r.grounded, "quote_found": r.quote_found,
 233 |                         "verify_pass": r.verify_pass, "reason": r.reason, "notes": r.notes}
 234 |                 ans = r.answer
 235 |             else:
 236 |                 with count_generation(c):
 237 |                     res = legacy.answer(ctx, SearchState(selected=list(docs)))
 238 |                 ans = str(res.answer or "NOT_FOUND").strip(); meta = {"reason": res.reasoning[:300]}
 239 |             meta.update({"generation_calls": c.generation_calls,
```

```text
 250 |         processed = 0; answered = 0
 251 |         for m in manifest:
 252 |             key = (m["dataset"], m["example_id"])
 253 |             if key in existing:
 254 |                 continue
 255 |             e = examples[key]
 256 |             if corpus:
 257 |                 # open-domain: the pool is what first-stage retrieval returned for THIS question
 258 |                 pool_ids = m.get("pool_doc_ids") or [d.source_doc_id for d in e.context_docs]
 259 |                 pool_docs = [corpus[(m["dataset"], tnorm(x))] for x in pool_ids
 260 |                              if (m["dataset"], tnorm(x)) in corpus]
 261 |                 if not pool_docs:
 262 |                     raise RuntimeError(f"no pool documents resolved from the corpus for {key}")
 263 |             else:
 264 |                 pool_docs = list(e.context_docs)
 265 |             bymap = {tnorm(d.source_doc_id): d for d in pool_docs}
 266 |             incumbents = [bymap[tnorm(x)] for x in m["incumbent_doc_ids"] if tnorm(x) in bymap]
 267 |             units, gist, sig = extractor.extract(e.question)
 268 |             ctx = QueryContext(query_id=e.example_id, question=e.question, support_units=units, query_gist=gist, query_signature=sig)
 269 |             answer_type = sig.get("answer_type", "fact"); family = sig.get("question_family", "unknown")
 270 |             row = {"schema_version": "recover.anchored_cascade.row.v1", "source": m["source"], "dataset": m["dataset"],
 271 |                    "example_id": m["example_id"], "question": e.question, "backbone_answer": m["backbone_answer"],
 272 |                    "incumbent_doc_ids": [d.source_doc_id for d in incumbents], "pool_size": len(pool_docs),
 273 |                    "answer_type": answer_type, "question_family": family, "comparator": m.get("comparator", {}),
 274 |                    "reader": args.reader, "stages_enabled": sorted(stages), "k_add": args.k_add,
 275 |                    "rank_mode": args.rank_mode, "k_adaptive": args.k_adaptive,
 276 |                    "stage1": None, "stage2": None, "final_answer": "NOT_FOUND", "final_stage": 0,
 277 |                    "total_generation_calls": 0, "total_cross_encoder_pairs": 0, "total_retrieval_calls": 0,
 278 |                    "total_latency_ms": 0.0, "total_prompt_tokens": 0, "total_completion_tokens": 0,
 279 |                    "total_tokens": 0}
 280 |             final = "NOT_FOUND"; stage_of_final = 0
 281 |             if 1 in stages:
 282 |                 ans, meta = read_with(args.reader, ctx, incumbents, answer_type, family)
 283 |                 row["stage1"] = {"answer": ans, "doc_ids": [d.source_doc_id for d in incumbents], **meta}
 284 |                 row["total_generation_calls"] += meta["generation_calls"]; row["total_latency_ms"] += meta["latency_ms"]
 285 |                 row["total_prompt_tokens"] += meta.get("prompt_tokens", 0)
 286 |                 row["total_completion_tokens"] += meta.get("completion_tokens", 0)
 287 |                 if not is_not_found(ans):
 288 |                     final, stage_of_final = ans, 1
 289 |             if 2 in stages and is_not_found(final):
 290 |                 k_here, k_info = (adaptive_k(units, incumbents, k_max=args.k_add_max)
 291 |                                   if args.k_adaptive else (args.k_add, {}))
 292 |                 row["k_used"] = k_here
 293 |                 if k_info:
 294 |                     row["k_adaptive_info"] = k_info
 295 |                 hop = completer.complete(e.question, incumbents, pool_docs, k_here,
 296 |                                          gold_doc_ids=gold_docs.get(key))
 297 |                 docs = list(incumbents) + list(hop.added)
 298 |                 ans, meta = read_with(args.reader, ctx, docs, answer_type, family)
 299 |                 row["stage2"] = {"answer": ans, "doc_ids": [d.source_doc_id for d in docs], "added_doc_ids": [d.source_doc_id for d in hop.added],
 300 |                                  "ranked_pool_ids": hop.ranked_ids, "linked_ids": hop.linked_ids,
 301 |                                  "cross_encoder_pairs": hop.cross_encoder_pairs, "hop_latency_ms": hop.latency_ms,
 302 |                                  "rank_mode": hop.mode, "scores": hop.scores, **meta}
 303 |                 row["total_generation_calls"] += meta["generation_calls"]; row["total_cross_encoder_pairs"] += hop.cross_encoder_pairs
 304 |                 row["total_prompt_tokens"] += meta.get("prompt_tokens", 0)
 305 |                 row["total_completion_tokens"] += meta.get("completion_tokens", 0)
 306 |                 row["total_latency_ms"] += meta["latency_ms"] + hop.latency_ms
 307 |                 if not is_not_found(ans):
 308 |                     final, stage_of_final = ans, 2
 309 |             row["total_tokens"] = row["total_prompt_tokens"] + row["total_completion_tokens"]
```

## A03 Reranking and oracle

`anchored_cascade/hop_completion.py`

SHA-256: `18eee0a42fa803d5303642f860697a37dbe7649d10efa1dc128646aa69eaf761`

```text
  33 | def tnorm(t: Any) -> str:
  34 |     t = str(t or "").lower()
  35 |     t = re.sub(r"[^a-z0-9\s]", " ", t)
  36 |     return re.sub(r"\s+", " ", t).strip()
```

```text
  63 |     def build_query(self, question: str, incumbents: list) -> str:
  64 |         if self.mode in ("ce_question", "ce_question_link"):
  65 |             return question
  66 |         snippet = " ".join(f"{d.source_doc_id}: {str(d.text)[: self.snippet_chars]}" for d in incumbents)
  67 |         return f"{question}\nAlready known: {snippet}"
  68 | 
  69 |     @staticmethod
  70 |     def linked_candidates(incumbents: list, candidates: list) -> set:
  71 |         inc_text = tnorm(" ".join(str(d.text) for d in incumbents))
  72 |         return {tnorm(d.source_doc_id) for d in candidates
  73 |                 if tnorm(d.source_doc_id) and tnorm(d.source_doc_id) in inc_text}
  74 | 
  75 |     def complete(self, question: str, incumbents: list, pool: list, k_add: int,
  76 |                  gold_doc_ids: set | None = None) -> HopResult:
  77 |         t0 = time.perf_counter()
  78 |         inc_ids = {tnorm(d.source_doc_id) for d in incumbents}
  79 |         candidates = [d for d in pool if tnorm(d.source_doc_id) not in inc_ids]
  80 |         res = HopResult(mode=self.mode, query=self.build_query(question, incumbents))
  81 |         if not candidates or k_add <= 0:
  82 |             res.latency_ms = (time.perf_counter() - t0) * 1000.0
  83 |             return res
  84 | 
  85 |         linked = self.linked_candidates(incumbents, candidates)
  86 |         res.linked_ids = sorted(linked)
  87 | 
  88 |         if self.mode == "oracle":
  89 |             if gold_doc_ids is None:
  90 |                 raise ValueError("oracle mode requires gold_doc_ids")
  91 |             gold = {tnorm(g) for g in gold_doc_ids}
  92 |             order = ([d for d in candidates if tnorm(d.source_doc_id) in gold] +
  93 |                      [d for d in candidates if tnorm(d.source_doc_id) not in gold])
  94 |         elif self.mode == "random":
  95 |             order = candidates[:]
  96 |             _random.Random(self.seed + abs(hash(question)) % 100000).shuffle(order)
  97 |         elif self.mode == "link_only":
  98 |             # linked candidates first (pool order among them), then nothing else is preferred
  99 |             order = ([d for d in candidates if tnorm(d.source_doc_id) in linked] +
 100 |                      [d for d in candidates if tnorm(d.source_doc_id) not in linked])
 101 |         else:
 102 |             scores = self.reranker.score(res.query, candidates)
 103 |             res.cross_encoder_pairs = len(candidates)
 104 |             res.scores = {str(d.source_doc_id): float(s) for d, s in zip(candidates, scores)}
 105 |             order = [d for _, d in sorted(zip(scores, candidates), key=lambda x: -x[0])]
 106 |             if self.link_first and linked:
 107 |                 order = ([d for d in order if tnorm(d.source_doc_id) in linked] +
 108 |                          [d for d in order if tnorm(d.source_doc_id) not in linked])
 109 | 
 110 |         res.ranked_ids = [str(d.source_doc_id) for d in order]
 111 |         res.added = order[:k_add]
 112 |         res.latency_ms = (time.perf_counter() - t0) * 1000.0
 113 |         return res
```

## A04 MuSiQue labels and passage identity

`cessa_phase1/evaluation/datasets/musique.py`

SHA-256: `204b6b8ac900a1b6d6f26a9889808000bf470f89f87601cc95ed4f43ec885f76`

```text
   6 | def _paragraphs_to_docs(paragraphs) -> tuple[list[EvidenceItem], list[str]]:
   7 |     docs = []
   8 |     gold = []
   9 |     for idx, p in enumerate(paragraphs or []):
  10 |         title = str(p.get('title') or p.get('idx') or p.get('paragraph_id') or f'para_{idx}')
  11 |         text = p.get('paragraph_text') or p.get('text') or p.get('paragraph') or ''
  12 |         docs.append(EvidenceItem(evidence_id=f'{title}__{idx}', source_doc_id=title, text=text, retriever_source='benchmark_context', metadata={'title': title}))
  13 |         if bool(p.get('is_supporting', False)) and title not in gold:
  14 |             gold.append(title)
  15 |     return docs, gold
  16 | 
  17 | def load_musique_examples(path: str | Path) -> list[BenchmarkExample]:
  18 |     rows = read_jsonlike_rows(path)
  19 |     examples = []
  20 |     for idx, row in enumerate(rows):
  21 |         docs, gold = _paragraphs_to_docs(row.get('paragraphs', row.get('context', [])))
  22 |         if not gold:
  23 |             for key in ['supporting_paragraphs', 'supporting_titles', 'supporting_facts']:
  24 |                 vals = row.get(key)
  25 |                 if vals:
  26 |                     gold = [str(v.get('title') if isinstance(v, dict) else v[0] if isinstance(v, list) else v) for v in vals]
  27 |                     break
  28 |         answer = row.get('answer', '')
  29 |         if not answer and row.get('golden_answers'):
  30 |             answer = row['golden_answers'][0]
  31 |         examples.append(BenchmarkExample(example_id=str(row.get('id') or row.get('_id') or f'musique_{idx}'), question=row['question'], answer=answer, supporting_facts=gold, context_docs=docs, metadata={'dataset': 'musique', 'num_context_docs': len(docs)}))
```

## A05 Open-domain corpus and candidate selection

`anchored_cascade/opendomain_runner.py`

SHA-256: `4dab5120ff854de307b9929cd214e725759ad204b9f4565c572198da7204efc9`

```text
 105 |             "corpus": "union of every paragraph of every question in the cohort, per dataset",
 106 |             "root": str(root), "dataset_files": {k: str(v) for k, v in dataset_files.items()},
 107 |             "dense_model_name": args.dense_model_name, "reranker_model": args.reranker_model,
 108 |             "ollama_model": args.ollama_model, "seed": args.seed, "gold_used": False,
 109 |             "python": sys.version, "platform": platform.platform(),
 110 |         }, indent=2, sort_keys=True), encoding="utf-8")
 111 | 
 112 |         def is_nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
 113 | 
 114 |         reset_gpu_peak()
 115 |         total = processed = triggered = 0
 116 |         t0_all = time.perf_counter()
 117 | 
 118 |         for dataset, path in sorted(dataset_files.items()):
 119 |             examples = load_benchmark(dataset, path, limit=None, seed=args.seed, shuffle=False)
 120 |             total += len(examples)
 121 | 
 122 |             # ---- build the union corpus, deduplicated by document id -----------------------
 123 |             union, seen = [], set()
 124 |             for ex in examples:
 125 |                 for d in ex.context_docs:
 126 |                     did = str(d.source_doc_id)
 127 |                     if did not in seen:
 128 |                         seen.add(did)
 129 |                         union.append(d)
 130 |             cf = out / f"corpus_{dataset}.jsonl"
 131 |             with cf.open("w", encoding="utf-8") as h:
 132 |                 for d in union:
 133 |                     h.write(json.dumps({"doc_id": str(d.source_doc_id), "text": str(d.text)},
 134 |                                        ensure_ascii=False) + "\n")
 135 |             print(f"UNION CORPUS {dataset}: {len(union)} unique documents from "
 136 |                   f"{len(examples)} questions -> {cf.name}", flush=True)
 137 | 
 138 |             # one pipeline over the whole union corpus; built once per dataset
 139 |             pipeline = CESSAPipeline(**{k: v for k, v in {
 140 |                 "corpus": union, "verbose": False, "memory_dir": str(out / "memory" / dataset),
 141 |                 "enable_theme": False, "enable_episode": False, "use_ollama": True,
 142 |                 "pipeline_settings": pipeline_cfg, "runtime_settings": runtime,
 143 |                 "retrieval_mode": "hybrid_rerank", "support_extractor_type": "heuristic",
 144 |             }.items() if k in inspect.signature(CESSAPipeline.__init__).parameters})
 145 |             agent = add_if_supported(AnswerAgent, {
 146 |                 "verbose": False, "use_ollama": True,
 147 |                 "model": args.ollama_model, "base_url": args.ollama_base_url})
 148 | 
 149 |             for ex in examples:
 150 |                 key = (dataset, str(ex.example_id))
 151 |                 if key in existing:
 152 |                     continue
 153 |                 q = str(ex.question)
 154 |                 cost = Cost()
 155 |                 with count_retrieval(pipeline, cost), count_generation(cost), cost:
 156 |                     # first stage over the union corpus
 157 |                     sparse = pipeline.sparse.search(q, top_k=args.pool_size)
 158 |                     dense = pipeline.semantic.search(q, top_k=args.pool_size)
 159 |                     merged, seen_ids = [], set()
 160 |                     for item in list(sparse) + list(dense):
 161 |                         did = str(getattr(item, "source_doc_id", "") or getattr(item, "evidence_id", ""))
 162 |                         if did and did not in seen_ids:
 163 |                             seen_ids.add(did)
 164 |                             merged.append(item)
 165 |                     pool = merged[: args.pool_size]
 166 |                     # cross-encoder rerank down to m
 167 |                     scores = reranker.score(q, pool)
```

## A06 Judge evidence reconstruction

`anchored_cascade/exp_e5_judge.py`

SHA-256: `416383dc6477528b7e6f13af935a0a393bbcf955dbc1db6429bd7ab7f105d971`

```text
 105 |     # gold and document text, loaded only for scoring and for the evidence the judge sees
 106 |     gold, doctext = {}, {}
 107 |     for v in a.dataset_file:
 108 |         ds, path = v.split("=", 1)
 109 |         pp = Path(path); pp = pp if pp.is_absolute() else root / pp
 110 |         for e in load_benchmark(ds, pp):
 111 |             k = (ds, str(e.example_id))
 112 |             gold[k] = [str(e.answer)]
 113 |             for d in e.context_docs:
 114 |                 doctext[(ds, tnorm(d.source_doc_id))] = str(d.text)
 115 |         idk = "_id" if ds == "2wiki" else "id"
 116 |         for line in pp.open(encoding="utf-8"):
 117 |             if line.strip():
 118 |                 r = json.loads(line)
 119 |                 k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
 120 |                 if k in gold:
 121 |                     gold[k] += [str(x) for x in (r.get("answer_aliases") or [])]
 122 | 
 123 |     client = OllamaClient(model=a.judge_model, base_url=a.judge_url, timeout=600)
 124 |     judged_path = out / "judgements.jsonl"
 125 |     done = set()
 126 |     if judged_path.exists():
 127 |         for l in judged_path.open(encoding="utf-8"):
 128 |             if l.strip():
 129 |                 j = json.loads(l)
 130 |                 done.add((j["dataset"], j["example_id"]))
 131 | 
 132 |     t0 = time.perf_counter()
 133 |     for i, r in enumerate(admitted, 1):
 134 |         key = (r["dataset"], r["example_id"])
 135 |         if key in done:
 136 |             continue
 137 |         stage = r.get(f"stage{r['final_stage']}") or {}
 138 |         ev_ids = stage.get("doc_ids") or r.get("incumbent_doc_ids") or []
 139 |         evidence = "\n\n".join(f"[{n}] {d}\n{doctext.get((r['dataset'], tnorm(d)), '')[:1200]}"
 140 |                                for n, d in enumerate(ev_ids, 1))
 141 |         prompt = JUDGE_PROMPT.format(question=r["question"], answer=r["final_answer"], evidence=evidence)
 142 |         try:
 143 |             raw = client.generate(prompt)
 144 |         except Exception as exc:
 145 |             print(f"  judge error on {key}: {type(exc).__name__}", flush=True)
 146 |             continue
 147 |         v = parse_verdict(raw)
```

```text
 162 | 
 163 |     judged = [json.loads(l) for l in judged_path.open(encoding="utf-8") if l.strip()]
 164 |     print(f"\njudged {len(judged)} answers with {a.judge_model}")
 165 | 
 166 |     # ---------------- agreement analysis --------------------------------------------------------
 167 |     agree = Counter()
 168 |     for j in judged:
 169 |         bench = "exact" if j["benchmark_em"] == 1 else ("partial" if j["benchmark_f1"] > 0 else "zero")
 170 |         agree[(bench, j["judge_correct"])] += 1
 171 |     corr = Counter(j["judge_correct"] for j in judged)
 172 |     supp = Counter(j["judge_supported"] for j in judged)
 173 |     n = max(1, len(judged))
 174 | 
 175 |     # the number the paper needs: answers the benchmark scores zero but the judge calls correct
 176 |     false_negatives = [j for j in judged if j["benchmark_f1"] == 0 and j["judge_correct"] == "yes"]
 177 |     true_errors = [j for j in judged if j["benchmark_f1"] == 0 and j["judge_correct"] == "no"]
 178 | 
 179 |     summary = {
 180 |         "judge_model": a.judge_model, "n_admitted_judged": len(judged),
 181 |         "judge_correct": {k: v for k, v in corr.items()},
 182 |         "judge_supported": {k: v for k, v in supp.items()},
 183 |         "judge_correct_rate": corr["yes"] / n,
 184 |         "judge_supported_rate": supp["yes"] / n,
 185 |         "benchmark_exact_rate": sum(1 for j in judged if j["benchmark_em"] == 1) / n,
 186 |         "agreement_matrix": {f"{b}|{c}": v for (b, c), v in agree.items()},
 187 |         "benchmark_zero_but_judge_correct": len(false_negatives),
 188 |         "benchmark_zero_and_judge_incorrect": len(true_errors),
 189 |         "note": ("answers the benchmark scores zero but an independent judge calls correct are "
 190 |                  "evidence that EM/F1 understates the method; the reverse are genuine errors"),
 191 |     }
 192 |     (out / "judge_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
```

## A07 Human evidence reconstruction

`anchored_cascade/exp_e5_items_with_text.py`

SHA-256: `7d43599da3799ce76fa08d2a4709f63e4d38effb40e863fba8d1c76f385c8d51`

```text
  29 |     from cessa_phase1.evaluation.benchmark_loader import load_benchmark
  30 | 
  31 |     doctext = {}
  32 |     for v in a.dataset_file:
  33 |         ds, path = v.split("=", 1)
  34 |         for e in load_benchmark(ds, Path(path)):
  35 |             for d in e.context_docs:
  36 |                 doctext[(ds, tnorm(d.source_doc_id))] = str(d.text)
  37 | 
  38 |     jrows = {}
  39 |     for line in a.judgements.open(encoding="utf-8"):
  40 |         r = json.loads(line)
  41 |         jrows[(r["dataset"], str(r["example_id"]))] = r
  42 | 
  43 |     items, missing = [], 0
  44 |     with a.key.open(encoding="utf-8") as h:
  45 |         for k in csv.DictReader(h):
  46 |             r = jrows[(k["dataset"], k["example_id"])]
  47 |             evid = []
  48 |             for did in r["evidence_doc_ids"]:
  49 |                 txt = doctext.get((k["dataset"], tnorm(did)))
  50 |                 if txt is None:
  51 |                     missing += 1
  52 |                 evid.append({"title": did, "text": txt or "(passage text unavailable)"})
  53 |             items.append({"item_id": k["item_id"], "question": r["question"],
  54 |                           "proposed_answer": r["answer"], "evidence": evid})
  55 |     assert len(items) == sum(1 for _ in open(a.key)) - 1
  56 |     a.out.write_text(json.dumps({"n": len(items), "missing_texts": missing, "items": items},
  57 |                                 ensure_ascii=False, indent=1), encoding="utf-8")
```

## A08 Retry and client options

`cessa_phase1/llm/ollama_client.py`

SHA-256: `40f7e66d3e601db68220f9cdd35706da20112035b75d0050c90d6262d9c27c03`

```text
  19 |     def generate(self, prompt: str, system: str = "", seed: int = 42) -> str:
  20 |         messages = []
  21 |         if system:
  22 |             messages.append({"role": "system", "content": system})
  23 |         messages.append({"role": "user", "content": prompt})
  24 | 
  25 |         resp = requests.post(
  26 |             f"{self.base_url}/api/chat",
  27 |             json={
  28 |                 "model": self.model,
  29 |                 "messages": messages,
  30 |                 "stream": False,
  31 |                 "options": {
  32 |                     "temperature": 0.0,
  33 |                     "top_p": 1.0,
  34 |                     "top_k": 1,
  35 |                     "seed": int(seed),
  36 |                 },
  37 |             },
  38 |             timeout=self.timeout,
  39 |         )
  40 |         resp.raise_for_status()
  41 |         return resp.json()["message"]["content"]
```

## A09 Cost definition

`anchored_cascade/score_e11_aggregate_cost.py`

SHA-256: `31860f847a0d03f86edbbc05d03ec3bcb6ddfd9b85d0ff260e69d66111e7f1a4`

```text
  89 |     ARMS = []
  90 |     def single(label, d, ctx_needed):
  91 |         ARMS.append(("single", label, Path(d), None, ctx_needed))
  92 |     def cond(label, bb, casc, ctx_needed):
  93 |         ARMS.append(("cond", label, Path(bb), Path(casc), ctx_needed))
  94 | 
  95 |     # as-shipped reader (8-document cap)
  96 |     single("rerank K=4  (shipped)", E1 / "ctx_top4", 8)
  97 |     single("rerank K=8  (shipped)", E1 / "ctx_top8", 8)
  98 |     single("no rerank, whole pool (shipped)", E1 / "ctx_all", 8)
  99 |     cond("LER k=2     (shipped)", E1 / "ctx_top4", E1 / "ler_k2", 8)
 100 |     # unconstrained reader
 101 |     single("rerank K=4  (unconstrained)", E9 / "d_K4_unconstrained", 25)
 102 |     single("rerank K=8  (unconstrained)", E9 / "d_K8_unconstrained", 25)
 103 |     single("rerank K=16 (unconstrained)", E9 / "d_K16_unconstrained", 25)
 104 |     single("whole pool  (unconstrained)", E9 / "b4_all_constraints", 25)
 105 |     if E10:
 106 |         cond("LER k=2     (unconstrained)", E10 / "bb_k4_unconstrained",
 107 |              E10 / "ler_k2_unconstrained", 25)
 108 |         cond("LER k=4     (unconstrained)", E10 / "bb_k4_unconstrained",
 109 |              E10 / "ler_k4_unconstrained", 25)
 110 | 
 111 |     rows = []
 112 |     for kind, label, p1, p2, ctxn in ARMS:
 113 |         bb = jl(p1 / "backbone_rows.jsonl")
 114 |         if not bb:
 115 |             continue
 116 |         casc = {}
 117 |         if kind == "cond":
 118 |             casc = {(r["dataset"], r["example_id"]): r for r in jl(p2 / "cascade_rows.jsonl")}
 119 |             if not casc:
 120 |                 continue
 121 |         F1, EM = {}, {}
 122 |         pt = ct = gen = ce = rc = lat = 0.0
 123 |         repaired = 0
 124 |         for r in bb:
 125 |             k = (r["dataset"], r["example_id"])
 126 |             if k not in gold:
 127 |                 continue
 128 |             ans = r["predicted_answer"]
 129 |             if kind == "cond" and nf(ans) and k in casc:
 130 |                 ans = casc[k]["final_answer"]
 131 |                 repaired += 1
 132 |             EM[k], F1[k] = sc(ans, k)
 133 |             pt += r["prompt_tokens"]; ct += r["completion_tokens"]
 134 |             gen += r["generation_calls"]; ce += r["cross_encoder_pairs"]
 135 |             rc += r["retrieval_calls"]; lat += r["latency_ms"]
 136 |             if kind == "cond" and k in casc:
 137 |                 c = casc[k]
 138 |                 pt += c.get("total_prompt_tokens", 0); ct += c.get("total_completion_tokens", 0)
 139 |                 gen += c.get("total_generation_calls", 0)
 140 |                 ce += c.get("total_cross_encoder_pairs", 0)
 141 |                 rc += c.get("total_retrieval_calls", 0); lat += c.get("total_latency_ms", 0)
 142 |         n = len(F1)
 143 |         correct = sum(EM.values())
 144 |         rows.append({"arm": label, "n": n, "f1": macro(F1), "em": macro(EM),
 145 |                      "correct": correct, "repaired": repaired,
 146 |                      "prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct,
 147 |                      "gen_calls": gen, "ce_pairs": ce, "retrieval_calls": rc,
 148 |                      "latency_s": lat / 1000, "ctx_needed": ctxn,
 149 |                      "reranker_peak_mb": peak_mb(p1),
 150 |                      "predicted_prefill_s": (pt * us_per_prompt_token / 1e6
 151 |                                              if us_per_prompt_token else None)})
```

```text
 155 |            f"{'CE':>6} {'wall s':>8} {'tok/correct':>12}")
 156 |     print(hdr); print("-" * len(hdr))
 157 |     for r in sorted(rows, key=lambda x: -x["f1"]):
 158 |         tpc = r["total_tokens"] / max(r["correct"], 1)
 159 |         print(f"{r['arm']:34} {r['f1']:6.4f} {r['em']:6.4f} {r['correct']:8.0f} "
 160 |               f"{r['total_tokens']:9.0f} {r['gen_calls']:6.0f} {r['ce_pairs']:6.0f} "
 161 |               f"{r['latency_s']:8.1f} {tpc:12.0f}")
 162 | 
 163 |     # marginal cost against the cheapest arm that any deployment would consider
 164 |     ref = min(rows, key=lambda r: r["total_tokens"]) if rows else None
 165 |     if ref:
 166 |         print(f"\nMARGINAL COST over {ref['arm']} ({ref['correct']:.0f} correct, "
 167 |               f"{ref['total_tokens']:.0f} tokens)")
 168 |         print(f"  {'arm':34} {'+correct':>9} {'+tokens':>9} {'tokens per extra correct':>26}")
 169 |         for r in sorted(rows, key=lambda x: -x["f1"]):
 170 |             dc = r["correct"] - ref["correct"]
```

## A10 Scoring input paths

`anchored_cascade/supplement_numbers.py`

SHA-256: `6141d421c3cfb3e92154ed6734de2f172f5a605d4b8e389cedf83ca75188b524`

```text
 130 |         if nf(a): abst[k[0]] += 1
 131 |         ems[k], f1s[k] = gold.score(k, a)
 132 |     p, m = macro_of(f1s); pe, me = macro_of(ems)
 133 |     return {"n": sum(n.values()), "macro_f1": m, "macro_em": me, "per_dataset_f1": p, "per_dataset_em": pe,
 134 |             "abstention_rate": sum(abst.values())/sum(n.values()), "per_dataset_abstention": {ds: abst[ds]/n[ds] for ds in n}}
 135 | 
 136 | def main():
 137 |     ap = argparse.ArgumentParser(description=__doc__)
 138 |     ap.add_argument("--root", type=Path, default=Path("."))
 139 |     ap.add_argument("--out", type=Path, default=Path("reports/supplement_recompute"))
 140 |     a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root))
 141 |     out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
 142 |     from common import stratified_bootstrap_delta
 143 |     U = root / "reports/recover_untouched_test_v1"; E = root / "reports/experiments"
 144 |     cohort = lambda s: [(ds, U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl") for ds in DATASETS]
 145 |     R = {}
 146 | 
 147 |     # ---- closed-pool taxonomy + coverage on all three held-out cohorts (pool-level A/B/C) ----
 148 |     R["closed_pool_taxonomy"] = {}
 149 |     for s in (101, 102, 103):
 150 |         g = Gold(root, cohort(s))
 151 |         bb = {(r["dataset"], r["example_id"]): r for r in jl(U / f"seed{s}/backbone/backbone_rows.jsonl")}
 152 |         casc = jl(U / f"seed{s}/main_stage2/cascade_rows.jsonl")
 153 |         tax = taxonomy(g, casc, lambda k, r: bb[k]["pool_doc_ids"])
 154 |         R["closed_pool_taxonomy"][f"seed{s}"] = {**tax, "coverage": coverage(g, casc)}
 155 |         print(f"[closed seed{s}] n={tax['n']} A={tax['A']} ({tax['A_pct']:.1f}%) B={tax['B']} ({tax['B_pct']:.1f}%) C={tax['C']} psi={tax['psi_pct']:.1f}%  (report seed101: 168/315/0)")
 156 | 
 157 |     # ---- E3 open domain (cohort seed101) ----
 158 |     g101 = Gold(root, cohort(101)); R["e3_open_domain"] = {}
 159 |     for P in (20, 50):
 160 |         bb_rows = jl(E / f"e3_backbone_P{P}/backbone_rows.jsonl"); bb = {(r["dataset"], r["example_id"]): r for r in bb_rows}
 161 |         casc = jl(E / f"e3_ler_P{P}/cascade_rows.jsonl")
 162 |         tax = taxonomy(g101, casc, lambda k, r: bb[k]["pool_doc_ids"]); e2e = end_to_end(g101, bb_rows, casc)
 163 |         tt = trigger_table(g101, casc); tt.pop("_f1s")
 164 |         R["e3_open_domain"][f"P{P}"] = {"taxonomy": tax, "coverage": coverage(g101, casc), "end_to_end": e2e, "trigger_subset": tt,
 165 |                                        "corpus_size_by_dataset": {r["dataset"]: r.get("corpus_size") for r in bb_rows}}
 166 |         print(f"[E3 P={P}] A/B/C = {tax['A_pct']:.1f}/{tax['B_pct']:.1f}/{tax['C_pct']:.1f} psi={tax['psi_pct']:.1f}% | e2e {e2e['backbone_macro_f1']:.4f}->{e2e['ler_macro_f1']:.4f} d={e2e['delta']:+.4f} {e2e['ci95']} changed={e2e['answers_changed']} (report P20: 9.1/8.2/82.6, 0.3436->0.3756; P50: 10.9/15.5/73.6, 0.3660->0.4149)")
 167 | 
 168 |     # ---- E2 second reader (cohort seed103) ----
 169 |     g103 = Gold(root, cohort(103))
 170 |     bb_rows = jl(E / "e2_backbone_qwen/backbone_rows.jsonl"); casc = jl(E / "e2_ler_qwen/cascade_rows.jsonl")
 171 |     e2e = end_to_end(g103, bb_rows, casc); tt = trigger_table(g103, casc); tt.pop("_f1s")
```

## A11 Included versus excluded raw datasets

`data/README.md`

SHA-256: `12fdded30d16a0eba86f134435841aa13416fbabcc527e086f85e84a373658a3`

```text
   1 | # Data
   2 | 
   3 | ## What is included
   4 | 
   5 | `benchmarks/official/{hotpotqa,2wiki,musique}_dev.jsonl` — the 300-question live cohort (100 per dataset), in the
   6 | loader's expected format. This is the cohort behind the 94-trigger results and every ablation.
   7 | 
   8 | `cohort_ids/dev300_seed4{2,3,4}_cohort.txt` — `dataset<TAB>question_id` for the three 900-question development
   9 | cohorts (300 per dataset per seed). These identify the questions; the questions themselves are **not**
  10 | redistributed here.
  11 | 
  12 | ## What is not included, and how to get it
  13 | 
  14 | The seed cohorts are drawn from the full development sets of each benchmark. Download them from the original
  15 | releases and place them as below, then pass them with `--dataset-file`:
  16 | 
  17 | | Dataset | Source | Expected path |
  18 | |---|---|---|
  19 | | HotpotQA (distractor dev) | https://hotpotqa.github.io | `data/benchmarks/full_validation/hotpotqa_validation.jsonl` |
  20 | | 2WikiMultihopQA (dev) | https://github.com/Alab-NII/2wikimultihop | `data/benchmarks/full_validation/2wiki_validation.jsonl` |
  21 | | MuSiQue (MuSiQue-Ans dev) | https://github.com/StonyBrookNLP/musique | `data/benchmarks/full_validation/musique_validation.jsonl` |
  22 | 
  23 | Each file is JSON Lines, one question per line, with the original fields of that benchmark
  24 | (`_id`/`id`, `question`, `answer`, `context`/`paragraphs`, `supporting_facts`). The loaders in
  25 | `cessa_phase1/evaluation/datasets/` read the original formats directly.
  26 | 
  27 | To select a cohort:
  28 | 
  29 | ```bash
  30 | python - <<'PY'
  31 | import json
  32 | keep = {l.split('\t')[1].strip() for l in open('data/cohort_ids/dev300_seed43_cohort.txt')
```

## A12 Sentence survival already investigated

`diagnostics/sentence_survival.output.txt`

SHA-256: `0dac07b3d7bda5ce76d1fd40b5f1a359db5ffda4912a774771d23638ee956c53`

```text
   1 | 
   2 | === LIVE backbone evidence (triggered): full-gold-coverage cases, do gold sentences survive the sentence filter? ===
   3 |   ('2wiki', 'SOME_GOLD_SENTENCE_DROPPED') 2
   4 |   ('2wiki', 'all_gold_sentences_kept') 8
   5 |   ('ALL', 'SOME_GOLD_SENTENCE_DROPPED') 2
   6 |   ('ALL', 'all_gold_sentences_kept') 28
   7 |   ('hotpotqa', 'all_gold_sentences_kept') 6
   8 |   ('musique', 'all_gold_sentences_kept') 14
   9 |   ex: {"ds": "2wiki", "q": "Why did Grand Duke Kirill Vladimirovich Of Russia's wife die?", "dropped": ["In 1905, he married his paternal first cousin, Princess Victoria Melita of Saxe-Coburg and Gotha.", "Victoria died after suffering a stroke while visiting her daughter Maria in Amorbach."]}
  10 |   ex: {"ds": "2wiki", "q": "Where was the wife of Douglas Leiterman born?", "dropped": ["In 1968 he divorced Mary and married Beryl Fox, who had worked for him at CBC, and had one daughter."]}
  11 | 
  12 | === LIVE recovery evidence (triggered): full-gold-coverage cases, do gold sentences survive the sentence filter? ===
  13 |   ('2wiki', 'all_gold_sentences_kept') 6
  14 |   ('ALL', 'all_gold_sentences_kept') 15
  15 |   ('hotpotqa', 'all_gold_sentences_kept') 6
  16 |   ('musique', 'all_gold_sentences_kept') 3
  17 | 
  18 | === LIVE backbone evidence (NON-triggered, for comparison): full-gold-coverage cases, do gold sentences survive the sentence filter? ===
  19 |   ('2wiki', 'SOME_GOLD_SENTENCE_DROPPED') 1
  20 |   ('2wiki', 'all_gold_sentences_kept') 60
  21 |   ('ALL', 'SOME_GOLD_SENTENCE_DROPPED') 1
  22 |   ('ALL', 'all_gold_sentences_kept') 195
  23 |   ('hotpotqa', 'all_gold_sentences_kept') 86
  24 |   ('musique', 'all_gold_sentences_kept') 49
  25 |   ex: {"ds": "2wiki", "q": "Where does Karin Stoltenberg's husband work at?", "dropped": ["In 1990 he became the United Nations High Commissioner for Refugees, but served only one year before"]}
  26 | 
  27 | === HISTORICAL backbone evidence (302 triggers): full-gold-coverage cases, do gold sentences survive the sentence filter? ===
  28 |   ('2wiki', 'SOME_GOLD_SENTENCE_DROPPED') 5
  29 |   ('2wiki', 'all_gold_sentences_kept') 22
  30 |   ('ALL', 'SOME_GOLD_SENTENCE_DROPPED') 10
  31 |   ('ALL', 'all_gold_sentences_kept') 74
  32 |   ('hotpotqa', 'all_gold_sentences_kept') 18
  33 |   ('musique', 'SOME_GOLD_SENTENCE_DROPPED') 5
  34 |   ('musique', 'all_gold_sentences_kept') 34
  35 |   ex: {"ds": "2wiki", "q": "Which award the composer of film Howrah Bridge (Film) earned?", "dropped": ["The Music Director was O. P. Nayyar."]}
  36 |   ex: {"ds": "2wiki", "q": "Who is the father of the performer of song Still (Tim Mcgraw Song)?", "dropped": ["He has been married to singer Faith Hill since 1996, and is a son of baseball player Tug McGraw."]}
  37 |   ex: {"ds": "2wiki", "q": "Who is the paternal grandfather of Uskhal Khan Tögüs Temür?", "dropped": ["Tögüs Temür was Biligtü Khan's younger brother and son of Toghon Temür, the last Yuan emperor in Chi"]}
  38 |   ex: {"ds": "2wiki", "q": "Who is the spouse of the director of film The Golden Calf (1930 Film)?", "dropped": ["Mary Eaton married Webb in 1929, but they separated."]}
  39 | 
  40 | === HISTORICAL current_recover evidence (302 triggers): full-gold-coverage cases, do gold sentences survive the sentence filter? ===
  41 |   ('2wiki', 'SOME_GOLD_SENTENCE_DROPPED') 4
  42 |   ('2wiki', 'all_gold_sentences_kept') 35
  43 |   ('ALL', 'SOME_GOLD_SENTENCE_DROPPED') 7
  44 |   ('ALL', 'all_gold_sentences_kept') 75
  45 |   ('hotpotqa', 'all_gold_sentences_kept') 18
```

## A13 Stage-2-only choice in project history

`docs/PROJECT_HISTORY.md`

SHA-256: `35113ba28d1760fd0bafb0cab0cfdc39d71131e093684841b0462b113bda5866`

```text
  55 | ## Phase 3 — The cascade (2026-09-22/23)
  56 | 
  57 | `RECOVER_ANCHORED_CASCADE_V1/` built as an adapter (no core edits): stage-1 grounded re-read +
  58 | stage-2 local hop completion. Live 94: 43 answered / 32 exact vs 16 / 6; dev300 seed42 end-to-end
  59 | 0.510 → 0.607. Ollama had to be reinstalled user-locally (no root; official tarball moved to
  60 | `.tar.zst`; port 22 blocked → SSH over 443 later for GitHub).
  61 | 
  62 | **Corrections in this phase.**
  63 | * *"The cross-encoder conditioning finds the bridge"* — refuted by a live demo: in the worked
  64 |   Anhalt example the CE ranked the gold document last under both queries; the title link did the
  65 |   work. Aggregates later showed both signals contribute (link +28 cases, conditioning +3 on the
  66 |   historical set; on held-out both significant). The published walkthrough artifact was corrected.
  67 | * *"Stage-2-only loses nothing and has zero wrong answers"* — true on 94 triggers, did **not**
  68 |   replicate at scale (seed42: 0.390 vs 0.366); README and results docs corrected, commit
  69 |   `3787461` documents the change. Final design keeps the repair stage only (the separate
  70 |   re-read pass remained not-significant at double cost on held-out too).
  71 | 
  72 | ## Phase 4 — Three-seed development + full baseline table (2026-09-23)
  73 | 
  74 | Seeds 42/43/44: 0.510→0.607, 0.510→0.630, 0.495→0.614 (mean +0.112). A cached `full10` baseline
  75 | folder was **excluded** after its MuSiQue predictions turned out to be degenerate single tokens
  76 | ("It", "EA") — a broken June run; seeds 43/44's verified folders supplied BM25_Rerank instead.
  77 | 
```

## A14 Actual inherited reader paths

`cessa_phase1/agents/answer_agent.py`

SHA-256: `9f7843b97bbaadb0485393946e8be23cebaa3e4a266d26b0d63674db73908057`

```text
 821 |             return True
 822 | 
 823 |         return False
 824 | 
 825 |     def _build_yes_no_prompt(self, ctx: QueryContext, evidence: str) -> str:
 826 |         return (
 827 |             "Answer the yes/no question using ONLY the evidence.\n"
 828 |             "Return exactly yes or no.\n"
 829 |             "Do not explain. Do not use outside knowledge.\n\n"
 830 |             f"Question: {ctx.question}\n\n"
 831 |             f"Evidence:\n{evidence}\n\n"
 832 |             "Answer:"
```

```text
 833 |         )        
 834 | 
 835 |     def _ollama_answer(self, ctx: QueryContext, state: SearchState) -> AnswerResult:
 836 |         client = OllamaClient(model=self.model, base_url=self.base_url)
 837 | 
 838 |         evidence = self._format_evidence_for_gemma(ctx, state)
 839 |         answer_type = self._answer_type(ctx)
 840 |         candidates = self._extract_candidate_spans(ctx, evidence, state)
 841 | 
 842 |         used_direct = False
 843 |         used_retry = False
 844 |         used_free_fallback = False
 845 |         used_yes_no = False
 846 |         used_candidate_mode = False
 847 | 
 848 |         # 1. Yes/no questions must output yes/no, not an entity span.
 849 |         if self._is_yes_no_question(ctx.question):
 850 |             yes_no_prompt = self._build_yes_no_prompt(ctx, evidence)
 851 |             raw_answer = client.generate(yes_no_prompt).strip()
 852 |             answer = self._clean_answer(raw_answer)
 853 |             answer = self._canonicalize_answer_for_em(answer, ctx.question, answer_type)
 854 | 
 855 |             # Hard guardrail: if model did not output yes/no, force NOT_FOUND.
 856 |             # Do not return random entity spans for yes/no questions.
 857 |             if answer.lower() not in {"yes", "no"}:
 858 |                 answer = "NOT_FOUND"
 859 | 
 860 |             used_yes_no = True
 861 | 
 862 |         # 2. Safe short-span questions: candidate-constrained mode.
 863 |         elif self._is_safe_candidate_question(ctx.question, answer_type) and candidates:
 864 |             direct = self._direct_candidate_answer(ctx, candidates)
 865 | 
 866 |             if direct:
 867 |                 answer = self._canonicalize_answer_for_em(direct, ctx.question, answer_type)
 868 |                 used_direct = True
 869 |             else:
 870 |                 prompt = self._build_candidate_prompt(ctx, evidence, answer_type, candidates)
 871 |                 raw_answer = client.generate(prompt).strip()
 872 |                 answer = self._resolve_candidate_answer(raw_answer, candidates, ctx.question, answer_type)
 873 |                 used_candidate_mode = True
 874 | 
 875 |                 if answer == "NOT_FOUND":
 876 |                     retry_prompt = self._build_not_found_retry_prompt(ctx, evidence, answer_type, candidates)
 877 |                     raw_retry = client.generate(retry_prompt).strip()
 878 |                     retry_answer = self._resolve_candidate_answer(
 879 |                         raw_retry,
 880 |                         candidates,
```

```text
 886 |                         answer = retry_answer
 887 |                         used_retry = True
 888 | 
 889 |         # 3. Unsafe reasoning/comparison questions: use free extractive prompt.
 890 |         else:
 891 |             free_prompt = self._build_free_prompt(ctx, evidence, answer_type)
 892 |             raw_answer = client.generate(free_prompt).strip()
 893 |             answer = self._clean_answer(raw_answer)
 894 |             answer = self._canonicalize_answer_for_em(answer, ctx.question, answer_type)
 895 |             used_free_fallback = True
 896 | 
 897 |             # If free prompt abstains, candidate retry is allowed, but only as fallback.
 898 |             if answer == "NOT_FOUND" and candidates:
 899 |                 retry_prompt = self._build_not_found_retry_prompt(ctx, evidence, answer_type, candidates)
 900 |                 raw_retry = client.generate(retry_prompt).strip()
 901 |                 retry_answer = self._resolve_candidate_answer(
 902 |                     raw_retry,
 903 |                     candidates,
 904 |                     ctx.question,
 905 |                     answer_type,
 906 |                 )
 907 | 
 908 |                 if retry_answer and retry_answer != "NOT_FOUND":
 909 |                     answer = retry_answer
 910 |                     used_retry = True
 911 | 
 912 |         reason = "generated using gated extractive Gemma answerer"
 913 |         reason += f" | candidates={len(candidates)}"
 914 | 
 915 |         if used_yes_no:
 916 |             reason += " | yes_no_mode"
 917 |         if used_candidate_mode:
 918 |             reason += " | candidate_mode"
 919 |         if used_direct:
 920 |             reason += " | direct_candidate"
 921 |         if used_retry:
 922 |             reason += " | recovered_by_retry"
 923 |         if used_free_fallback:
 924 |             reason += " | free_extractive_mode"
 925 | 
 926 |         return AnswerResult(
 927 |             answer=answer,
 928 |             method="ollama",
```

## A15 Baseline candidate identity

`cessa_phase1/evaluation/direct_and_rerank_baselines.py`

SHA-256: `082c4d46897d2dbfa57a88b3764cd606efa8c942b62272cb327c6c8f7e084175`

```text
  12 | def _ev_key(ev: EvidenceItem) -> str:
  13 |     return str(ev.source_doc_id or ev.evidence_id).strip().lower()
  14 | 
  15 | 
  16 | def _evidence_text(ev: EvidenceItem) -> str:
  17 |     meta = ev.metadata or {}
  18 |     title = str(meta.get("title_clean") or meta.get("title") or ev.source_doc_id or "").strip()
  19 |     body = str(ev.text or "").strip()
  20 |     if title and body:
  21 |         return f"{title}. {body}"
  22 |     return title or body
  23 | 
```

```text
  55 | def _dedup(items: list[EvidenceItem]) -> list[EvidenceItem]:
  56 |     best = {}
  57 |     for ev in items:
  58 |         k = _ev_key(ev)
  59 |         score = (
  60 |             float(getattr(ev, "score_sparse", 0.0))
  61 |             + float(getattr(ev, "score_semantic", 0.0))
  62 |             + float(getattr(ev, "score_theme", 0.0))
  63 |             + float(getattr(ev, "score_episode", 0.0))
  64 |         )
  65 |         old = best.get(k)
  66 |         if old is None:
  67 |             best[k] = ev
  68 |         else:
  69 |             old_score = (
  70 |                 float(getattr(old, "score_sparse", 0.0))
  71 |                 + float(getattr(old, "score_semantic", 0.0))
  72 |                 + float(getattr(old, "score_theme", 0.0))
  73 |                 + float(getattr(old, "score_episode", 0.0))
  74 |             )
  75 |             if score > old_score:
  76 |                 best[k] = ev
  77 |     return list(best.values())
  78 | 
  79 | 
```

```text
 229 | def run_rerank_baseline(pipeline, question: str, mode: str):
 230 |     ctx = pipeline.build_context(question)
 231 | 
 232 |     pipeline_settings = getattr(pipeline, "pipeline_settings", None)
 233 |     runtime_settings = getattr(pipeline, "runtime_settings", None)
 234 | 
 235 |     final_top_k = int(getattr(pipeline_settings, "max_evidence", 4))
 236 |     candidate_top_k = int(getattr(runtime_settings, "rerank_candidate_top_k", 20))
 237 |     candidate_top_k = max(candidate_top_k, final_top_k)
 238 | 
 239 |     if mode == "bm25_rerank":
 240 |         candidates = pipeline.sparse.search(question, top_k=candidate_top_k)
 241 |         baseline_name = "bm25_rerank"
 242 | 
 243 |     elif mode == "dense_rerank":
 244 |         candidates = pipeline.semantic.search(question, top_k=candidate_top_k)
 245 |         baseline_name = "bge_dense_rerank"
 246 | 
 247 |     elif mode == "hybrid_rerank":
 248 |         sparse = pipeline.sparse.search(question, top_k=candidate_top_k)
 249 |         dense = pipeline.semantic.search(question, top_k=candidate_top_k)
 250 |         candidates = _dedup(sparse + dense)
 251 |         baseline_name = "bge_m3_hybrid_rerank"
 252 | 
 253 |     else:
 254 |         raise ValueError(f"Unknown rerank mode: {mode}")
 255 | 
 256 |     candidates = _dedup(candidates)
 257 | 
 258 |     if not candidates:
 259 |         return ctx, _make_state(
 260 |             [],
 261 |             feasible=False,
 262 |             notes={
 263 |                 "baseline_mode": baseline_name,
 264 |                 "rerank_empty": True,
 265 |                 "candidate_top_k": candidate_top_k,
 266 |                 "final_top_k": final_top_k,
 267 |             },
 268 |         )
 269 | 
```
