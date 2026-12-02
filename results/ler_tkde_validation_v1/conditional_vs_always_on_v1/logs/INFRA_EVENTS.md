# CAO-v1 part 1 (U1): infrastructure events

| Time (UTC) | Event |
|---|---|
| 2026-11-25T02:01:15Z | Protocol frozen (PROTOCOL_U1.sha256). Selector check 556/556 equal; smoke 6/6 single-call rows; resume redid nothing. |
| 2026-11-25T02:01:15Z | Policy-inference web page server (port 7860) stopped so no other client uses the GPU or the Ollama server during the run. Ollama pid 2997, 0.34.2, NUM_PARALLEL=1, KEEP_ALIVE=-1. |
| 2026-11-25T02:01:15Z | Driver run_u1.sh launched (9 executions, frozen order). |
| 2026-11-25T02:19:42Z | Author asked to add the with-retry condition. U1-only driver and runner stopped at c101_e1 170/1500 rows, before any scoring. Records moved to runs/_stopped_U1_only_20261125/ and excluded from analysis. |
| 2026-11-25T02:20:10Z | Author asked to keep the web page server running. It was restarted (port 7860) and stays up during the run; its job log (policy_inference_nov24/ui_server.log) marks any overlapping page use. |
| 2026-11-25T02:23:16Z | PROTOCOL_U.md frozen (PROTOCOL_U.sha256). Smoke (smoke/run_U_e0): 6 rows, 7 requests (1 retry), U1/U2 records correct, resume redid nothing. Web page server running (author decision). |
| 2026-11-25T02:23:16Z | Driver run_u.sh launched (9 executions, frozen order). |
| 2026-11-26T08:12:09Z | All 9 U executions complete (13,500 rows, one invocation each, no interruption). |
| 2026-11-27 | Analysis run (analyze_cao_u.py, 20,000 replicates): 30/30 checks pass; outputs in analysis/. |
