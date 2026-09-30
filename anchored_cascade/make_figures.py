"""Manuscript figures F1, F3, F4 (F2 is the Mermaid architecture diagram in the report).

Every number is copied from TECHNICAL_REPORT.md tables (S9, S10.1, S11.2), which trace to run
outputs in S17. Output: figures/f{1,3,4}_*.pdf (vector, for the paper) + .png (preview).

    python make_figures.py --out figures
"""
from __future__ import annotations
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TEAL, AMBER, RED, GREY, INK = "#0E6B63", "#B07818", "#A8332A", "#8A8578", "#26251F"

def style():
    plt.rcParams.update({
        "font.family": "serif", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": INK, "text.color": INK, "axes.labelcolor": INK,
        "xtick.color": INK, "ytick.color": INK, "figure.dpi": 110, "savefig.dpi": 300,
    })

def save(fig, out, name):
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(out / f"{name}.png", bbox_inches="tight", dpi=200)
    plt.close(fig)
    print(f"  {name}.pdf / .png")

# ---- F1: A/B/C abstention decomposition across retrieval settings (S11.2) --------------------
def f1(out):
    settings = ["closed pool", "open domain\nP = 20", "open domain\nP = 50"]
    A = [34.8, 9.1, 10.9]       # reader failure: all gold already in prompt
    B = [65.2, 8.2, 15.5]       # selection failure: gold in pool, not selected
    C = [0.0, 82.6, 73.6]       # retrieval failure: gold not in pool
    fixable = [100.0, 17.4, 26.4]
    fig, ax = plt.subplots(figsize=(3.4, 2.5))
    x = range(3); w = 0.26
    ax.bar([i - w for i in x], A, w, color=TEAL, alpha=0.55, label="A  reader (gold in prompt)")
    ax.bar(x, B, w, color=TEAL, label="B  selection (gold in pool)")
    ax.bar([i + w for i in x], C, w, color=GREY, label="C  retrieval (gold not in pool)")
    for i in x:
        ax.annotate(f"A+B = {fixable[i]:.0f}%\nlocally fixable", (i - w / 2, max(A[i], B[i]) + 4),
                    ha="center", fontsize=7.5, color=TEAL, fontweight="bold")
    ax.set_xticks(list(x)); ax.set_xticklabels(settings)
    ax.set_ylabel("share of abstentions (%)"); ax.set_ylim(0, 124); ax.set_yticks((0, 25, 50, 75, 100))
    ax.legend(loc="upper left", bbox_to_anchor=(0.28, 1.02), frameon=False, handlelength=1.2)
    save(fig, out, "f1_abstention_decomposition")

# ---- F3: accuracy vs token cost, same 300 questions, unconstrained reader (S10.1) ------------
def f3(out):
    pts = [  # label, tokens, F1, color, marker
        ("rerank K=4", 515_084, 0.5152, GREY, "o"),
        ("rerank K=16", 885_511, 0.6286, AMBER, "s"),
        ("whole pool", 967_166, 0.6267, RED, "D"),
        ("LER k=2", 761_493, 0.6293, TEAL, "*"),
    ]
    fig, ax = plt.subplots(figsize=(3.4, 2.5))
    for lab, t, f, c, m in pts:
        ax.scatter(t / 1000, f, s=120 if m == "*" else 42, color=c, marker=m, zorder=3,
                   edgecolors="white", linewidths=0.6)
    ax.annotate("rerank K=4", (515, 0.5152), (552, 0.5115), fontsize=7.5)
    ax.annotate("LER k=2", (761, 0.6293), (742, 0.6455), fontsize=8, fontweight="bold", color=TEAL)
    ax.annotate("rerank K=16", (886, 0.6286), (862, 0.6135), fontsize=7.5)
    ax.annotate("whole pool", (967, 0.6267), (940, 0.6535), fontsize=7.5)
    ax.plot([515, 761], [0.5152, 0.6293], ls=":", lw=0.9, color=TEAL, zorder=1)
    ax.annotate("", xy=(770, 0.6293), xytext=(878, 0.6289),
                arrowprops=dict(arrowstyle="->", lw=0.9, color=INK))
    ax.text(824, 0.6335, "equal accuracy, \u221214% tokens", ha="center", fontsize=7, color=INK)
    ax.set_xlabel("total tokens for 300 questions (thousands)")
    ax.set_ylabel("macro F1")
    ax.set_xlim(450, 1045); ax.set_ylim(0.50, 0.664)
    save(fig, out, "f3_accuracy_vs_tokens")

