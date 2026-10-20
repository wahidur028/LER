"""Review closure / AV6 item "answer-normalization edge cases": inventory of every main-evaluation prediction whose
project score and official score disagree (AV2_AV3 cohorts 101-103; systems: backbone, backbone + LER, backbone +
whole-pool re-read). Scores use the frozen GoldV2 rules; nothing is rescored or changed. CPU only.

Project normalizer (cessa metrics_answer.normalize_answer): lowercase; articles removed; every character outside
[a-z0-9 whitespace] replaced by a space (so accented letters and intra-word punctuation split tokens). Official
normalizer (score_v2.off_norm, SQuAD style): lowercase; ASCII punctuation deleted (joining the pieces); articles
removed; non-ASCII letters kept; official F1 is 0 on HotpotQA/2Wiki when exactly one side is yes/no/noanswer.

Reason for each disagreement (first that applies): yes_no_rule; non_ascii (prediction or a gold answer contains a
non-ASCII character); intraword_punctuation (punctuation between word characters, e.g. "U.S.", "O'Neill", "1990-91");
other_punctuation; other. Also reports macro F1/EM under both scorers and the LER gain under both.

    python tkde_validation/review_closure_v1/normalization_edges.py
"""
from __future__ import annotations
import json, re, string
from collections import Counter
from rc_common import DATASETS, OUT, ROOT, V, boot, gold, jl, macro, project_norm, sha, write_csv, write_json

COH = {"cohort101": "seed101", "cohort102": "seed102", "cohort103": "seed103"}


def reason(pred: str, refs: list[str], ds: str) -> str:
    yn = {"yes", "no", "noanswer"}
    from score_v2 import off_norm
    if ds in ("hotpotqa", "2wiki") and (off_norm(pred) in yn or any(off_norm(g) in yn for g in refs)): return "yes_no_rule"
    texts = [pred] + refs
    if any(any(ord(ch) > 127 for ch in t) for t in texts): return "non_ascii"
    if any(re.search(r"\w[" + re.escape(string.punctuation) + r"]+\w", t) for t in texts): return "intraword_punctuation"
    if any(any(ch in string.punctuation for ch in t) for t in texts): return "other_punctuation"
    return "other"


def main():
    from score_v2 import off_norm
    rows, summary, problems = [], {}, []
    for c, seed in COH.items():
        files = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/{seed}/{ds}_test500_{seed}.jsonl" for ds in DATASETS}
        g = gold(files); d = V / "AV2_AV3" / c
        B = {(b["dataset"], b["example_id"]): b for b in jl(d / "backbone.jsonl")}
        R = {(r["dataset"], r["example_id"]): r for r in jl(d / "repair.jsonl")}
        systems = {"backbone": {k: b["answer"] for k, b in B.items()},
                   "LER": {k: (R[k]["arms"]["LER_MATCHED"]["answer"] if k in R else b["answer"]) for k, b in B.items()},
                   "POOL": {k: (R[k]["arms"]["POOL_MATCHED"]["answer"] if k in R else b["answer"]) for k, b in B.items()}}
        sc = {}
        for sname, ans in systems.items():
            f1p, emp, f1o, emo = {}, {}, {}, {}
            for k, x in ans.items():
                emp[k], f1p[k] = g.score(k, x, "project"); emo[k], f1o[k] = g.score(k, x, "official")
                if (emp[k], round(f1p[k], 12)) != (emo[k], round(f1o[k], 12)):
                    refs = g.refs[k]
                    rows.append({"cohort": c, "system": sname, "dataset": k[0], "example_id": k[1], "prediction": x,
                                 "gold_answers": " | ".join(refs), "project_em": emp[k], "project_f1": f1p[k],
                                 "official_em": emo[k], "official_f1": f1o[k], "project_norm_prediction": project_norm(x),
                                 "official_norm_prediction": off_norm(x), "reason": reason(str(x), refs, k[0])})
            sc[sname] = {"project": {"macro_f1": macro(f1p)[1], "macro_em": macro(emp)[1], "_f1": f1p},
                         "official": {"macro_f1": macro(f1o)[1], "macro_em": macro(emo)[1], "_f1": f1o}}
        pub = json.loads((d / "scores/scores.json").read_text())["end_to_end"]
        summary[c] = {"files_sha256": {ds: sha(f) for ds, f in files.items()},
                      "macro": {s: {sc_: {k: v for k, v in sc[s][sc_].items() if not k.startswith("_")} for sc_ in ("project", "official")}
                                for s in sc},
                      "LER_gain": {"project": boot(sc["backbone"]["project"]["_f1"], sc["LER"]["project"]["_f1"]),
                                   "official": boot(sc["backbone"]["official"]["_f1"], sc["LER"]["official"]["_f1"])},
                      "disagreements": {f"{a}|{b}": n for (a, b), n in Counter((r["system"], r["reason"]) for r in rows if r["cohort"] == c).items()},
                      "published_end_to_end_keys": list(pub)[:8]}
    tot = Counter((r["system"], r["reason"]) for r in rows)
    out = {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems,
           "disagreement_count": len(rows), "by_system_and_reason": {f"{a}|{b}": n for (a, b), n in sorted(tot.items())},
           "cohorts": summary,
           "conclusion": "Inventory only. The frozen rules are unchanged; the project scorer stays primary and the official "
                         "scorer is reported as sensitivity; no published score is rewritten."}
    write_csv(OUT / "normalization_edges.csv", rows); write_json(OUT / "normalization_edges_summary.json", out)
    print(json.dumps({"status": out["status"], "disagreements": len(rows), "by": out["by_system_and_reason"],
                      "gains": {c: {k: round(v["delta"], 4) for k, v in s["LER_gain"].items()} for c, s in summary.items()}}, indent=1))


if __name__ == "__main__":
    main()
