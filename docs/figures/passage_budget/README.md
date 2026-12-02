# LER passage-budget figure

This figure is a two-panel, double-column plot (7.12 × 2.80 in) of the repair-addition budget k = 1–4:
- **Panel (a):** macro F1 and EM on initial abstentions, against repair prompt tokens.
- **Panel (b):** paired F1 gains of k = 3 and k = 4 over the default k = 2, with unadjusted 95% CIs.

It is generated entirely from the aggregates in `budget_data.json`. It needs no model weights, raw inference logs, GPU,
rescoring or bootstrap.

## Regenerate

Run from anywhere; the script reads the JSON and writes the figures next to itself:

    python3 docs/figures/passage_budget/plot_budget.py      # from the LER repository root

**Versions used** (2026-11-10): Python 3.13.9, matplotlib 3.10.6, numpy 2.3.5.
- Fonts: STIXGeneral, which ships with matplotlib, with DejaVu Serif as fallback.
- Requirements: `matplotlib` and `numpy` only.

## Files

| File | Content |
|---|---|
| `plot_budget.py` | Plotting source (matplotlib, Agg backend) |
| `budget_data.json` | Point estimates, reported paired contrasts and scope notes; this is the only data input |
| `ler_budget_sensitivity.pdf` | Vector figure for the manuscript; fonts are embedded as TrueType (Type 42), so the text is extractable |
| `ler_budget_sensitivity.svg` | Vector figure with editable text (`svg.fonttype = none`); labels containing math are written one `<tspan>` per glyph |
| `ler_budget_sensitivity.png` | 300-dpi raster (2136 × 840 px) |

## Data

### Point estimates (panel a)

| Addition budget | F1 | EM | Repair prompt tokens |
|---|---:|---:|---:|
| k = 1 | 0.3195 | 0.2650 | 1,532 |
| k = 2 (default) | 0.4155 | 0.3379 | 1,633 |
| k = 3 | 0.4294 | 0.3646 | 1,770 |
| k = 4 | 0.4472 | 0.3768 | 1,915 |

### Reported paired F1 contrasts

| Contrast | F1 difference | 95% CI |
|---|---:|---|
| k = 2 − k = 3 | −0.0138 | [−0.0457, +0.0188] |
| k = 2 − k = 4 | −0.0317 | [−0.0605, −0.0031] |

The reported k = 2 − k = 1 F1 gain is +0.0961. It is stored in the JSON and not plotted.

### Sign reversal for panel (b)

Panel (b) shows gains relative to k = 2. The script negates each reported difference, and its interval becomes
[−upper, −lower]:

| Plotted contrast | F1 gain | 95% CI |
|---|---:|---|
| k = 3 − k = 2 | +0.0138 | [−0.0188, +0.0457] |
| k = 4 − k = 2 | +0.0317 | [+0.0031, +0.0605] |

**Why rounded scores don't reproduce the contrasts.** The contrasts were computed from unrounded per-question scores. Subtracting the four-decimal means above can differ by 0.0001: 0.4294 − 0.4155 = 0.0139, against the reported 0.0138, and 0.4155 − 0.3195 = 0.0960, against the reported 0.0961. The reported values are kept; they are never recomputed from the displayed means.

## Scope and definitions

- **Population:** 473 initial abstentions in cohort 1, not all questions.
- **Execution:** one interleaved ablation execution.
- **Scores:** equal-weight macros of the three dataset means, computed over the initial abstentions. They are not end-to-end scores over all questions.
- **Reader:** the standard repair-reader protocol, with at most one retry.
- **Cost:** mean repair-stage prompt tokens per initial abstention, including retries. Reader output tokens and passage-scoring computation are excluded.
- **Intervals:** unadjusted paired 95% bootstrap confidence intervals for differences between budgets.
  - They are drawn only in panel (b).
  - No interval is attached to the individual F1 or EM values in panel (a).
- **Default budget:** k = 2 was fixed during development.
- **Lines:** the plotted lines join four observed settings with straight segments. They are not fitted curves.

## Interpretation

- The largest observed F1 increase is from one to two additions.
- Four additions give a further supported improvement over two, at a higher prompt-token cost: 17.3% more repair prompt tokens than k = 2.
- The k = 3 contrast remains uncertain, because its interval includes zero.

Do not describe k = 2 as optimal, and do not claim that every successive marginal gain decreases.

## Source and changes

**Source.** The figure comes from `LER/GPT_Feedback/LER_Budget_Figure_Source.zip` (SHA-256 `20777d4eacec6c05…`), supplied 2026-11-10.
- Its `plot_budget.py` and `budget_data.json` are the authoritative plotting inputs.
- The aggregate values are the author-supplied results of the cohort-1 passage-budget ablation. They were not re-verified against raw records in this task.
- The ZIP's `budget_section.tex` and `budget_table_for_supplement.tex` were **not** applied to any manuscript and are not copied here.

**Changes to the supplied files.**
- `budget_data.json` is byte-identical to the supplied file (SHA-256 `335d5b7df9014ce5…`).
- `plot_budget.py` has one rendering correction, made 2026-11-10 (supplied `e3f38b130694a407…` → current `51322229248b3fc7…`). In the reference rendering, the dotted k = 2 guide and the dashed zero line ran through the value labels ("k = 2 (default)", "0.4155", "0.3379", and both interval labels).
  - The labels now have a thin white background (zorder 1.5).
  - The two guide lines are drawn at zorder 1, so they pass behind the labels while the data lines and markers stay on top.
  - No position, value, colour, size or interval changed.

## Checks (2026-11-10)

- **Values:** all eight accuracy values, the four token values, both reported gains and their intervals, "(default)", and "Unadjusted paired 95% CIs" are present in the PDF text and the SVG text.
- **Visual inspection:** the PNG shows no clipped or overlapping labels.
- **Intervals:** the k = 3 interval crosses zero, and the k = 4 interval lies entirely above zero.
- **Sizes:** the PDF is one page, 512.64 × 201.6 pt (7.12 × 2.80 in). The SVG is the same size, and the PNG is 2136 × 840 px at 300 dpi.
- **Formats:** all three files are written from one figure object in a single run.
