# Repository working-tree report (closure item 4e) — 2026-10-27T02:24:56Z

Repository: /home/jovyan/wahidur_vol/RECOVER_ASTAR/LER (private; remote origin = git@github.com:wahidur028/LER.git, not re-stated in any manuscript)
Branch: tkde-integration-oct26 at 444f442 (2026-10-26 CR-v1 common-reader study, alias-inclusive B/D scoring, variant B exports, r3)

## Branches (local = remote for every branch)
alias-sensitivity-2wiki 443df8d origin/alias-sensitivity-2wiki 
main d045493 origin/main 
tkde-integration-oct26 444f442 origin/tkde-integration-oct26 
tkde-validation d045493 origin/tkde-validation 

## Ancestry of the two unmerged branches
main == tkde-validation == d045493
alias-sensitivity-2wiki (443df8d) is an ancestor of tkde-integration-oct26: yes
main is an ancestor of tkde-integration-oct26: yes
commits in tkde-integration-oct26 not in main:
  444f442 CR-v1 common-reader study, alias-inclusive B/D scoring, variant B exports, r3
  443df8d Post hoc 2WikiMultihopQA alias sensitivity (CPU only), report revision r2
commits in alias-sensitivity-2wiki not in tkde-integration-oct26: 0
commits in main not in tkde-integration-oct26: 0
=> a merge of tkde-integration-oct26 into main would be a fast-forward (no conflicts possible); alias-sensitivity-2wiki carries no work outside tkde-integration-oct26. Nothing was merged or deleted.

## Dirty tracked files (git status, before/after this task)
Pre-existing (author's own, untouched by this task):
  M manuscript/references.bib ; D manuscript/{MANUSCRIPT_PATCH_MAP.md,README.md,manuscript.tex,stub_compile_check.py,supplementary.tex}
Made by this task:
  M README.md ; M .gitignore

## Untracked files
Pre-existing: Draft/ (2 drafts), 8 handover zips + CLAUDE_DCR...md + closure instructions in GPT_Feedback/, data/data_ids.zip, manuscript/LER_manuscript_oct-27.tex, manuscript/LER_supplementary_oct-27_updated.tex (the current manuscripts; manuscript.tex/supplementary.tex deleted in the tree)
Added by this task: RELEASE_ALLOWLIST.txt, requirements-analysis.txt, results/ler_tkde_validation_v1/{audit_v2_oct26,classAB_v2_oct26,closure_oct27}/

## git status --porcelain (full)
   M .gitignore
   M README.md
   D manuscript/MANUSCRIPT_PATCH_MAP.md
   D manuscript/README.md
   D manuscript/manuscript.tex
   M manuscript/references.bib
   D manuscript/stub_compile_check.py
   D manuscript/supplementary.tex
  ?? GPT_Feedback/LER_Claude_audit_closure_instructions.txt
  ?? RELEASE_ALLOWLIST.txt
  ?? manuscript/LER_manuscript_oct-27.tex
  ?? manuscript/LER_supplementary_oct-27_updated.tex
  ?? requirements-analysis.txt
  ?? results/ler_tkde_validation_v1/audit_v2_oct26/
  ?? results/ler_tkde_validation_v1/classAB_v2_oct26/
  ?? results/ler_tkde_validation_v1/closure_oct27/

## Credential scan (tracked tree): no API keys, private keys or tokens found (patterns: api[_-]?key=, BEGIN PRIVATE, hf_/sk-/ghp_ tokens)
## Personal repository URL in manuscripts: /home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/manuscript/LER_supplementary_oct-27_updated.tex:0 /home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/manuscript/LER_manuscript_oct-27.tex:0  (counts per file; both 0 = none)
