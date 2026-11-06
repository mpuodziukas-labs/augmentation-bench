"""CAG: the whole corpus is preloaded as one prefix keyed by sha256 (stand-in for a
KV cache); answers come from the prefix, with an exact-match answer cache on top."""
import dataclasses

from common import Answer, count_tokens, norm, parse_fact, parse_question, sha256_hex


class CagSolver:
    name = "cag"

    def __init__(self):
        self.prefixes = {}
        self.answer_cache = {}
        self.prefix_key = None
        self.used = set()
        self.queries = self.cache_hits = self.builds = self.reuses = self.lookups = 0

    def load(self, docs):
        text = "\n".join("[%s] %s" % (d["id"], d["text"]) for d in docs)
        key = sha256_hex(text)
        self.prefix_key = key
        if key not in self.prefixes:
            self.prefixes[key] = text
            self.builds += 1

    def read(self, prefix, question):
        parsed = parse_question(question)
        if not parsed:
            return None, []
        facts = {}
        for line in prefix.split("\n"):
            did, _, body = line.partition("] ")
            f = parse_fact(body)
            if f:
                facts[(f[0], f[1])] = (f[2], did[1:])
        cur, src = parsed[0], []
        for r in parsed[1]:
            if (cur, r) not in facts:
                return None, []
            cur, did = facts[(cur, r)]
            src.append(did)
        return cur, src

    def answer(self, question):
        self.queries += 1
        ck = (self.prefix_key, norm(question))
        if ck in self.answer_cache:
            self.cache_hits += 1
            return dataclasses.replace(self.answer_cache[ck], context_tokens=0, cache_hit=True)
        self.lookups += 1
        if self.prefix_key in self.used:
            self.reuses += 1
        self.used.add(self.prefix_key)
        prefix = self.prefixes[self.prefix_key]
        ans, src = self.read(prefix, question)
        a = Answer(ans, src, count_tokens(prefix))
        self.answer_cache[ck] = a
        return a

    def stats(self):
        return {"queries": self.queries, "cache_hits": self.cache_hits, "prefix_builds": self.builds,
                "prefix_reuses": self.reuses, "prefix_lookups": self.lookups,
                "prefix_tokens": count_tokens(self.prefixes[self.prefix_key])}
