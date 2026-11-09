# Manuscript integration notes

Base files: `LER_manuscript_oct-28.tex` and `LER_supplementary_oct-28.tex` (hashes unchanged; see `INPUT_HASHES_initial.sha256`).
Revision r2 changes the proposed text in entries 5 and 7 only (see `ERRATA.md`). Nothing here has been applied. Each entry gives location / current text / proposed replacement / reason / evidence source.
The proposed text uses the final results, and every number comes from `PRIMARY_CONTRASTS.csv` or `analysis/secondary/`.
New tables are in `tables/addexp_main_tables.tex` and `tables/addexp_supplement_tables.tex`.

**Unchanged:** the LER method, algorithm, figure, k, the original four-policy table, `tab:baselines`, the abstract and the
conclusion. None of their statements is contradicted, because they make no claim about Iter-RetGen, ICR or title independence.

## 1. Baselines

* **Location:** `\subsection{Baselines}\label{sec:setup-baselines}`, end of the first paragraph.
* **Current text:** "This study compares policies under a common reader protocol; it does not match total computation (Supplement S18)."
* **Proposed replacement:** keep the sentence and add:
  > Two further studies were specified before execution. ICR-Q adapts in-context reranking \cite{chen2025icr} to the reader's Gemma 4 E4B checkpoint as a matched selector. A closed-pool adaptation of Iter-RetGen \cite{shao2023iterretgen} uses its three-shot chain-of-thought demonstrations and the five highest-scoring pool passages at each iteration, on the 300 common questions, for up to three iterations (Supplements S5 and S9).
* **Reason:** introduces both comparators and keeps closed-pool adaptations distinct from the original systems.
* **Evidence source:** `PROTOCOL.md` sections 2 and 4; `SOURCE_AND_ADAPTATION_LEDGER.csv`.

## 2. Statistical protocol

* **Location:** `\subsection{Metrics and statistical protocol}`, last active paragraph.
* **Current text:** "Scoring and resampling details are documented (Supplements S2, S3, S9 and S18)."
* **Proposed replacement:**
  > The additional studies average each question over three executions before paired bootstrapping, with 20{,}000 replicates, within the nine cohort--dataset strata or, for the 300 common questions, within datasets. Five primary $F_1$ contrasts use Bonferroni-adjusted 99\% intervals: \LER{} versus ICR-Q, the conditioning effect with titles removed, its change from the title-bearing effect, and fresh \LER{} versus Iter-RetGen at $T=2$ and $T=3$. Scoring and resampling details are documented (Supplements S2, S3, S5, S9 and S18).
* **Reason:** states the new family without changing the existing protocols.
* **Evidence source:** `PROTOCOL.md` section 5.

## 3. Selector study

* **Location:** `\subsection{Targeted selection under a matched budget}\label{sec:res-expansion}`, after the question-type paragraph.
* **Current text:** "...compares \LER{} with uniform Top-6 and Top-8 reading under a common reader protocol (Section~\ref{sec:res-common-reader})."
* **Proposed replacement:** keep the paragraph, then add this paragraph and `tab:addexp-selection`:
  > A separate repeated study adds the attention-based ICR-Q selector on the same 1{,}462 abstentions, with fresh repair responses across three executions. \LER{} exceeds ICR-Q by 0.0516 in end-to-end macro $F_1$ (95\% CI: [0.0448, 0.0586]; Bonferroni-adjusted 99\% CI: [0.0427, 0.0609]; Table~\ref{tab:addexp-selection}). The difference between ICR-Q and Append two is $-0.0052$ (95\% CI: [$-0.0117$, 0.0013]) and remains uncertain. The advantage of \LER{} over Append two replicates at 0.0465 (95\% CI: [0.0396, 0.0533]). These results concern this adaptation, which runs on the reader's checkpoint, not in-context reranking in general.
* **Reason:** retains the original four-policy table and separates the new study.
* **Evidence source:** `PRIMARY_CONTRASTS.csv` (`LER_minus_ICRQ`, `ICRQ_minus_Append2`, `d_full_LER_minus_Append2`).

## 4. Title-metadata sensitivity

* **Location:** `\subsection{Ranking-component ablations}`, after its first paragraph.
* **Current text:** "These results support retaining both signals in \LER{}."
* **Proposed replacement:** keep the sentence, then add this paragraph and `tab:addexp-title`:
  > A repeated sensitivity study removes titles and metadata from selector inputs on all 4{,}500 questions, while the reader receives the original passages. Conditioned selection still exceeds question-only selection by 0.0312 (95\% CI: [0.0243, 0.0381]; Bonferroni-adjusted 99\% CI: [0.0222, 0.0402]; Table~\ref{tab:addexp-title}). This effect is 0.0153 smaller than the title-bearing contrast (95\% CI: [$-0.0220$, $-0.0087$]; Bonferroni-adjusted 99\% CI: [$-0.0241$, $-0.0067$]). Evidence conditioning therefore keeps a benefit without title cues on these benchmarks, but about one third of the advantage depends on them. The title-free condition also omits the link prior, so the change does not isolate title text alone. All three benchmarks are Wikipedia-derived, and this study does not test other document collections.
* **Reason:** reports the cue dependence directly and keeps it from reading as non-Wikipedia validation.
* **Evidence source:** `PRIMARY_CONTRASTS.csv` (`d_removed`, `change`).

## 5. Iterative comparison

