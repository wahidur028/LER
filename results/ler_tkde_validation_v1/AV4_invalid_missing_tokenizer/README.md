# INVALID: first corrected open-domain run (2026-10-02 20:13 → 2026-10-03 08:40 UTC)

Kept for the record; never score or report it.

The dense model directory `models/hf/bge-m3-safetensors-complete` contains the BGE-M3 weights but no
tokenizer files. `AutoTokenizer.from_pretrained` silently built an XLM-R tokenizer with a vocabulary of 5
special tokens, so every word became `<unk>` and every text reached BGE-M3 as `<s> <unk> … </s>`. Dense
"embeddings" therefore encoded only text length: per query the dense scores collapsed to about 1.0
(median one distinct value among the top 20), and the fused pools were filled with essentially random
dense-only passages (P=20: 28,458 of 30,000 pool slots dense-only; P=50: 73,122 of 75,000). The backbone
abstained on 1,156 / 1,151 of 1,500 questions (77%), against 776 (52%) in the historical BM25-only protocol;
that implausible rate is how the defect was found. No accuracy was computed on this run.

Fix: `models/hf/bge-m3-safetensors-tokfix/` = the same weights (symlinks) plus the official BGE-M3
tokenizer files (vocabulary 250,002; sentencepiece model byte-identical to the reranker's). The runner now
refuses a tokenizer with fewer than 1,000 entries and refuses degenerate dense scores (exit 5).
