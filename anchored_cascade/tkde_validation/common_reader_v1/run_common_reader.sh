#!/bin/bash
# CR-v1 driver (reports/ler_tkde_validation_v1/common_reader_v1/PROTOCOL.md).
#  0. refuses to start unless the protocol is frozen (PROTOCOL.sha256 matches PROTOCOL.md);
#  1. waits until no other GPU job runs (the Reader_Failures/DCR chain and every known runner) for two checks
#     ten minutes apart; one GPU job at a time;
#  2. checks the Ollama server, unloads any other model, loads gemma4 (the runner checks the pinned digest);
#  3. runs the fixed smoke (execution 0, cohort 101, smoke_questions.json) and the smoke gate;
#  4. runs the nine executions c101-e1, c102-e1, c103-e1, c101-e2, ... c103-e3 under profile_resources.py,
#     each with a stall watchdog (no new row for 60 min), at most two attempts (the second resumes), and the
#     budget stops of the protocol; 5. runs the frozen analysis.
# Log: common_reader_v1/logs/driver.log. Markers: smoke.done, c10X_eY.done, all.done, STOPPED_*.
set -u
RC=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER; cd $RC
PY=/home/jovyan/anaconda3/envs/care/bin/python
CR=RECOVER_ANCHORED_CASCADE_V1/tkde_validation/common_reader_v1
V=reports/ler_tkde_validation_v1; OUT=$V/common_reader_v1; mkdir -p $OUT/logs $OUT/profile
LOG=$OUT/logs/driver.log; MODEL=gemma4:latest; URL=http://localhost:11434
STALE_S=3600            # no new row for 60 min while the runner is alive -> attempt failed
EXEC_MAX_S=72000        # 20 h per attempt -> budget stop
CAMPAIGN_MAX_S=604800   # 7 days from driver start -> no new execution is started
MAX_EST_H=140           # smoke runtime estimate above this -> budget stop before any scored execution
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
RUNARGS=""; TEST=${CR_DRIVER_TEST:-0}
if [ "$TEST" = 1 ]; then   # functional test against mock_ollama.py only: CPU, limited, no GPU gate, no model load
  OUT=$CR_TEST_OUT; URL=$CR_TEST_URL; LOG=$OUT/logs/driver.log; mkdir -p $OUT/logs $OUT/profile
  RUNARGS="--device cpu --ollama-base-url $URL"; STALE_S=${CR_TEST_STALE_S:-3600}; MAX_EST_H=${CR_TEST_MAX_EST_H:-140}
fi
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }
T_START=$(date +%s)

# 0. frozen protocol
if ! { [ -f $OUT/PROTOCOL.md ] && [ -f $OUT/PROTOCOL.sha256 ] && \
       [ "$(sha256sum $OUT/PROTOCOL.md | cut -d' ' -f1)" = "$(cut -d' ' -f1 $OUT/PROTOCOL.sha256)" ]; }; then
  log "REFUSING: PROTOCOL.md is not frozen (missing PROTOCOL.sha256 or hash mismatch)"; exit 2
fi
log "driver start pid $$; protocol sha256 $(cut -c1-16 $OUT/PROTOCOL.sha256)"

# 1. one GPU job at a time
other_gpu_job() {
  pgrep -f "run_test2_chain|e6_runner.py|diag_runner.py|arm_runner_v2.py|ve_stop_runner|thor_v2_runner.py|searcho1_v2_runner.py|arms_v2_runner.py|uniform_v2_runner.py|ler_v2_runner.py|e4_v2_runner.py|opendomain_v2_runner.py|exp_e11_cost_profile.py|cr_runner.py" > /dev/null && return 0
  local u; for i in 1 2 3; do u=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | head -1); [ "${u:-0}" -gt 15 ] && return 0; sleep 20; done
  return 1
}
while [ "$TEST" != 1 ]; do
  if other_gpu_job; then log "GPU in use by another job; waiting"; sleep 300; continue; fi
  sleep 600; other_gpu_job && { log "GPU busy again after a quiet check; waiting"; continue; }
  break
done
log "GPU free (two checks ten minutes apart)"

# 2. reader server and model
curl -sf $URL/api/tags > /dev/null || { log "Ollama server not reachable at $URL; stopping"; exit 3; }
[ "$TEST" = 1 ] || for m in $(curl -s $URL/api/ps | $PY -c "import json,sys; print(' '.join(x['name'] for x in json.load(sys.stdin).get('models', [])))"); do
  [ "$m" = "$MODEL" ] || { curl -s $URL/api/generate -d "{\"model\":\"$m\",\"keep_alive\":0}" > /dev/null; log "unloaded $m"; }
done
[ "$TEST" = 1 ] || curl -s $URL/api/generate -d "{\"model\":\"$MODEL\",\"keep_alive\":-1,\"options\":{\"num_ctx\":32768}}" > /dev/null
log "loaded $MODEL (keep_alive -1, num_ctx 32768)"
# record the serving setup (version, loaded models, server environment) for the study record
SRV=$(pgrep -f "ollama serve" | head -1)
$PY - "$URL" "${SRV:-}" > $OUT/logs/ollama_settings.json 2>> $LOG <<'PYEOF'
import json, sys, urllib.request
url, pid = sys.argv[1], sys.argv[2]
def get(path):
    try: return json.load(urllib.request.urlopen(url + path, timeout=30))
    except Exception as exc: return {"unavailable": str(exc)}
