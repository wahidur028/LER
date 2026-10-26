#!/bin/bash
# CPU test of run_common_reader.sh in CR_DRIVER_TEST mode against mock_ollama.py (no model; never results).
#   bash tkde_validation/common_reader_v1/test_cr_driver.sh <work dir>
# A: refuses without a frozen protocol (exit 2).  B: full flow (smoke, gate, nine limited executions, analysis).
# D: smoke estimate above the 140 h limit (test override) prevents every main execution.
# C: stall watchdog against hang_server.py (answers /api/tags, never a reader request; CR_TEST_STALE_S=30): both attempts stopped, STOPPED_FAILURE.
set -u
RC=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER; cd $RC
PY=/home/jovyan/anaconda3/envs/care/bin/python; CR=RECOVER_ANCHORED_CASCADE_V1/tkde_validation/common_reader_v1
V=reports/ler_tkde_validation_v1/common_reader_v1; W=$1; ONLY=${2:-ALL}; rm -rf $W; mkdir -p $W
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
$PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/mock_ollama.py --port 11502 > $W/mock.log 2>&1 & MP=$!; sleep 3
fail=0; ok() { if [ "$2" = 1 ]; then echo "PASS $1"; else echo "FAIL $1"; fail=1; fi; }
prep() { mkdir -p $1; cp $V/PROTOCOL_DRAFT.md $1/PROTOCOL.md; sha256sum $1/PROTOCOL.md > $1/PROTOCOL.sha256; cp $V/smoke_questions.json $1/; }

if [ "$ONLY" = ALL ]; then
# A
mkdir -p $W/A; CR_DRIVER_TEST=1 CR_TEST_OUT=$W/A CR_TEST_URL=http://localhost:11502 bash $CR/run_common_reader.sh; rc=$?
ok "A refuses without a frozen protocol (exit 2)" $([ $rc -eq 2 ] && grep -q REFUSING $W/A/logs/driver.log && echo 1 || echo 0)

# B
prep $W/B; CR_DRIVER_TEST=1 CR_TEST_OUT=$W/B CR_TEST_URL=http://localhost:11502 bash $CR/run_common_reader.sh; rc=$?
ok "B driver exits 0" $([ $rc -eq 0 ] && echo 1 || echo 0)
n=$(ls $W/B/*.done 2>/dev/null | wc -l)
ok "B markers: smoke.done + nine execution markers + all.done ($n)" $([ $n -eq 11 ] && [ -f $W/B/all.done ] && echo 1 || echo 0)
ok "B smoke gate passed and recorded" $(grep -q "smoke gate passed" $W/B/logs/driver.log && [ -f $W/B/_smoke/smoke_check.json ] && echo 1 || echo 0)
ok "B execution order c101-e1, c102-e1, ... c103-e3" $([ "$(grep -o 'c10[123]_e[123] attempt 1 start' $W/B/logs/driver.log | cut -d' ' -f1 | tr '\n' ' ')" = "c101_e1 c102_e1 c103_e1 c101_e2 c102_e2 c103_e2 c101_e3 c102_e3 c103_e3 " ] && echo 1 || echo 0)
ok "B a profile per execution" $([ $(ls $W/B/profile/cr_c10*_resources.json 2>/dev/null | wc -l) -eq 9 ] && echo 1 || echo 0)
ok "B analysis ran (validation.json written)" $([ -f $W/B/analysis/validation.json ] && echo 1 || echo 0)
$PY -c "import json,sys; v=json.load(open('$W/B/analysis/validation.json')); bad=[c['check'] for c in v['checks'] if not c['pass']]; print('   validation', v['status'], bad)"
CR_DRIVER_TEST=1 CR_TEST_OUT=$W/B CR_TEST_URL=http://localhost:11502 bash $CR/run_common_reader.sh; rc=$?
ok "B rerun skips completed work" $([ $rc -eq 0 ] && grep -q "c103_e3 already done" $W/B/logs/driver.log && echo 1 || echo 0)

fi
# C: a server that answers /api/tags but never answers a reader request, so every attempt really stalls
$PY $CR/hang_server.py --port 11503 > $W/hang.log 2>&1 & HP=$!; sleep 2
prep $W/C; CR_DRIVER_TEST=1 CR_TEST_OUT=$W/C CR_TEST_URL=http://localhost:11503 CR_TEST_STALE_S=30 bash $CR/run_common_reader.sh; rc=$?
ok "C watchdog stops both stalled attempts; campaign stops (exit 1, STOPPED_FAILURE)" $([ $rc -eq 1 ] && [ -f $W/C/STOPPED_FAILURE ] && [ $(grep -c "no new row" $W/C/logs/driver.log) -eq 2 ] && grep -q "_smoke FAILED twice" $W/C/logs/driver.log && echo 1 || echo 0)
sleep 5; ok "C no runner left behind" $(pgrep -f "cr_runner.py.*$W/C" > /dev/null && echo 0 || echo 1)
kill $HP

# D: smoke runtime estimate above the limit (test override of the 140 h limit) -> no main execution starts
prep $W/D; CR_DRIVER_TEST=1 CR_TEST_OUT=$W/D CR_TEST_URL=http://localhost:11502 CR_TEST_MAX_EST_H=0.000001 bash $CR/run_common_reader.sh; rc=$?
ok "D smoke estimate above the limit: exit 6, STOPPED_BUDGET, no main execution started" $([ $rc -eq 6 ] && [ -f $W/D/STOPPED_BUDGET ] && [ ! -f $W/D/smoke.done ] && [ -z "$(ls -d $W/D/c10*_e* 2>/dev/null)" ] && grep -q "BUDGET STOP before any scored execution" $W/D/logs/driver.log && echo 1 || echo 0)

kill $MP; [ $fail -eq 0 ] && echo "ALL PASS" || echo "FAILURES"
exit $fail
