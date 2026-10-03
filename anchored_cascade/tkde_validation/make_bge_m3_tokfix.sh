#!/bin/bash
# Rebuild models/hf/bge-m3-safetensors-tokfix: the BGE-M3 weights already on disk plus the official
# BGE-M3 tokenizer. The historical directory bge-m3-safetensors-complete has no tokenizer files, so
# transformers silently built a 5-token vocabulary and every word became <unk> (reconciliation row N9).
#     bash tkde_validation/make_bge_m3_tokfix.sh /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
set -eu
ROOT=${1:?usage: make_bge_m3_tokfix.sh ROOT}
SRC=$ROOT/models/hf/bge-m3-safetensors-complete
DST=$ROOT/models/hf/bge-m3-safetensors-tokfix
mkdir -p "$DST"
for f in config.json config_sentence_transformers.json modules.json sentence_bert_config.json README.md model.safetensors; do
  ln -sf "../bge-m3-safetensors-complete/$f" "$DST/$f"
done
python - "$DST" <<'EOF'
import shutil, sys
from huggingface_hub import hf_hub_download
for f in ("tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "sentencepiece.bpe.model"):
    shutil.copy(hf_hub_download("BAAI/bge-m3", f), f"{sys.argv[1]}/{f}")
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(sys.argv[1])
assert tok.vocab_size == 250002, tok.vocab_size
print("ok: vocabulary", tok.vocab_size)
EOF
