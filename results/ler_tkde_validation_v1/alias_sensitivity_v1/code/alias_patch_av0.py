"""av0_rescore.Gold alias extension (same logic as alias_patch.py)."""

def install_av0():
    import os, json, threading, av0_rescore
    path = os.environ.get("ALIAS_REFS")
    if not path: return {"installed": False}
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(path, encoding="utf-8")).items()}
    log_path, step = os.environ.get("CHANGE_LOG"), os.environ.get("STEP", "")
    lock, seen = threading.Lock(), set()
    G = av0_rescore.Gold; oi, osc = G.__init__, G.score
    def __init__(self, files):
        oi(self, files); self._orig_refs = {}
        for (ds, qid), refs in self.refs.items():
            if ds == "2wiki" and qid in extra:
                self._orig_refs[(ds, qid)] = list(refs)
                for a in extra[qid]:
                    if a not in refs: refs.append(a)
    def score(self, k, pred, scorer):
        new = osc(self, k, pred, scorer)
        if log_path and k in getattr(self, "_orig_refs", {}):
            saved = self.refs[k]; self.refs[k] = self._orig_refs[k]
            try: old = osc(self, k, pred, scorer)
            finally: self.refs[k] = saved
            if old != new:
                key = (step, k, str(pred), scorer)
                with lock:
                    if key not in seen:
                        seen.add(key)
                        with open(log_path, "a", encoding="utf-8") as f:
                            f.write(json.dumps({"step": step, "dataset": k[0], "example_id": k[1], "prediction": str(pred), "scorer": scorer,
                                                "old_em": old[0], "old_f1": old[1], "new_em": new[0], "new_f1": new[1]}) + "\n")
        return new
    G.__init__, G.score = __init__, score
    return {"installed": True, "extra_keys": len(extra)}
