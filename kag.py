"""KAG: subject-relation-object triples in an in-memory graph; multi-hop by path
traversal. Every answer carries its path (each step names the source doc)."""
from common import Answer, count_tokens, parse_fact, parse_question


class KagSolver:
    name = "kag"

    def load(self, docs):
        self.text = {d["id"]: d["text"] for d in docs}
        self.graph = {}
        for d in docs:
            f = parse_fact(d["text"])
            if f:
                self.graph[(f[0], f[1])] = (f[2], d["id"])

    def answer(self, question):
        parsed = parse_question(question)
        if not parsed:
            return Answer(None, [], 0, path=[])
        cur, path = parsed[0], []
        for r in parsed[1]:
            edge = self.graph.get((cur, r))
            if edge is None:
                return Answer(None, [], 0, path=[])
            step = {"s": cur, "r": r, "o": edge[0], "doc": edge[1]}
            path.append(step)
            cur = edge[0]
        ctx = sum(count_tokens(self.text[p["doc"]]) for p in path)
        return Answer(cur, [p["doc"] for p in path], ctx, path=path)
