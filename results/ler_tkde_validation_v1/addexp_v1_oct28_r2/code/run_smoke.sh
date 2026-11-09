#!/usr/bin/env bash
# Development-only smoke run (dev300_seed42 smoke set, work/smoke/). No F1/EM is computed here.
set -euo pipefail
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
C=$ROOT/reports/ler_tkde_validation_v1/addexp_v1_oct28
PY=/home/jovyan/anaconda3/envs/care/bin/python
TV=$ROOT/RECOVER_ANCHORED_CASCADE_V1/tkde_validation
S=$C/runs/smoke
DF="--dataset-file hotpotqa=$C/work/smoke/hotpotqa_smoke.jsonl --dataset-file 2wiki=$C/work/smoke/2wiki_smoke.jsonl --dataset-file musique=$C/work/smoke/musique_smoke.jsonl"
mkdir -p $S
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 2 > $C/logs/smoke_gpu.csv &
GPU=$!
trap 'kill $GPU 2>/dev/null || true' EXIT
cd $ROOT
echo "== backbone $(date -u +%FT%TZ)"
$PY $TV/uniform_v2_runner.py --root . --out $S/backbone $DF
echo "== selection $(date -u +%FT%TZ)"
$PY $C/code/selection_runner.py --out $S/selection --backbone-run $S/backbone $DF --exec-index 1
echo "== ler_repair $(date -u +%FT%TZ)"
$PY $TV/arms_v2_runner.py --root . --backbone-run $S/backbone $DF --arms LER_k2 --out $S/ler_repair
echo "== iterretgen $(date -u +%FT%TZ)"
$PY $C/code/iterretgen_runner.py --out $S/iterretgen $DF --exec-index 1
echo "== done $(date -u +%FT%TZ)"
