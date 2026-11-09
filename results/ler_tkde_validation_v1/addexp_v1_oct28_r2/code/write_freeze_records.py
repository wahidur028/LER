"""Freeze records: CODE_HASHES.sha256, INPUT_HASHES.sha256, ENVIRONMENT.txt, CONFIG.json, QUESTIONS.json and the
rendered prompt templates under PROMPTS/. Run once at the freeze (and again at handover to show nothing changed)."""
from __future__ import annotations
import hashlib, json, platform, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; C = HERE.parent; ROOT = HERE.parents[3]; V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
sys.path.insert(0, str(HERE))
DS = ("hotpotqa", "2wiki", "musique")


def sha(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write_hashes(path: Path, files: list[Path]) -> None:
    path.write_text("".join(f"{sha(f)}  {f}\n" for f in files))


code = sorted(HERE.glob("*.py")) + sorted(HERE.glob("*.sh")) + [
    TV / "v2_common.py", TV / "uniform_v2_runner.py", TV / "arms_v2_runner.py", TV / "score_v2.py", TV.parent / "reader.py",
    TV.parent / "cascade_runner.py", TV.parent / "common.py", ROOT / "cessa_phase1/agents/answer_agent.py",
    ROOT / "cessa_phase1/retrieval/support_unit_extractor.py", ROOT / "cessa_phase1/evaluation/direct_and_rerank_baselines.py",
    ROOT / "cessa_phase1/evaluation/benchmark_loader.py", ROOT / "cessa_phase1/llm/ollama_client.py",
    V / "alias_sensitivity_v1/code/alias_patch.py"] + sorted((C / "work/icr_source_76d7dd8/src").rglob("*.py"))
write_hashes(C / "CODE_HASHES.sha256", code)
inputs = [C / "inputs" / x.name for x in sorted((C / "inputs").iterdir())]
for c in (101, 102, 103):
    inputs += [ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DS]
    inputs += [V / f"AV2_AV3/cohort{c}/backbone.jsonl"]
inputs += [ROOT / f"reports/experiments/e4_cohort/{ds}_e4.jsonl" for ds in DS]
inputs += [V / "alias_sensitivity_v1/mapping/alias_refs.json", C / "work/iterretgen_demos/demo_records.json",
           C / "PROMPTS/iterretgen/demo_knowledge.json"] + sorted((C / "reconciliation").glob("*.json")) + sorted((C / "work/smoke").glob("*"))
models = {"gemma-4-E4B-it@ee0ef602": ["config.json", "tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "model.safetensors"],
          "mistralai/Mistral-7B-Instruct-v0.2": ["config.json", "tokenizer.json", "tokenizer.model"],
          "bge-reranker-v2-m3-complete": ["config.json", "tokenizer.json", "model.safetensors"]}
for m, fs in models.items():
    inputs += [ROOT / "models/hf" / m / f for f in fs if (ROOT / "models/hf" / m / f).exists()]
write_hashes(C / "INPUT_HASHES.sha256", inputs)

def run(cmd: str) -> str:
    try: return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as e: return f"ERR {e}"
import torch, transformers
icr_env = run(f"{C}/envs/icr_src_env/bin/python -c 'import torch,transformers,accelerate;print(torch.__version__,transformers.__version__,accelerate.__version__)'")
env = [f"date_utc: {run('date -u +%FT%TZ')}", f"platform: {platform.platform()}", f"python: {sys.version.split()[0]} ({sys.executable})",
       f"torch: {torch.__version__} cuda {torch.version.cuda}", f"transformers: {transformers.__version__}",
       f"gpu: {run('nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader')}",
       f"ollama: {run('/home/jovyan/.local/ollama/bin/ollama --version')}",
       f"ollama gemma4: {run('curl -s localhost:11434/api/tags')[:0] or 'gemma4:latest c6eb396dbd59 Q4_K_M (checked by every runner)'}",
       "serving: OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 (one request at a time)",
       f"icr source env: envs/icr_src_env ({icr_env}) - cross-check only; full freeze in envs/icr_src_env.freeze.txt",
       "", "care env (project) packages:", run("/home/jovyan/anaconda3/envs/care/bin/pip freeze 2>/dev/null | grep -i -E '^(torch|transformers|tokenizers|safetensors|accelerate|numpy|huggingface)'")]
(C / "ENVIRONMENT.txt").write_text("\n".join(env) + "\n")

import iterretgen_lib as L, icr_adapter as A
(C / "PROMPTS/iterretgen/SYSTEM.txt").write_text(L.SYSTEM + "\n")
for ds in DS:
    (C / f"PROMPTS/iterretgen/{ds}_test_block_template.txt").write_text(L.block("{EVIDENCE: top-5 rendered as [i] title / body}", "{QUESTION}"))
icr_dir = C / "PROMPTS/icr"; icr_dir.mkdir(parents=True, exist_ok=True)
for name, tpl in (("gemma4", A.GEMMA4), ("mistral_crosscheck", A.MISTRAL_SRC)):
    t, _, _ = A.build("{QUESTION}", ["{TITLE_1}\n{BODY_1}", "{TITLE_2}\n{BODY_2}"], tpl)
    tn, _, _ = A.build(A.CALIB_QUERY, ["{TITLE_1}\n{BODY_1}", "{TITLE_2}\n{BODY_2}"], tpl)
    (icr_dir / f"{name}_query.txt").write_text(t); (icr_dir / f"{name}_calibration.txt").write_text(tn)
(C / "PROMPTS/README.md").write_text(
    "* Reader / repair prompt: unchanged `GroundedReader.build_prompt` in `RECOVER_ANCHORED_CASCADE_V1/reader.py` (hash in CODE_HASHES.sha256).\n"
    "* `icr/`: ICR input templates (query and N/A calibration) for the Gemma 4 selector and the Mistral source cross-check.\n"
    "* `iterretgen/`: demonstration knowledge (`demo_knowledge.json`), rendered per-dataset demonstration prefixes, the test block, and the system line.\n")
cfg = {"shared": {"ollama_model": "gemma4:latest", "expected_digest": "c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb",
                  "num_ctx": 32768, "temperature": 0.0, "top_k": 1, "top_p": 1.0, "seed": 42,
                  "reranker_model": "models/hf/bge-reranker-v2-m3-complete", "reader_clip": 1800},
       "study12": {"arms": ["S_LER", "S_APPEND2", "S_ICR_Q", "T_COND", "T_QONLY"], "k": 2, "snippet_chars": 220, "repair_ce_batch": 16,
                   "icr_model": "models/hf/gemma-4-E4B-it@ee0ef602", "icr_dtype": "bfloat16", "icr_scoring": "masked_NA_calibration",
                   "icr_display": "title\\nbody[:1800](+...)", "rotation": "(trigger_index + exec_index) mod 5", "executions": 3},
       "study3": {"ler": {"uniform_v2_runner": {"K": 4, "doc_order": "rerank", "select": "topk", "ce_batch": 8}, "arms_v2_runner": "LER_k2"},
                  "iterretgen": {"top_k": L.TOP_K, "t_max": L.T_MAX, "ce_batch": 8, "system": L.SYSTEM, "direct_max_words": L.DIRECT_MAX_WORDS},
                  "order": {"1": "LER, IRG", "2": "IRG, LER", "3": "LER, IRG"}, "executions": 3},
       "analysis": {"variant_primary": "B", "variant_sensitivity": "D", "replicates": 20000, "seed": 20261002, "m": 5,
                    "strata": {"study12": "cohort x dataset (9)", "study3": "dataset (3)"}}}
(C / "CONFIG.json").write_text(json.dumps(cfg, indent=1))
q = {"study12": {"file": "reconciliation/QUESTIONS_primary.json", "sha256": sha(C / "reconciliation/QUESTIONS_primary.json"),
                 "questions": 4500, "triggers": 1462, "triggers_by_cohort": {"101": 473, "102": 496, "103": 493}},
     "study3": {"file": "reconciliation/QUESTIONS_s5_300.json", "sha256": sha(C / "reconciliation/QUESTIONS_s5_300.json"), "questions": 300},
     "smoke_dev_only": {"file": "work/smoke/SMOKE_SET.json", "sha256": sha(C / "work/smoke/SMOKE_SET.json"), "questions": 36,
                        "population": "dev300_seed42"}}
(C / "QUESTIONS.json").write_text(json.dumps(q, indent=1))
print("records written:", len(code), "code files,", len(inputs), "inputs")
