"""A stand-in for the Ollama HTTP API, for CPU functional tests of the LER-v2 runners (never for results).

Answers deterministically by prompt type so every code path is exercised: grounded-reader prompts get a
"Support: ... / Answer: <a title from the evidence>" reply (every third prompt, by hash, abstains to exercise
the retry and NOT_FOUND paths); backbone (AnswerAgent) prompts get the first candidate span or NOT_FOUND;
IRCoT prompts get one reasoning sentence, then "So the answer is ..."; the router gets "C"; the judge gets a
parseable verdict. Search-o1 reasoning prompts search "query A", repeat it (refused), search "query B",
then box an answer; its Reason-in-Documents prompts get a **Final Information** line. THOR prompts get its JSON
shapes (schema, a two-step plan, a refined subquestion, an HPC answer that cites the first fact or reports
not found by hash, a final answer); its core entity never appears in the evidence, so retries, replans and the
call budget are exercised. options.stop cuts the reply and
drops the stop string, as Ollama does. /api/tags reports the pinned digests so the runners' digest check passes.

    python tkde_validation/mock_ollama.py --port 11500
"""
from __future__ import annotations
import argparse, hashlib, json, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DIGESTS = {"gemma4:latest": "c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb",
           "qwen3:30b": "ad815644918f0eaab341c12b67837cc6dd4562342cdaf118f83d5d554cb37226"}


def reply(prompt: str) -> str:
    h = int(hashlib.sha256(prompt.encode()).hexdigest()[:8], 16)
    if "You are tasked with reading and analyzing web pages" in prompt:            # Search-o1 Reason-in-Documents
        t = re.search(r'"title": "([^"]*)"', prompt)
        return f"Analysis.\n**Final Information**\n\n{t.group(1) if t else 'nothing'} is relevant."
    if "QUESTION SCHEMA ANALYZER" in prompt:                                        # THOR schema
        return json.dumps({"question_type": "fact", "answer_form": "entity_name", "focus": "person",
                           "entities": [{"name": "Mockentity", "type": "person", "role": "subject"}],
                           "constraints": [], "notes": "two hops"})
    if '"subquestions": array of' in prompt:                                        # THOR plan (fenced, as Gemma)
        return "```json\n" + json.dumps({"subquestions": [
            {"subquestion": "Who is Mockentity?", "core_entity": "Mockentity", "expected_answer_type": "person"},
            {"subquestion": "Where was that person born?", "core_entity": "", "expected_answer_type": "unknown"}]}, indent=2) + "\n```"
    if "Refine NEXT_SUBQUESTION" in prompt:                                         # THOR refine
        return '```json\n{"subquestion": "Where was that person born?"}\n```'
    if "You are HPC in a multi-hop QA system" in prompt:                            # THOR HPC answer
        m = re.search(r"^\[(\d+)\] Title: (.+)$", prompt, flags=re.M)
        if not m or not h % 3: return '{"found": false, "selected_fact_indices": [], "answer": null, "reasoning": "none"}'
        sel = [[int(m.group(1))]] if h % 4 == 1 else [int(m.group(1))]           # sometimes nested, as Gemma did
        return json.dumps({"found": True, "selected_fact_indices": sel, "answer": m.group(2).strip(),
                           "reasoning": f"Fact [{m.group(1)}] names {m.group(2).strip()}."})
    if "You must produce a FINAL ANSWER" in prompt:                                 # THOR integrate
        return '{"answer": "Paris", "reasoning": "mock"}'
    if "To perform a search: write <|begin_search_query|>" in prompt:              # Search-o1 reasoning
        n = prompt.count("<|begin_search_result|>") - 1                             # the instruction names the tag once
        if n < 3:                                                                   # query A, A again (repeated), B
            return f"Step {n}.\n<|begin_search_query|>query {'A' if n < 2 else 'B'}<|end_search_query|> trailing text"
        return "Enough evidence. The answer is \\boxed{Paris}."
    if "Classify how much retrieval" in prompt:
        return "ABC"[h % 3]
    if "Write ONE next sentence of reasoning" in prompt:
        return "So the answer is Paris." if "(nothing yet)" not in prompt else "The passages name a city."
    if "You are auditing a question answering system" in prompt:
        return "CORRECT: yes\nSUPPORTED: partly\nWHY: mock verdict"
    if "Candidate answer spans:" in prompt:
        m = re.search(r"Candidate answer spans:\s*\n\s*1\.\s*(.+)", prompt)
        return m.group(1).strip() if (m and h % 3) else "NOT_FOUND"
    if "Reply with exactly yes or no" in prompt:
        return "yes" if h % 2 else "no"
    titles = re.findall(r"^\[\d+\]\s*(.+)$", prompt, flags=re.M)
    if titles and h % 3:
        t = titles[0].split(":")[0].strip()
        return f"Support: {t}\nAnswer: {t}"
    return "Support:\nAnswer: NOT_FOUND"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, obj):
        b = json.dumps(obj).encode(); self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/api/tags"):
            self._send({"models": [{"name": n, "digest": d} for n, d in DIGESTS.items()]})
        else: self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path.startswith("/api/chat"):
            prompt = "\n".join(m.get("content", "") for m in body.get("messages", []))
            text = reply(prompt)
            for s in (body.get("options") or {}).get("stop") or []:                # like Ollama: cut, drop the stop
                if s in text: text = text.split(s, 1)[0]
            self._send({"message": {"role": "assistant", "content": text}, "done_reason": "stop",
                        "prompt_eval_count": len(prompt) // 4, "eval_count": max(1, len(text) // 4),
                        "total_duration": 1_000_000, "load_duration": 0, "prompt_eval_duration": 500_000,
                        "eval_duration": 500_000})
        elif self.path.startswith("/api/generate"):
            text = reply(body.get("prompt", ""))
            self._send({"response": text, "done": True, "done_reason": "stop"})
        else: self.send_error(404)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=11500)
    ThreadingHTTPServer(("127.0.0.1", ap.parse_args().port), H).serve_forever()
