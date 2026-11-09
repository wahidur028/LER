# Reranker tokenizer (bge-reranker-v2-m3, `models/hf/bge-reranker-v2-m3-complete`)

The cross-encoder tokenizer used by the AV2_AV3 backbone and repair, the four-policy arms and CR-v1.
Full detail, with the source of every value: `TOKENIZER_SETTINGS.json`.

| Setting | Recorded or asset value | Status | Current environment (not historical) |
|---|---|---|---|
| tokenizer/model directory | "models/hf/bge-reranker-v2-m3-complete" | ARCHIVED |  |
| tokenizer asset bytes | {"tokenizer_config.json": "7e4c1cc848840aeccdd763458c18dd525eb0f795c992e00ebe9c28554e7db2d4", "special_tokens_map.json": | UNVERIFIED |  |
| loader call | "AutoTokenizer.from_pretrained(<directory>) with no keyword arguments (library default for use_fast); constructors in le | ARCHIVED (code) |  |
| encode call | "tokenizer(pairs, padding=True, truncation=True, max_length=512, return_tensors='pt'); pair = (question, or the LER quer | ARCHIVED (code) |  |
| max_length | 512 | ARCHIVED |  |
| truncation strategy | "truncation=True" | argument ARCHIVED; resolved strategy UNVERIFIED | longest_first (tokenization_utils_base: truncation is True -> TruncationStrategy.LONGEST_F |
| truncation side | — | UNVERIFIED | right |
| padding side | — | UNVERIFIED | right |
| tokenizer class (configured) | "XLMRobertaTokenizer" | ASSET |  |
| tokenizer class (resolved at run time) | — | UNVERIFIED | transformers.models.xlm_roberta.tokenization_xlm_roberta.XLMRobertaTokenizer (MRO ['XLMRob |
| tokenizer model | {"model": "Unigram", "byte_fallback": false, "unk_id": 3, "pre_tokenizer": {"type": "Metaspace", "replacement": "▁", "ad | ASSET |  |
| special tokens | {"bos_token": ["<s>", 0], "eos_token": ["</s>", 2], "cls_token": ["<s>", 0], "sep_token": ["</s>", 2], "pad_token": ["<p | ASSET |  |
| pair template | {"single": "<s> A </s>", "pair": "<s> A </s> </s> B </s>", "type": "TemplateProcessing"} | ASSET | <s> ▁Q </s> </s> ▁P </s> |
| model_max_length | 8192 | ASSET |  |
| clean_up_tokenization_spaces | true | ASSET |  |
| library versions | — | UNVERIFIED | {'transformers': '5.7.0', 'tokenizers': '0.22.2'} |
| python and platform | "Python 3.10.19; Linux-5.4.0-135-generic-x86_64-with-glibc2.35" | ARCHIVED |  |
| weights | {"model.safetensors_etag_sha256": "d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286"} | not included; run-time identity UNVERIFIED |  |

**Main limitation.** No run recorded the tokenizer file hashes, the library versions, the resolved tokenizer class
or the truncation and padding sides. These are marked UNVERIFIED. The current environment's values are given
only as a labelled reference (`environment_records/CURRENT_tokenizer_resolution_2026-11-05.json`).

**Layout.** `assets/` (tokenizer and config files, model card, Hugging Face download records), `loader/`
(the code that loads and calls the tokenizer), `environment_records/` (dated records, each labelled with what it is).
Weights (`model.safetensors`, 2.27 GB) are not included; their download etag is listed.

**Scope.** Byte copies of existing files plus a few generated descriptive files (kind `generated` in
`MANIFEST.tsv`). No inference, retrieval, encoding or scoring was run; no frozen code or result was changed;
no manuscript was edited; nothing was committed or pushed.

**Manifest.** `MANIFEST.tsv` maps every packaged file to its original source path (relative to
`/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/`), size, SHA-256 and line count, and lists every recorded hash
the file was checked against. The build stops on any mismatch, so every listed check passed.
