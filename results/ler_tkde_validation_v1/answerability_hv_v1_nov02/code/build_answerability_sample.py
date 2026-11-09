"""Draw and freeze the answerability sample from MuSiQue-Full dev (CPU only; reads no model outcome).

Unit: one official answerable/unanswerable pair (the two MuSiQue-Full instances that share an id; the official evaluator groups
them by that id). Frame: the 1,559 MuSiQue dev ids that the exposure registry marks untouched by cascade development
(recover_untouched_test_v1/exposure_cascade/untouched_musique.txt). Strata: hop count from the id prefix. Allocation:
proportional, largest remainder, 400 pairs, seed 20261103. Overlap with every project id list found is recorded, not filtered.

Runtime files keep only id, question and each paragraph's idx/title/paragraph_text, so no answer, alias, support flag,
decomposition or answerability label reaches the runners. Scoring files are the official records, unchanged.
Writes answerability/{sample_manifest.csv, sample_summary.json, runtime/, scoring/, SAMPLE_HASHES.sha256}."""
from __future__ import annotations
import csv, hashlib, json, random
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; W = HERE.parent; ROOT = W.parents[2]; WS = ROOT.parent
SRC = W / "external/musique_data/full_dev.voidful.jsonl"; SRC2 = W / "external/musique_data/full_dev.bdsaglam.jsonl"
SRC_SHA = "8cab31d56a3a1c4ef491b205a8dab3f1ac9c66e472098c6cf1de4e20294f7a4a"       # equals the Git LFS oid on bdsaglam/musique
ANS_LOCAL = ROOT / "data/benchmarks/full_validation/musique_validation.jsonl"
FRAME = ROOT / "reports/recover_untouched_test_v1/exposure_cascade/untouched_musique.txt"
N_PAIRS, SEED = 400, 20261103
OUT = W / "answerability"
OVERLAP = {"cohort101": ROOT / "reports/recover_untouched_test_v1/cohorts/seed101/musique_ids_seed101.txt",
           "cohort102": ROOT / "reports/recover_untouched_test_v1/cohorts/seed102/musique_ids_seed102.txt",
           "cohort103": ROOT / "reports/recover_untouched_test_v1/cohorts/seed103/musique_ids_seed103.txt",
           "exposure_cascade_dev": ROOT / "reports/recover_untouched_test_v1/exposure_cascade/exposure_musique.txt",
           "exposure_project_wide": ROOT / "reports/recover_untouched_test_v1/exposure/exposure_musique.txt",
           "e4_300": ROOT / "reports/experiments/e4_cohort/musique_e4.jsonl",
           "router_dev300": WS / "ABSTENTION_ROUTER/data/cohorts/dev300/musique_dev300_ids.txt",
           "dcr_dev1": WS / "DCR/data/cohorts/dev1/musique_dev1_ids.txt",
           "dcr_test2": WS / "DCR/experiments/tkde_revision_v1/data/cohorts/test2/musique_test2_ids.txt",
           "dcr_test3": WS / "DCR/experiments/tkde_revision_v1/data/cohorts/test3/musique_test3_ids.txt",
           "reader_failures_dev1": WS / "Reader_Failures/data/cohorts/dev1/musique_dev1_ids.txt",
           "reader_failures_test2": WS / "Reader_Failures/experiments/tkde_revision_v1/data/cohorts/test2/musique_test2_ids.txt",
           "reader_failures_test3": WS / "Reader_Failures/experiments/tkde_revision_v1/data/cohorts/test3/musique_test3_ids.txt",
           "learned_scorer_val500": ROOT / "data/benchmarks/learned_scorer_v2/musique_val500_seed2026_ids.txt",
           "learned_scorer_train3000": ROOT / "data/benchmarks/learned_scorer_v2/musique_train3000_seed2026_ids.txt",
           "official_random500_s42": ROOT / "data/benchmarks/official_random500/musique_dev_random500_seed42_ids.txt",
           "official_random500_s314": ROOT / "data/benchmarks/official_random500/musique_dev_random500_seed314_ids.txt",
           "official_random500_s2026": ROOT / "data/benchmarks/official_random500/musique_dev_random500_seed2026_ids.txt"}