* **Location:** `\subsection{Comparison with adapted systems}\label{sec:res-baselines}`, after the first paragraph.
* **Current text:** "...a complete system latency advantage remains unestablished (Supplement S5)."
* **Proposed replacement:** keep the paragraph and `tab:baselines`, then add this paragraph and `tab:addexp-iterative`:
  > A separately identified repeated extension compares a fresh \LER{} pipeline with the closed-pool Iter-RetGen adaptation on the same 300 questions (Table~\ref{tab:addexp-iterative}). The adaptation has the higher $F_1$ point estimate at $T=2$ (0.6728 versus 0.6262). \LER{} minus $T=2$ is $-0.0466$ (95\% CI: [$-0.0889$, $-0.0045$]), and the Bonferroni-adjusted 99\% interval includes zero ([$-0.1029$, 0.0080]). \LER{} minus $T=3$ is $-0.0164$ (95\% CI: [$-0.0562$, 0.0235]; Bonferroni-adjusted 99\% CI: [$-0.0701$, 0.0358]). These results do not show that \LER{} is more accurate than this adaptation, and the intervals do not show equivalence. \LER{} uses 2{,}435 tokens and 1.77 reader calls per question, against 6{,}752 and 2.00 at $T=2$ and 10{,}091 and 3.00 at $T=3$. Its measured time of 8.53\,s compares with 9.42\,s and 14.15\,s, cross-encoder time included. \LER{} abstains on 17.7\% of questions, whereas the adaptation answers all of them; answers with zero $F_1$ occur on 13.7\% of questions for \LER{} and 23.0\% at $T=2$. Answers were identical across the three executions, so these intervals do not capture variation beyond this run. An archived \LER{} run differed on 31 of 300 answers (macro $F_1$ 0.6104); the cause is not established, and equivalence of the archived and fresh runners is unverified.
* **Reason:** retains an unfavorable result and keeps this extension separate from the four-system table, which has a different execution and time boundary. Do not merge the rows.
* **Evidence source:** `PRIMARY_CONTRASTS.csv`; `analysis/secondary/resources_study3.csv`, `admissions.csv`, `determinism.csv`, `s5_archived_vs_fresh.txt`, `s5_runner_comparison.json`.

## 6. Discussion

* **Location:** `\section{Discussion}\label{sec:discussion}`, end of the final paragraph.
* **Current text:** "The practical value of \LER{} is therefore bounded repair: it revisits discarded evidence while preserving the initial context and existing answers."
* **Proposed replacement:** keep the sentence and add:
  > Iterative generation offers a different trade-off. In the closed-pool Iter-RetGen adaptation, a second iteration improves on the first, a third does not improve further, and the $T=2$ point estimate exceeds that of \LER{}, although its adjusted interval includes zero. \LER{} uses fewer tokens and reader calls than those two budgets and keeps abstention for unresolved questions (Section~\ref{sec:res-baselines}). Evidence conditioning also keeps a benefit after titles are removed from selector inputs, but with about one third less advantage (Table~\ref{tab:addexp-title}).
* **Reason:** states what the new studies change in the interpretation.
* **Evidence source:** `RESULT_TO_CLAIM.csv`.

## 7. Limitations

* **Location:** `\section{Limitations and Future Work}\label{sec:limitations}`, second paragraph.
* **Current text:** "The matched-selection study uses one execution per cohort. The common-reader study uses three. Both use the primary reader."
* **Proposed replacement:**
  > The matched-selection study uses one execution per cohort. The common-reader study and the additional selector, title-sensitivity and iterative studies use three. All use the primary reader. Repeated executions in one serving session need not capture variation between sessions: answers in the iterative study were identical across executions but differed from an earlier \LER{} run, and equivalence of the two runners is unverified.
* **Reason:** the current sentence would become incomplete, and the new evidence limits what repeated executions show.
* **Evidence source:** `analysis/secondary/determinism.csv`, `s5_archived_vs_fresh.txt`, `s5_runner_comparison.json`.

## 8. Supplement

* **Location:** `\section{Matched selection and initial-context controls}\label{sup:context}`, new subsection at the end; `\section{Adapted baselines in full}\label{sup:baselines}`, new subsection at the end.
* **Current text:** none (additions).
* **Proposed replacement:**
  * In S9, add `tab:addexp-datasets`, `tab:addexp-classes` and `tab:addexp-bridge`, and this text:
    > Class B supplies 96.9\% of the \LER{} $-$ ICR-Q gain and 96.5\% of $d_{\mathrm{removed}}$. All Class-A intervals include zero after correction, which is uncertainty, not evidence of no effect. After excluding 329 bridge-comparison questions, \LER{} $-$ ICR-Q is 0.0289 (95\% CI: [0.0231, 0.0350]), $d_{\mathrm{removed}}$ is 0.0135 ([0.0076, 0.0194]) and the change is $-0.0098$ ([$-0.0161$, $-0.0035$]). The six-contrast class family was enumerated after the primary results were available.
  * In S5, add the Iter-RetGen adaptation details from the r2 `SOURCE_AND_ADAPTATION_LEDGER.csv` (IRG-01..13; IRG-11 is corrected there), including the development format repair in `PROTOCOL.md` section 4.1.
* **Reason:** subgroup detail belongs in the supplement.
* **Evidence source:** `analysis/secondary/class_contrasts.csv`, `class_contributions.csv`, `bridge_exclusion.csv`, `per_dataset_contrasts.csv`.
