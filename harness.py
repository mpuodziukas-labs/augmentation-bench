"""One task/solver/scorer interface over RAG, CAG and KAG.

task   = a question dict from gen_corpus (text, kind, hops, gold_answer, gold_sources)
solver = object with load(docs) and answer(text) -> common.Answer
scorer = exact_match, groundedness_ok, refusal
Writes results.json and a sha256 receipt; the gate exits 1 on any breach.
"""
import argparse
import json
import os
import sys

from cag import CagSolver
from common import norm, sha256_hex
from gen_corpus import generate
from kag import KagSolver
from rag import RagSolver

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 7
RAG_K = 3


def exact_match(answer, gold):
    return answer is not None and gold is not None and norm(answer) == norm(gold)


def groundedness_ok(sources, gold_sources):
    return bool(sources) and set(sources) <= set(gold_sources)


def scorer_probe():
    """The scorer must call a fabricated source ungrounded and a real one grounded."""
    return (groundedness_ok(["d_bogus"], ["d0001"]) is False
            and groundedness_ok([], ["d0001"]) is False
            and groundedness_ok(["d0001"], ["d0001", "d0002"]) is True)


def make_solver(name):
    return {"rag": lambda: RagSolver(k=RAG_K), "cag": CagSolver, "kag": KagSolver}[name]()


def workload(questions):
    return questions + questions[::3]


def r4(x):
    return round(x, 4)


def ratio(a, b):
    return r4(a / b) if b else 0.0


def run_strategy(name, corpus):
    solver = make_solver(name)
    solver.load(corpus["docs"])
    hit = {"single": [0, 0], "multi": [0, 0]}
    answered = grounded = refused = n_unans = tokens = prov = n_items = 0
    recall_hit = recall_all = topk_ok = 0
    for q in workload(corpus["questions"]):
        a = solver.answer(q["text"])
        n_items += 1
        tokens += a.context_tokens
        if q["kind"] == "unanswerable":
            n_unans += 1
            refused += a.answer is None
            continue
        hit[q["kind"]][1] += 1
        hit[q["kind"]][0] += exact_match(a.answer, q["gold_answer"])
        if a.answer is not None:
            answered += 1
            grounded += groundedness_ok(a.sources, q["gold_sources"])
            prov += a.path is not None and len(a.path) == q["hops"]
        if a.retrieved is not None:
            recall_all += len(q["gold_sources"])
            recall_hit += len(set(a.retrieved) & set(q["gold_sources"]))
    m = {"em_single": ratio(*hit["single"]), "em_multi": ratio(*hit["multi"]),
         "grounded": ratio(grounded, answered), "ctx_tokens_mean": r4(tokens / n_items),
         "refusal_unanswerable": ratio(refused, n_unans)}
    if name == "rag":
        m["k"] = RAG_K
        m["gold_recall"] = ratio(recall_hit, recall_all)
        m["topk_ok"] = 1.0 if all(len(solver.retrieve(q["text"])) == RAG_K
                                  for q in corpus["questions"]) else 0.0
    if name == "cag":
        st = solver.stats()
        m["cache_hit_rate"] = ratio(st["cache_hits"], st["queries"])
        m["prefix_reuse_rate"] = ratio(st["prefix_reuses"], st["prefix_lookups"])
        m["prefix_tokens"] = st["prefix_tokens"]
    if name == "kag":
        m["provenance"] = ratio(prov, answered)
    m["freshness"] = freshness(name, corpus)
    return m


def freshness(name, corpus):
    """Ask about facts, update the corpus in place, ask again: new gold must win."""
    solver = make_solver(name)
    solver.load(corpus["docs"])
    qs = corpus["update"]["questions"]
    for q in qs:
        solver.answer(q["text"])
    solver.load(corpus["update"]["docs"])
    ok = sum(exact_match(solver.answer(q["text"]).answer, q["gold_answer"]) for q in qs)
    return ratio(ok, len(qs))


def run_all():
    c = generate(SEED)
    qs = c["questions"]
    kinds = [q["kind"] for q in workload(qs)]
    return {
        "corpus": {"seed": SEED, "n_docs": len(c["docs"]), "n_questions": len(qs),
                   "corpus_tokens": sum(len(d["text"].split()) for d in c["docs"]),
                   "synthetic": True},
        "workload": {"n_items": len(kinds), "n_single": kinds.count("single"),
                     "n_multi": kinds.count("multi"), "n_unanswerable": kinds.count("unanswerable")},
        "scorer_probe": scorer_probe(),
        "strategies": {n: run_strategy(n, c) for n in ("rag", "cag", "kag")},
    }


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = prefix + k
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = v
    return out


def gate(results, thresholds):
    flat = flatten(results)
    breaches = []
    for key, floor in thresholds.get("floors", {}).items():
        v = flat.get(key)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v < floor:
            breaches.append("%s: measured %s below floor %s" % (key, v, floor))
    for key in thresholds.get("required_true", []):
        if flat.get(key) is not True:
            breaches.append("%s: must be true, got %s" % (key, flat.get(key)))
    if not thresholds.get("floors"):
        breaches.append("thresholds: no floors defined (empty gate)")
    return breaches


def table(results):
    s = results["strategies"]
    rows = [("Exact match, single-hop", "em_single"), ("Exact match, multi-hop", "em_multi"),
            ("Groundedness", "grounded"), ("Context tokens per question (mean)", "ctx_tokens_mean"),
            ("Refusal on unanswerable", "refusal_unanswerable"), ("Freshness after corpus update", "freshness")]
    lines = ["| Metric (synthetic corpus) | RAG | CAG | KAG |", "|---|---|---|---|"]
    for label, key in rows:
        lines.append("| %s | %s | %s | %s |" % ((label,) + tuple(s[n][key] for n in ("rag", "cag", "kag"))))
    lines.append("| Cache hit rate | n/a | %s | n/a |" % s["cag"]["cache_hit_rate"])
    lines.append("| Prefix reuse rate | n/a | %s | n/a |" % s["cag"]["prefix_reuse_rate"])
    lines.append("| Path provenance on answers | n/a | n/a | %s |" % s["kag"]["provenance"])
    lines.append("| Gold-source recall in top-k | %s | n/a | n/a |" % s["rag"]["gold_recall"])
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--thresholds", default=os.path.join(HERE, "thresholds.json"))
    args = ap.parse_args(argv)
    results = run_all()
    body = json.dumps(results, indent=2, sort_keys=True) + "\n"
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        f.write(body)
    with open(os.path.join(args.out, "results.sha256"), "w", encoding="utf-8") as f:
        f.write("%s  results.json\n" % sha256_hex(body))
    if args.table:
        print(table(results))
        return 0
    print(table(results))
    if args.gate:
        with open(args.thresholds, encoding="utf-8") as f:
            breaches = gate(results, json.load(f))
        if breaches:
            print("GATE: RED")
            for b in breaches:
                print("  BREACH " + b)
            return 1
        print("GATE: GREEN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
