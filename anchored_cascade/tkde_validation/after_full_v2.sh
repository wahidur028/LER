#!/bin/bash
# Unattended follow-up to run_full_v2.sh (written 2026-10-06 while the author's session budget was running out).
#   1. waits for FULL_V2/all.done and for the driver to exit;
#   2. runs finalize_full_v2.sh (CPU only: extra scoring, four_arm, rerun_variability, RESULTS_SUMMARY.md);
#   3. Search-o1 live smoke, two questions per dataset, --think default, once with --continuation prefill and once
#      with --continuation turns (RERUN_SCOPE amendment 3);
#   4. applies the protocol gate recorded in amendment 3 BEFORE any live Search-o1 request (execution only, no
#      accuracy): prefill if it passes, else turns if it passes, else no full run;
#   5. full run into FULL_V2/e4/search_o1 with the chosen continuation.
# It never touches FULL_V2/e4_search_o1.done: the next session reviews the smoke and the run, then marks it done
# and reruns finalize (which then adds Search-o1 to the e4 scoring). One GPU job at a time.
# Log: FULL_V2/logs/after_full_v2.log; gate verdicts: FULL_V2/logs/search_o1_gate.json
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
TV=RECOVER_ANCHORED_CASCADE_V1/tkde_validation
OUT=reports/ler_tkde_validation_v1/FULL_V2; LOG=$OUT/logs/after_full_v2.log
E4="--dataset-file hotpotqa=reports/experiments/e4_cohort/hotpotqa_e4.jsonl --dataset-file 2wiki=reports/experiments/e4_cohort/2wiki_e4.jsonl --dataset-file musique=reports/experiments/e4_cohort/musique_e4.jsonl"
log() { echo "$(date -Is) $*" >> "$LOG"; }

log "start pid $$; waiting for all.done and driver exit"
while [ ! -f $OUT/all.done ] || pgrep -f "run_full_v2.sh" > /dev/null; do sleep 300; done
log "all.done seen; finalize"
bash $TV/finalize_full_v2.sh > /dev/null 2>&1; log "finalize rc=$? (see logs/finalize.log)"
[ -f $OUT/e4_search_o1.done ] && { log "e4_search_o1.done already exists; nothing to do"; exit 0; }

for M in prefill turns; do
  S=$OUT/_smoke/search_o1_$M
  [ -d $S ] && mv $S ${S}_old_$(date -u +%Y%m%dT%H%M%SZ)
  log "smoke $M start"
  $PY $TV/searcho1_v2_runner.py --root . $E4 --continuation $M --think default --limit-per-dataset 2 --out $S >> $OUT/logs/search_o1_smoke_$M.log 2>&1
  log "smoke $M rc=$?"
done

CHOICE=$($PY - "$OUT" <<'EOF'
import json, sys
from pathlib import Path
out = Path(sys.argv[1]); verdict = {}
for m in ("prefill", "turns"):
    d = out / "_smoke" / f"search_o1_{m}"
    rows = [json.loads(l) for l in open(d / "baseline_rows.jsonl")] if (d / "baseline_rows.jsonl").exists() else []
    reqs = [json.loads(l) for l in open(d / "requests.jsonl")] if (d / "requests.jsonl").exists() else []
    searched = sum(1 for r in rows if r["searches"] and all(str(s.get("query", "")).strip() for s in r["searches"]))
    boxed = sum(1 for r in rows if not r["abstained"])
    errors = sum(1 for q in reqs if q.get("error"))
    ok = len(rows) == 6 and errors == 0 and searched >= 4 and boxed >= 3
    verdict[m] = {"rows": len(rows), "request_errors": errors, "rows_with_parsed_queries": searched,
                  "rows_with_boxed_answer": boxed, "passes": ok}
choice = "prefill" if verdict["prefill"]["passes"] else ("turns" if verdict["turns"]["passes"] else "none")
verdict["choice"] = choice
verdict["rule"] = ("6 rows, 0 request errors, >=4/6 rows with >=1 search and every query non-empty, >=3/6 rows "
                   "with a boxed answer; prefill preferred, turns fallback (RERUN_SCOPE amendment 3)")
(out / "logs" / "search_o1_gate.json").write_text(json.dumps(verdict, indent=2))
print(choice)
EOF
)
log "gate choice: $CHOICE"
[ "$CHOICE" = prefill ] || [ "$CHOICE" = turns ] || { log "no continuation passed the gate; no full run"; exit 0; }
log "full run start (continuation $CHOICE, think default)"
$PY $TV/searcho1_v2_runner.py --root . $E4 --continuation $CHOICE --think default --out $OUT/e4/search_o1 >> $OUT/logs/e4_search_o1.log 2>&1
log "full run rc=$? (review, then touch $OUT/e4_search_o1.done and rerun finalize)"