# ---- F4: the context ceiling is the pipeline, not the model (S9) -----------------------------
def f4(out):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 2.5))
    # left: whole pool in the prompt, constraints lifted (each row as reported)
    rows = [
        ("pipeline as shipped", 0.3348, RED),
        ("document cap 8 → 25", 0.6069, TEAL),
        ("+ span list 45 → 200", 0.6183, TEAL),
        ("+ no sentence filter", 0.5985, TEAL),
        ("+ simple prompt", 0.6014, TEAL),
        ("all constraints removed", 0.6267, TEAL),
    ]
    y = range(len(rows))[::-1]
    for yi, (lab, v, c) in zip(y, rows):
        ax1.barh(yi, v, 0.62, color=c, alpha=1.0 if c == RED or lab.startswith("all") else 0.55)
        ax1.text(v + 0.008, yi, f"{v:.3f}", va="center", fontsize=7.5)
    ax1.set_yticks(list(y)); ax1.set_yticklabels([r[0] for r in rows], fontsize=7.5)
    ax1.set_xlim(0, 0.75); ax1.set_xlabel("macro F1  (whole pool in prompt, 300 questions)")
    ax1.set_title("lifting the inherited reader's constraints", fontsize=8.5)
    ax1.annotate("one hard-coded cap causes\n+0.272 of the +0.292 total", xy=(0.60, 4.08), xytext=(0.40, 4.85),
                 fontsize=7, color=INK, arrowprops=dict(arrowstyle="->", lw=0.8, color=INK))
    # right: with a clean pipeline, more context genuinely helps
    ks = ["K=4", "K=8", "K=16", "whole\npool"]
    vs = [0.5152, 0.6015, 0.6286, 0.6267]
    ax2.plot(range(4), vs, "-o", color=TEAL, ms=4.5)
    ax2.axhline(0.6293, ls="--", lw=0.9, color=AMBER)
    ax2.text(0.05, 0.632, "LER k=2 (0.6293)", fontsize=7.5, color=AMBER)
    for i, v in enumerate(vs):
        dy = 0.013 if i == 0 else -0.018
        ax2.annotate(f"{v:.3f}", (i, v), (i, v + dy), ha="center", fontsize=7)
    ax2.set_xticks(range(4)); ax2.set_xticklabels(ks)
    ax2.set_ylim(0.485, 0.66); ax2.set_xlabel("reranked documents in prompt")
    ax2.set_ylabel("macro F1")
    ax2.set_title("clean pipeline: context helps, then saturates", fontsize=8.5)
    fig.tight_layout(w_pad=2.0)
    save(fig, out, "f4_context_ceiling")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("figures"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    style()
    print(f"writing figures -> {a.out}")
    f1(a.out); f3(a.out); f4(a.out)
    (a.out / "NOTES.md").write_text(
        "# Figure notes\n\n"
        "Numbers are transcribed from TECHNICAL_REPORT.md; regenerate with `python make_figures.py`.\n\n"
        "* **F1** = report S11.2 (A/B/C decomposition; the thesis figure).\n"
        "* **F2** = the Mermaid architecture diagram in report S5 (re-typeset for the paper).\n"
        "* **F3** = report S10.1 fair comparison. The oracle line suggested in S18 is omitted: no\n"
        "  oracle run exists on this same 300-question set, and we plot only measured points.\n"
        "* **F4** = report S9: left panel the constraint-lifting table, right panel the clean-pipeline\n"
        "  K sweep against the LER reference.\n", encoding="utf-8")
    print("  NOTES.md")

if __name__ == "__main__":
    main()
