"""Post hoc 2WikiMultihopQA alias sensitivity: reference-set patch for score_v2.GoldV2 (CPU only).

install() is called in a fresh scoring subprocess before the archived scoring script runs. It changes nothing unless
ALIAS_REFS names a JSON file {2wiki _id: [extra reference strings]} built from the official id_aliases.json
(aliases + demonyms of the record's answer_id). Then, for every GoldV2 built from any file, 2wiki reference lists
become [original answer] + the extra strings. HotpotQA and MuSiQue are untouched. Scoring functions (normalisers,
F1, max over references, NOT_FOUND = 0) are not changed.

If CHANGE_LOG is set, every GoldV2.score call whose (EM, F1) differs between the original and the extended reference
list is appended to that JSONL file with the STEP label, so changed predictions can be listed with old and new
scores. Predictions are never modified.
"""
from __future__ import annotations
import json, os, threading


def install() -> dict:
    import score_v2
    path = os.environ.get("ALIAS_REFS")
    info = {"alias_refs": path, "installed": False}
    if not path:
        return info
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(path, encoding="utf-8")).items()}
    log_path, step = os.environ.get("CHANGE_LOG"), os.environ.get("STEP", "")
    lock, seen = threading.Lock(), set()
    orig_init, orig_score = score_v2.GoldV2.__init__, score_v2.GoldV2.score

    def __init__(self, files):
        orig_init(self, files)
        self._orig_refs = {}
        for (ds, qid), refs in self.refs.items():
            if ds == "2wiki" and qid in extra:
                self._orig_refs[(ds, qid)] = list(refs)
                for a in extra[qid]:
                    if a not in refs:
                        refs.append(a)

    def score(self, k, pred, scorer="project"):
        new = orig_score(self, k, pred, scorer)
        if log_path and k in getattr(self, "_orig_refs", {}):
            saved = self.refs[k]; self.refs[k] = self._orig_refs[k]
            try: old = orig_score(self, k, pred, scorer)
            finally: self.refs[k] = saved
            if old != new:
                key = (step, k, str(pred), scorer)
                with lock:
                    if key not in seen:
                        seen.add(key)
                        with open(log_path, "a", encoding="utf-8") as f:
                            f.write(json.dumps({"step": step, "dataset": k[0], "example_id": k[1], "prediction": str(pred),
                                                "scorer": scorer, "old_em": old[0], "old_f1": old[1],
                                                "new_em": new[0], "new_f1": new[1]}) + "\n")
        return new

    score_v2.GoldV2.__init__, score_v2.GoldV2.score = __init__, score
    info.update(installed=True, extra_keys=len(extra))
    return info