env = {}
if pid:
    try: env = {k: v for k, v in (x.split("=", 1) for x in open(f"/proc/{pid}/environ").read().split("\0") if "=" in x) if k.startswith("OLLAMA_")}
    except Exception as exc: env = {"unavailable": str(exc)}
print(json.dumps({"version": get("/api/version"), "ps": get("/api/ps"), "server_pid": pid or None, "server_env_OLLAMA": env}, indent=1))
PYEOF
log "serving setup recorded in logs/ollama_settings.json"

run_one() {   # cohort execution name extra-args
  local c=$1 e=$2 name=$3 extra=$4 d=reports/recover_untouched_test_v1/cohorts/seed$1
  for attempt in 1 2; do
    log "$name attempt $attempt start"
    $PY RECOVER_ANCHORED_CASCADE_V1/profile_resources.py --label cr_$name --out $OUT/profile --interval 2 -- \
      $PY $CR/cr_runner.py --root . --cohort $c --execution $e --backbone-run $V/AV2_AV3/cohort$c \
      --dataset-file hotpotqa=$d/hotpotqa_test500_seed$c.jsonl --dataset-file 2wiki=$d/2wiki_test500_seed$c.jsonl \
      --dataset-file musique=$d/musique_test500_seed$c.jsonl --protocol $OUT/PROTOCOL.md $RUNARGS $extra --out $OUT/$name \
      >> $OUT/logs/$name.log 2>&1 &
    local pid=$! t0=$(date +%s) now last
    while kill -0 $pid 2>/dev/null; do
      sleep 60; now=$(date +%s)
      last=$(stat -c %Y $OUT/$name/rows.jsonl 2>/dev/null || echo $t0); [ $last -lt $t0 ] && last=$t0
      if [ $((now - last)) -gt $STALE_S ]; then
        log "$name: no new row for ${STALE_S}s; stopping this attempt"; pkill -TERM -P $pid; kill -TERM $pid 2>/dev/null; sleep 30; pkill -KILL -P $pid; kill -KILL $pid 2>/dev/null; break
      fi
      if [ $((now - t0)) -gt $EXEC_MAX_S ]; then
        log "$name: attempt exceeded ${EXEC_MAX_S}s; BUDGET STOP"; pkill -TERM -P $pid; kill -TERM $pid 2>/dev/null; wait $pid; touch $OUT/STOPPED_BUDGET; return 5
      fi
    done
    wait $pid; local rc=$?
    log "$name attempt $attempt rc=$rc"
    grep -q "^STATUS=COMPLETE" $OUT/$name/status.txt 2>/dev/null && { touch $OUT/$name.done; return 0; }
    [ $rc -eq 4 ] && { log "$name REFUSED (fingerprint differs)"; touch $OUT/STOPPED_FAILURE; return 4; }
    [ $rc -eq 5 ] && { log "$name STOPPED_BUDGET (reader-call cap)"; touch $OUT/STOPPED_BUDGET; return 5; }
    sleep 60
  done
  log "$name FAILED twice; stopping"; touch $OUT/STOPPED_FAILURE; return 1
}

# 3. smoke (fixed questions; engineering checks and runtime estimate only; never scored)
if [ ! -f $OUT/smoke.done ]; then
  run_one 101 0 _smoke "--question-ids $OUT/smoke_questions.json" || exit 1
  rm -f $OUT/_smoke.done
  $PY $CR/smoke_check.py --smoke $OUT/_smoke --max-hours $MAX_EST_H >> $LOG 2>&1; rc=$?
  if [ $rc -eq 6 ]; then log "SMOKE: runtime estimate above ${MAX_EST_H} h; BUDGET STOP before any scored execution"; touch $OUT/STOPPED_BUDGET; exit 6; fi
  [ $rc -eq 0 ] || { log "SMOKE GATE FAILED (rc=$rc); stopping"; touch $OUT/STOPPED_SMOKE; exit 1; }
  touch $OUT/smoke.done; log "smoke gate passed"
fi

# 4. nine scored executions
for e in 1 2 3; do
  for c in 101 102 103; do
    name=c${c}_e$e
    [ -f $OUT/$name.done ] && { log "$name already done"; continue; }
    [ $(( $(date +%s) - T_START )) -gt $CAMPAIGN_MAX_S ] && { log "campaign wall cap reached before $name; STOPPED_WALL"; touch $OUT/STOPPED_WALL; exit 7; }
    run_one $c $e $name "$( [ "$TEST" = 1 ] && echo "--limit-per-dataset 1 --allow-limited")" || exit $?
  done
done
touch $OUT/all.done; log "all nine executions complete"

# 5. frozen analysis
$( [ "$TEST" = 1 ] && echo "env CR_DIR=$OUT CR_ALLOW_LIMITED=1 CR_REPLICATES=200 CR_TWO_STAGE_REPLICATES=50") $PY $CR/analyze_common_reader.py >> $OUT/logs/analysis.log 2>&1; log "analysis rc=$?"
log "driver done"
