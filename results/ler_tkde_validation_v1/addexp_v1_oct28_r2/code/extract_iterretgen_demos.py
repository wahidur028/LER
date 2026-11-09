"""Locate the nine Iter-RetGen demonstration questions (Shao et al. 2023, Tables 12/16/20) in the cached source splits and
render their own contexts with the project's dataset adapters, so a demonstration's {Knowledge} slot can be filled with
real paragraphs instead of the literal placeholder. CPU only; reads no evaluation question and no model."""
from __future__ import annotations

import dataclasses
import glob
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

import pyarrow as pa
import pyarrow.ipc as ipc

RECOVER = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RECOVER))
from cessa_phase1.evaluation.datasets import hotpotqa, musique, twowiki  # noqa: E402

CAMPAIGN = Path(__file__).resolve().parents[1]
OUT = CAMPAIGN / "work" / "iterretgen_demos" / "demo_records.json"
CACHE = Path.home() / ".cache" / "huggingface" / "datasets"

# Paper text of each demonstration (question, rationale, answer), transcribed from the supplied PDF.
DEMOS = {
    "hotpotqa": [
        ("What is the name of this American musician, singer, actor, comedian, and songwriter, who worked with Modern Records and born in December 5, 1932?",
         "Artists who worked with Modern Records include Etta James, Joe Houston, Little Richard, Ike and Tina Turner and John Lee Hooker in the 1950s and 1960s. Of these Little Richard, born in December 5, 1932, was an American musician, singer, actor, comedian, and songwriter.",
         "Little Richard"),
        ("Between Chinua Achebe and Rachel Carson, who had more diverse jobs?",
         "Chinua Achebe was a Nigerian novelist, poet, professor, and critic. Rachel Carson was an American marine biologist, author, and conservationist. So Chinua Achebe had 4 jobs, while Rachel Carson had 3 jobs. Chinua Achebe had more diverse jobs than Rachel Carson.",
         "Chinua Achebe"),
        ("Remember Me Ballin’ is a CD single by Indo G that features an American rapper born in what year?",
         "Remember Me Ballin’ is the CD single by Indo G featuring Gangsta Boo. Gangsta Boo is Lola Mitchell’s stage name, who was born in August 7, 1979, and is an American rapper.",
         "1979"),
    ],
    "2wiki": [
        ("Which film came out first, Blind Shaft or The Mask Of Fu Manchu?",
         "Blind Shaft is a 2003 film, while The Mask Of Fu Manchu opened in New York on December 2, 1932. 2003 comes after 1932. Therefore, The Mask Of Fu Manchu came out earlier than Blind Shaft.",
         "The Mask Of Fu Manchu"),
        ("When did John V , Prince Of Anhalt-Zerbst’s father die?",
         "John was the second son of Ernest I, Prince of Anhalt-Dessau. Ernest I, Prince of Anhalt-Dessau died on 12 June 1516.",
         "12 June 1516"),
        ("Which film has the director who was born later, El Extrano Viaje or Love In Pawn?",
         "The director of El Extrano Viaje is Fernando Fernan Gomez, who was born on 28 August 1921. The director of Love In Pawn is Charles Saunders, who was born on 8 April 1904. 28 August 1921 comes after 8 April 1904. Therefore, Fernando Fernan Gomez was born later than Charles Saunders.",
         "El Extrano Viaje"),
    ],
    "musique": [
        ("In which year did the publisher of In Cold Blood form?",
         "In Cold Blood was first published in book form by Random House. Random House was form in 2001.",
         "2001"),
        ("Who was in charge of the city where The Killing of a Sacred Deer was filmed?",
         "The Killing of a Sacred Deer was filmed in Cincinnati. The present Mayor of Cincinnati is John Cranley. Therefore, John Cranley is in charge of the city.",
         "John Cranley"),
        ("Where on the Avalon Peninsula is the city that Signal Hill overlooks?",
         "Signal Hill is a hill which overlooks the city of St. John’s. St. John’s is located on the eastern tip of the Avalon Peninsula.",
         "eastern tip"),
    ],
}
SOURCES = {"hotpotqa": "hotpotqa___hotpot_qa/distractor/**/*.arrow", "musique": "dgslibisey___mu_si_que/**/*.arrow",
           "2wiki": "parquet/default-*/**/*.arrow"}


def key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s.lower() if c.isalnum())


def read_table(path: str) -> pa.Table:
    with pa.memory_map(path) as src:
        try:
            return ipc.open_stream(src).read_all()
        except Exception:
            return ipc.open_file(src).read_all()


def docs_for(dataset: str, row: dict) -> list:
    if dataset == "hotpotqa":
        return hotpotqa._context_to_docs(row["context"])
    if dataset == "2wiki":
        return twowiki._context_to_docs(row["context"])
    return musique._paragraphs_to_docs(row["paragraphs"])[0]


def main() -> None:
    out = {"source": "Shao et al. 2023 (Iter-RetGen), Appendix B Tables 12/16/20", "datasets": {}}
    for ds, demos in DEMOS.items():
        want = {key(q): i for i, (q, _, _) in enumerate(demos)}
        found: dict[int, list] = {i: [] for i in range(len(demos))}
        for f in sorted(glob.glob(str(CACHE / SOURCES[ds]), recursive=True)):
            t = read_table(f)
            if "question" not in t.column_names:
                continue
            for r, q in enumerate(t.column("question").to_pylist()):
                i = want.get(key(q))
                if i is not None:
                    found[i].append((f, r, t.slice(r, 1).to_pylist()[0]))
        recs = []
        for i, (q, rationale, ans) in enumerate(demos):
            hits = found[i]
            if not hits:
                recs.append({"demo_index": i, "paper_question": q, "found": False})
                continue
            f, r, row = hits[0]
            docs = docs_for(ds, row)
            recs.append({
                "demo_index": i, "paper_question": q, "paper_rationale": rationale, "paper_answer": ans, "found": True,
                "n_matches": len(hits), "source_file": str(Path(f).relative_to(CACHE)), "source_row": r,
                "source_sha256": hashlib.sha256(Path(f).read_bytes()).hexdigest(),
                "source_id": row.get("id") or row.get("_id"), "source_question": row["question"],
                "source_answer": row.get("answer"),
                "passages": [dataclasses.asdict(d) for d in docs],
            })
        out["datasets"][ds] = recs
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for ds, recs in out["datasets"].items():
        for x in recs:
            print(ds, x["demo_index"], x["found"], x.get("n_matches"), x.get("source_file", "")[:40],
                  x.get("source_id"), len(x.get("passages", [])), repr(x.get("source_answer")))


if __name__ == "__main__":
    main()
