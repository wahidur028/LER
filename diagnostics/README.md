# Post-hoc diagnostics of run_20260911_075449_XRMkMX (2026-09-22)

Read-only analyses of the completed conditional run. Gold answers/support are used ONLY after prediction, for diagnosis.
Run each script with the `care` conda python from this folder (they add the project root to sys.path):

    /home/jovyan/anaconda3/envs/care/bin/python <script>.py

| Script | Question it answers | Output |
|---|---|---|
| score_live_run.py | EM/F1 of backbone vs conditional final answers, bootstrap CI, cost | score_live_run.output.txt, live_run_scores.json |
| failure_location.py | gold-doc coverage of backbone / recovery evidence per trigger | failure_location.output.txt, trigger_detail.json |
| candidate_span_test.py | is the gold answer among the heuristic candidate spans offered to the LLM? | candidate_span_test.output.txt |
| sentence_survival.py | does the answerer's sentence filter keep the gold supporting sentences? | sentence_survival.output.txt |
| hist302_analysis.py | same coverage/candidate analysis on the historical 302-trigger control collection | hist302_analysis.output.txt |
| edit_oracle.py | how many docs are missing for full coverage; title-link heuristic recall (model-free) | edit_oracle.output.txt |
| rerank_pilot.py | can one evidence-conditioned cross-encoder pass over the unselected pool find the missing gold doc? (GPU) | rerank_pilot.output.txt |
| swap_harm.py | would evicting the lowest-scored incumbent remove a gold doc? (GPU) | swap_harm.output.txt |
