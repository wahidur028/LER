#!/bin/bash
# CPU-only reproduction of every analysis output from saved predictions in runs/. Needs the project tree and the care env.
set -eu
PY=${PY:-/home/jovyan/anaconda3/envs/care/bin/python}
A=$(cd "$(dirname "$0")" && pwd); C=$(dirname "$A")
# r2 keeps no raw run files: link them read-only from the untouched original campaign directory on this server
SRC="$(dirname "$C")/addexp_v1_oct28"
(cd "$SRC" && find runs/study12 runs/study3 -name '*.jsonl') | while read -r f; do [ -e "$C/$f" ] || ln -s "$SRC/$f" "$C/$f"; done
cd "$C/code_r2"
$PY score_addexp.py --validate
$PY score_addexp.py --variant B --m 5
$PY score_addexp.py --variant D --m 5
$PY "$A/code/analyze_secondary.py"
$PY "$A/code/compare_s5_archived.py" > "$A/secondary/s5_archived_vs_fresh.txt"
$PY "$A/code/make_tables.py"
$PY "$A/code/write_claims.py"
$PY "$C/code_r2/audit_irg_responses.py"
$PY "$C/code_r2/compare_runners.py"
