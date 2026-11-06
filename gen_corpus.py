"""Seeded synthetic org corpus with labeled questions. Stdlib only, no randomness
from the platform: a tiny LCG makes output identical across Python versions."""
import json
import sys

M64 = (1 << 64) - 1
SYL = ["ba", "ke", "di", "mo", "lu", "ra", "ne", "sa", "vo", "ti", "gu", "pe",
       "fa", "jo", "ku", "mi", "no", "ze", "wa", "yo"]
NOISE = ["{p} attended the annual offsite.", "{p} joined the monthly planning call.",
         "{p} updated the shared onboarding notes."]
ROOTS = 3


class Rng:
    def __init__(self, seed):
        self.s = (seed * 6364136223846793005 + 1442695040888963407) & M64

    def next(self):
        self.s = (self.s * 6364136223846793005 + 1442695040888963407) & M64
        return self.s >> 33

    def below(self, n):
        return self.next() % n

    def choice(self, seq):
        return seq[self.below(len(seq))]

    def shuffle(self, lst):
        for i in range(len(lst) - 1, 0, -1):
            j = self.below(i + 1)
            lst[i], lst[j] = lst[j], lst[i]

    def sample(self, seq, k):
        c = list(seq)
        self.shuffle(c)
        return c[:k]


def generate(seed=7, n_people=60, n_teams=12, n_cities=8, n_noise=40):
    rng = Rng(seed)
    used = set()

    def name():
        while True:
            n = "".join(rng.choice(SYL) for _ in range(3)).capitalize()
            if n not in used:
                used.add(n)
                return n

    people = [name() for _ in range(n_people)]
    teams = [name() for _ in range(n_teams)]
    projects = [name() for _ in range(n_teams)]
    cities = [name() for _ in range(n_cities)]
    unknown = [name() for _ in range(20)]

    team_of = {p: rng.choice(teams) for p in people}
    mgr_of = {people[i]: people[rng.below(i)] for i in range(ROOTS, n_people)}
    proj_of = dict(zip(teams, projects))
    city_of = {j: rng.choice(cities) for j in projects}

    texts = [(p, "works_in", "%s works in team %s." % (p, team_of[p])) for p in people]
    texts += [(p, "reports_to", "%s reports to %s." % (p, m)) for p, m in mgr_of.items()]
    texts += [(t, "owns", "Team %s owns project %s." % (t, proj_of[t])) for t in teams]
    texts += [(j, "based_in", "Project %s is based in %s." % (j, city_of[j])) for j in projects]
    texts += [(None, None, rng.choice(NOISE).format(p=rng.choice(people))) for _ in range(n_noise)]
    rng.shuffle(texts)
    docs, edge = [], {}
    for i, (s, r, t) in enumerate(texts):
        did = "d%04d" % (i + 1)
        docs.append({"id": did, "text": t})
        if r:
            edge[(s, r)] = did

    graph = {}
    for p in people:
        graph[(p, "works_in")] = team_of[p]
    for p, m in mgr_of.items():
        graph[(p, "reports_to")] = m
    for t in teams:
        graph[(t, "owns")] = proj_of[t]
    for j in projects:
        graph[(j, "based_in")] = city_of[j]

    def q(text, ent, rels):
        cur, src = ent, []
        for r in rels:
            if (cur, r) not in graph:
                return {"text": text, "hops": len(rels), "kind": "unanswerable",
                        "gold_answer": None, "gold_sources": []}
            src.append(edge[(cur, r)])
            cur = graph[(cur, r)]
        return {"text": text, "hops": len(rels), "kind": "single" if len(rels) == 1 else "multi",
                "gold_answer": cur, "gold_sources": src}

    T = {
        ("works_in",): "Which team does %s work in?",
        ("reports_to",): "Who does %s report to?",
        ("owns",): "Which project does team %s own?",
        ("based_in",): "In which city is project %s based?",
        ("reports_to", "reports_to"): "Who does the manager of %s report to?",
        ("works_in", "owns"): "Which project does the team of %s own?",
        ("owns", "based_in"): "In which city is the project owned by team %s based?",
        ("reports_to", "works_in"): "Which team does the manager of %s work in?",
        ("works_in", "owns", "based_in"): "In which city is the project owned by the team of %s based?",
        ("reports_to", "works_in", "owns"): "Which project does the team of the manager of %s own?",
    }
    starts = {"works_in": people, "reports_to": people, "owns": teams, "based_in": projects}

    def answerable(rels, ent):
        cur = ent
        for r in rels:
            if (cur, r) not in graph:
                return False
            cur = graph[(cur, r)]
        return True

    qs = []
    for rels, tpl in T.items():
        want = 10 if len(rels) != 2 else 8
        pool = [e for e in starts[rels[0]] if answerable(rels, e)]
        for e in rng.sample(pool, want):
            qs.append(q(tpl % e, e, rels))
    roots = people[:ROOTS]
    miss = [q(T[("reports_to",)] % r, r, ["reports_to"]) for r in roots]
    miss += [q(T[("reports_to", "reports_to")] % r, r, ["reports_to", "reports_to"]) for r in roots]
    near = [p for p, m in mgr_of.items() if m in roots]
    miss += [q(T[("reports_to", "reports_to")] % p, p, ["reports_to", "reports_to"])
             for p in rng.sample(near, 4)]
    keys = list(T)
    for i in range(20 - len(miss)):
        rels = keys[i % len(keys)]
        qs.append({"text": T[rels] % unknown[i], "hops": len(rels), "kind": "unanswerable",
                   "gold_answer": None, "gold_sources": []})
    qs += miss
    rng.shuffle(qs)
    for i, x in enumerate(qs):
        x["id"] = "q%03d" % (i + 1)

    movers = rng.sample(people, 10)
    up_docs = [dict(d) for d in docs]
    idx = {d["id"]: k for k, d in enumerate(docs)}
    fresh = []
    for i, p in enumerate(movers):
        new = rng.choice([t for t in teams if t != team_of[p]])
        did = edge[(p, "works_in")]
        up_docs[idx[did]]["text"] = "%s works in team %s." % (p, new)
        fresh.append({"id": "u%03d" % (i + 1), "text": T[("works_in",)] % p, "hops": 1, "kind": "single",
                      "gold_answer": new, "gold_sources": [did]})
    return {"seed": seed, "docs": docs, "questions": qs, "update": {"docs": up_docs, "questions": fresh}}


if __name__ == "__main__":
    out = json.dumps(generate(int(sys.argv[1]) if len(sys.argv) > 1 else 7), indent=1, sort_keys=True)
    print(out)