def sha(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_text(s: str) -> str: return hashlib.sha256(s.encode("utf-8")).hexdigest()
def jl(p: Path) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def ids(p: Path) -> set: return {json.loads(l)["id"] for l in p.open()} if p.suffix == ".jsonl" else {l.strip() for l in p.open() if l.strip()}
def hop(i: str) -> str: return i.split("__", 1)[0][:4]                    # 2hop / 3hop / 4hop
def ptext(r: dict) -> set: return {(p["title"], p["paragraph_text"]) for p in r["paragraphs"]}
def runtime(r: dict) -> dict: return {"id": r["id"], "question": r["question"], "paragraphs": [{"idx": p["idx"], "title": p["title"], "paragraph_text": p["paragraph_text"]} for p in r["paragraphs"]]}


def main() -> int:
    assert sha(SRC) == SRC_SHA and sha(SRC2) == SRC_SHA, "MuSiQue-Full dev copies differ from the recorded hash"
    rows = jl(SRC)
    A = {r["id"]: r for r in rows if r["answerable"] is True}; U = {r["id"]: r for r in rows if r["answerable"] is False}
    assert len(rows) == 4834 and len(A) == len(U) == 2417 and set(A) == set(U), "pairing"
    loc = {r["id"]: r for r in jl(ANS_LOCAL)}
    assert set(loc) == set(A) and all(loc[i]["question"] == A[i]["question"] == U[i]["question"] for i in A), "questions"
    frame = sorted(ids(FRAME)); assert len(frame) == 1559 and set(frame) <= set(A)
    by = {}
    for i in frame: by.setdefault(hop(i), []).append(i)
    quota = {h: N_PAIRS * len(v) / len(frame) for h, v in by.items()}
    n_h = {h: int(q) for h, q in quota.items()}
    for h in sorted(quota, key=lambda h: (-(quota[h] - n_h[h]), h))[: N_PAIRS - sum(n_h.values())]: n_h[h] += 1
    rng = random.Random(SEED)
    chosen = [i for h in sorted(by) for i in rng.sample(sorted(by[h]), n_h[h])]
    random.Random(SEED + 1).shuffle(chosen)
    lists = {k: ids(p) for k, p in OVERLAP.items()}
    (OUT / "runtime").mkdir(parents=True, exist_ok=True); (OUT / "scoring").mkdir(exist_ok=True)
    (OUT / "runtime/empty.jsonl").write_text("")
    man = []
    with (OUT / "runtime/musique_answerable.jsonl").open("w") as fa, (OUT / "runtime/musique_unanswerable.jsonl").open("w") as fu, \
         (OUT / "scoring/musique_full_answerable.jsonl").open("w") as sa, (OUT / "scoring/musique_full_unanswerable.jsonl").open("w") as su:
        for k, i in enumerate(chosen, 1):
            a, u = A[i], U[i]
            fa.write(json.dumps(runtime(a), ensure_ascii=False) + "\n"); fu.write(json.dumps(runtime(u), ensure_ascii=False) + "\n")
            sa.write(json.dumps(a, ensure_ascii=False) + "\n"); su.write(json.dumps(u, ensure_ascii=False) + "\n")
            supp_a = {(p["title"], p["paragraph_text"]) for p in a["paragraphs"] if p["is_supporting"]}
            h = hop(i); pi = n_h[h] / len(by[h])
            man.append({"order": k, "pair_id": i, "hop_stratum": h, "stratum_frame_N": len(by[h]), "stratum_sample_n": n_h[h],
                        "inclusion_prob": round(pi, 6), "weight": round(1 / pi, 6),
                        "n_paragraphs_A": len(a["paragraphs"]), "n_paragraphs_U": len(u["paragraphs"]),
                        "supporting_paragraphs_A": len(supp_a), "supporting_missing_in_U": len(supp_a - ptext(u)),
                        "U_paragraphs_not_in_A": len(ptext(u) - ptext(a)),
                        "answer_string_in_U_context": int(any(a["answer"].lower() in p["paragraph_text"].lower() for p in u["paragraphs"])),
                        "official_A_sha256": sha_text(json.dumps(a, sort_keys=True, ensure_ascii=False)),
                        "official_U_sha256": sha_text(json.dumps(u, sort_keys=True, ensure_ascii=False)),
                        "same_question_as_MuSiQue_Ans_dev": 1, "context_equals_MuSiQue_Ans_dev": int(ptext(a) == ptext(loc[i])),
                        **{f"in_{k_}": int(i in s) for k_, s in lists.items()}})
    with (OUT / "sample_manifest.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(man[0])); w.writeheader(); w.writerows(man)
    summ = {"source": {"file": "musique_full_v1.0_dev.jsonl", "sha256": SRC_SHA, "mirrors": ["huggingface.co/datasets/voidful/MuSiQue", "huggingface.co/datasets/bdsaglam/musique"],
                       "official_release": "github.com/StonyBrookNLP/musique (Google Drive musique_v1.0.zip; unreachable from this server)"},
            "frame": {"file": str(FRAME.relative_to(ROOT)), "pairs": len(frame), "by_hop": {h: len(v) for h, v in sorted(by.items())}},
            "sample": {"pairs": len(chosen), "instances": 2 * len(chosen), "by_hop": dict(sorted(n_h.items())), "seed": SEED},
            "overlap_counts": {k: sum(r[f"in_{k}"] for r in man) for k in lists},
            "properties": {k: sum(r[k] for r in man) for k in ("answer_string_in_U_context", "context_equals_MuSiQue_Ans_dev")},
            "supporting_missing_in_U": dict(Counter(r["supporting_missing_in_U"] for r in man))}
    (OUT / "sample_summary.json").write_text(json.dumps(summ, indent=1))
    files = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name != "SAMPLE_HASHES.sha256")
    (OUT / "SAMPLE_HASHES.sha256").write_text("".join(f"{sha(p)}  {p.relative_to(OUT)}\n" for p in files))
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
