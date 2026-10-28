"""Check every number printed in supplement sup:classab (tables classab-outcomes / contrasts / contributions and the
prose) and the main-text Class-A/B sentences against classAB_v2_oct26/values.json and validation.json."""
import json, re
from pathlib import Path
V = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/classAB_v2_oct26")
vals = json.load(open(V / "values.json")); val = json.load(open(V / "validation.json"))
S = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/closure_oct27/inputs/LER_supplementary_oct-27_updated.tex").read_text().splitlines()
M = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/closure_oct27/inputs/LER_manuscript_oct-27.tex").read_text()
chk = []
def ok(name, printed, value): chk.append({"item": name, "printed": printed, "value": value, "match": str(printed) == str(value)})
# tab:classab-outcomes
POL = {"Append two": "Append two", "Append four": "Append four", "Title only": "Title only", "\\LER{}": "LER"}
rows = {(r["class"], r["policy"]): r for r in vals["class_outcomes_fourpolicy"]}
for i, l in enumerate(S):
    m = re.match(r"^(A|B) & (Append two|Append four|Title only|\\LER\{\}) & (\d+) & (\d+) & (\d+) & ([0-9.]+) & ([0-9.]+) \\\\", l)
    if m and 3010 < i < 3040:
        r = rows[(m.group(1), POL[m.group(2)])]
        ok(f"L{i+1} outcomes {m.group(1)} {POL[m.group(2)]}", (m.group(3), m.group(4), m.group(5), m.group(6), m.group(7)), (str(r["new_answers"]), str(r["exact"]), str(r["remaining_abstentions"]), f"{r['F1_macro9']:.4f}", f"{r['EM_macro9']:.4f}"))
# tab:classab-contrasts
con = {(r["class"], r["contrast"], r["metric"]): r for r in vals["within_class_contrasts"]}
for i, l in enumerate(S):
    m = re.match(r"^(A|B) & (Append two|Append four|Title only) & \$([+-][0-9.]+)\$ & \$\[([+-][0-9.]+),\\,([+-][0-9.]+)\]\$ & \$\[([+-][0-9.]+),\\,([+-][0-9.]+)\]\$ & \$([+-][0-9.]+)\\ \[([+-][0-9.]+),\\,([+-][0-9.]+)\]\$", l)
    if m:
        f = con[(m.group(1), f"LER - {m.group(2)}", "F1")]; e = con[(m.group(1), f"LER - {m.group(2)}", "EM")]
        ok(f"L{i+1} contrast {m.group(1)} {m.group(2)}", m.groups()[2:], (f"{f['delta_macro9']:+.4f}", f"{f['ci95'][0]:+.4f}", f"{f['ci95'][1]:+.4f}", f"{f['ci99.1667_bonferroni6'][0]:+.4f}", f"{f['ci99.1667_bonferroni6'][1]:+.4f}", f"{e['delta_macro9']:+.4f}", f"{e['ci95'][0]:+.4f}", f"{e['ci95'][1]:+.4f}"))
# tab:classab-contributions
ctb = {(r["study"], r["contrast"]): r for r in vals["contributions"] if r["metric"] == "F1"}
for i, l in enumerate(S):
    m = re.match(r"^(Recovery|Four-policy) & \\LER\{\} \$-\$ (RAG baseline|Append two|Append four|Title only) & \$([+-][0-9.]+)\$ & \$([+-][0-9.]+)\$ & \$([+-][0-9.]+)\$ & ([0-9.]+) \\\\", l)
    if m:
        r = ctb[("recovery" if m.group(1) == "Recovery" else "fourpol", f"LER - {m.group(2)}")]
        ok(f"L{i+1} contribution {m.group(1)} {m.group(2)}", m.groups()[2:], (f"{r['contribution_A']:+.5f}", f"{r['contribution_B']:+.5f}", f"{r['overall_gain_from_rows']:+.5f}", f"{r['share_B_pct']:.1f}"))
# prose
text = "\n".join(S[2984:3122])
pooled = {r["contrast"]: r for r in vals["within_class_contrasts"] if r["class"] == "B" and r["metric"] == "F1"}
ok("pooled B diffs 0.1863/0.0365/0.0578", re.search(r"differences of\s+([0-9.]+), ([0-9.]+) and ([0-9.]+)", text).groups(), tuple(f"{pooled[f'LER - {c}']['delta_pooled']:.4f}" for c in ("Append two", "Append four", "Title only")))
sv = {(r["policy"], r["criterion"][:17]): r for r in vals["classB_support_visibility"] if r["study"] == "fourpol"}
comp = [r for r in vals["classB_support_visibility"] if r["study"] == "fourpol" and r["criterion"].startswith("support completed")]
ok("completion 646/343/612/532", re.search(r"complete (\d+), (\d+), (\d+) and (\d+) of", text).groups(), tuple(str(next(r["n"] for r in comp if r["policy"] == p)) for p in ("LER", "Append two", "Append four", "Title only")))
wp = ctb[("recovery", "LER - Whole pool")]
ok("whole-pool within-B pooled/macro9 -0.0716/-0.0694", re.search(r"is \$(-[0-9.]+)\$\s+with equal question weights and \$(-[0-9.]+)\$", text).groups(), (f"{wp['within_class_mean_diff_B_pooled']:.4f}", f"{wp['within_class_mean_diff_B_macro9']:.4f}"))
ok("whole-pool contributions -0.01681/+0.00264", re.search(r"is\s+\$(-[0-9.]+)\$; Class A contributes\s+\$(\+[0-9.]+)\$", text).groups(), (f"{wp['contribution_B']:.5f}", f"{wp['contribution_A']:+.5f}"))
ok("main 96.0%", re.search(r"attributes ([0-9.]+)\\% of the overall", M).group(1), f"{ctb[('fourpol', 'LER - Append two')]['share_B_pct']:.1f}")
json.dump({"checks": chk, "n": len(chk), "mismatches": [c for c in chk if not c["match"]], "extra_keys_available": list(comp[0].keys())}, open("../outputs/classab_cells_check.json", "w"), indent=1)
print(len(chk), "checks;", "mismatches:", [c for c in chk if not c["match"]])
