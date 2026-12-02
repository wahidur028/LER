"""Reproduce the LER passage-budget figure from user-supplied aggregates.

No inference, rescoring, bootstrap resampling, or fitted curves are performed.
Requires Python, matplotlib, and numpy. Run: python3 plot_budget.py
"""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / "budget_data.json").read_text())
rows = data["points"]
k = np.array([r["k"] for r in rows])
tokens = np.array([r["prompt_tokens"] for r in rows])
f1 = np.array([r["f1"] for r in rows])
em = np.array([r["em"] for r in rows])

# Convert k=2 minus k>2 into k>2 minus k=2, reversing interval endpoints.
contrasts = data["reported_contrasts"]
gain = np.array([-r["f1_difference"] for r in contrasts])
low = np.array([-r["ci_upper"] for r in contrasts])
high = np.array([-r["ci_lower"] for r in contrasts])
assert np.all(low <= gain) and np.all(gain <= high)
assert tuple(tokens) == (1532, 1633, 1770, 1915)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9.5,
    "axes.labelsize": 9.5,
    "axes.titlesize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    "axes.linewidth": 0.65,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
    "savefig.facecolor": "white",
})

blue = "#165B76"
gray = "#656565"
fig, (ax, ci) = plt.subplots(
    1, 2, figsize=(7.12, 2.80),
    gridspec_kw={"width_ratios": [1.42, 1]},
)
fig.subplots_adjust(left=0.078, right=0.985, bottom=0.22,
                    top=0.84, wspace=0.39)

for pane in (ax, ci):
    pane.spines[["top", "right"]].set_visible(False)
    pane.tick_params(width=0.65, length=3)
    pane.set_axisbelow(True)

ax.set_title("(a) Accuracy and input cost", loc="left", pad=12)
ax.grid(axis="y", color="#E5E5E5", linewidth=0.55)
ax.axvline(tokens[1], color="#C1C1C1", linestyle=":", linewidth=0.8, zorder=1)
# Rendering fix (2026-11-10): reference/guide lines passed through value labels. Labels get a thin white
# background at zorder 1.5 (above the guide and grid, below the data lines); positions and values unchanged.
LABEL_BOX = dict(boxstyle="square,pad=0.06", facecolor="white", edgecolor="none")
ax.plot(tokens, f1, color=blue, marker="o", markersize=4.5,
        linewidth=1.35, label=r"$F_1$")
ax.plot(tokens, em, color=gray, marker="s", markersize=4.2,
        linestyle="--", linewidth=1.15, label="EM")
ax.scatter(tokens[1], f1[1], s=53, facecolor=blue, edgecolor="black",
           linewidth=0.65, zorder=4)
ax.scatter(tokens[1], em[1], s=45, marker="s", facecolor=gray,
           edgecolor="black", linewidth=0.65, zorder=4)
for ki, ti, fi, ei in zip(k, tokens, f1, em):
    label = rf"$k={ki}$" + (" (default)" if ki == 2 else "")
    ax.annotate(label, (ti, fi), xytext=(0, 9),
                textcoords="offset points", ha="center", va="bottom",
                fontsize=8.7, bbox=LABEL_BOX, zorder=1.5)
    ax.annotate(f"{fi:.4f}", (ti, fi), xytext=(0, -10),
                textcoords="offset points", ha="center", va="top",
                color=blue, fontsize=8.1, bbox=LABEL_BOX, zorder=1.5)
    ax.annotate(f"{ei:.4f}", (ti, ei), xytext=(0, -10),
                textcoords="offset points", ha="center", va="top",
                color=gray, fontsize=8.1, bbox=LABEL_BOX, zorder=1.5)
ax.set_xlim(1485, 1960)
ax.set_ylim(0.215, 0.505)
ax.set_xticks(tokens, [f"{v:,}" for v in tokens])
ax.set_yticks([0.25, 0.30, 0.35, 0.40, 0.45, 0.50])
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}"))
ax.set_xlabel("Repair prompt tokens per initial abstention", labelpad=6)
ax.set_ylabel("Macro score on initial abstentions", labelpad=7)
ax.legend(loc="upper left", frameon=False, ncol=2, handlelength=1.6,
          borderaxespad=0.15, columnspacing=0.9)

ci.set_title(r"(b) Paired $F_1$ gains over $k=2$", loc="left", pad=12)
ci.grid(axis="x", color="#E5E5E5", linewidth=0.55)
ci.axvline(0, color="#777777", linestyle="--", linewidth=0.85, zorder=1)
y = np.array([1., 0.])
ci.errorbar(gain, y, xerr=np.vstack([gain-low, high-gain]),
            fmt="o", color=blue, markersize=4.8, elinewidth=1.2,
            capsize=3.0, capthick=1.1)
ci.set_yticks(y, [r"$k=3$", r"$k=4$"])
ci.set_ylim(-0.52, 1.58)
ci.set_xlim(-0.026, 0.069)
ci.set_xticks([-0.02, 0, 0.02, 0.04, 0.06])
ci.xaxis.set_major_formatter(FuncFormatter(
    lambda v, _: "0" if abs(v) < 1e-10 else f"{v:+.2f}".replace("-", "\N{MINUS SIGN}")
))
ci.set_xlabel(r"Change in $F_1$ relative to $k=2$", labelpad=6)
for yi, g, lo, hi in zip(y, gain, low, high):
    label = f"{g:+.4f}  [{lo:.4f}, {hi:.4f}]".replace("-", "\N{MINUS SIGN}")
    ci.text(0.0215, yi+0.29, label, ha="center", va="center", fontsize=8.7, bbox=LABEL_BOX, zorder=1.5)
ci.text(0.5, 1.01, "Unadjusted paired 95% CIs", transform=ci.transAxes,
        ha="center", va="bottom", fontsize=8, color="#555555")

for ext in ("pdf", "svg", "png"):
    fig.savefig(ROOT / f"ler_budget_sensitivity.{ext}", dpi=300)
plt.close(fig)
print("Created ler_budget_sensitivity.pdf, .svg, and .png")
print(f"Prompt-token increase k1 to k2: {(tokens[1]/tokens[0]-1)*100:.3f}%")
print(f"Prompt-token increase k2 to k4: {(tokens[3]/tokens[1]-1)*100:.3f}%")
