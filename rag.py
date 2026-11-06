"""RAG: BM25 top-k retrieval, then an extractive answerer over the retrieved docs only."""
import math
import re
from collections import Counter

from common import Answer, count_tokens, parse_fact, parse_question

K1, B = 1.5, 0.75


def toks(text):
    return re.findall(r"\w+", text.lower())


class RagSolver:
    name = "rag"

    def __init__(self, k=3):
        self.k = k

    def load(self, docs):
        self.docs = docs
        self.tf = [Counter(toks(d["text"])) for d in docs]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / len(docs)
        df = Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def score(self, query, i):
        s = 0.0
        for w in toks(query):
            f = self.tf[i].get(w, 0)
            if f:
                s += self.idf[w] * f * (K1 + 1) / (f + K1 * (1 - B + B * self.len[i] / self.avg))
        return s

    def retrieve(self, query):
        ranked = sorted(range(len(self.docs)), key=lambda i: (-self.score(query, i), i))
        return [self.docs[i] for i in ranked[: self.k]]

    def answer(self, question):
        got = self.retrieve(question)
        ctx = sum(count_tokens(d["text"]) for d in got)
        ids = [d["id"] for d in got]
        parsed = parse_question(question)
        refuse = Answer(None, [], ctx, retrieved=ids)
        if not parsed:
            return refuse
        facts = {}
        for d in got:
            f = parse_fact(d["text"])
            if f:
                facts[(f[0], f[1])] = (f[2], d["id"])
        cur, src = parsed[0], []
        for r in parsed[1]:
            if (cur, r) not in facts:
                return refuse
            cur, did = facts[(cur, r)]
            src.append(did)
        return Answer(cur, src, ctx, retrieved=ids)
