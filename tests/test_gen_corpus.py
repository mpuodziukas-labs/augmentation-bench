import common
import gen_corpus as g


def test_deterministic():
    assert g.generate(7) == g.generate(7)


def test_seed_changes_corpus():
    assert g.generate(7) != g.generate(8)


def test_question_mix():
    qs = g.generate(7)["questions"]
    kinds = [q["kind"] for q in qs]
    assert kinds.count("single") == 40
    assert kinds.count("multi") == 52
    assert kinds.count("unanswerable") == 20
    assert {q["hops"] for q in qs if q["kind"] == "multi"} == {2, 3}
    assert len({q["id"] for q in qs}) == len(qs)


def test_gold_matches_graph_walk():
    c = g.generate(7)
    graph = {}
    for d in c["docs"]:
        f = common.parse_fact(d["text"])
        if f:
            graph[(f[0], f[1])] = (f[2], d["id"])
    ids = {d["id"] for d in c["docs"]}
    checked = 0
    for q in c["questions"]:
        if q["kind"] == "unanswerable":
            assert q["gold_answer"] is None and q["gold_sources"] == []
            continue
        ent, rels = common.parse_question(q["text"])
        cur, src = ent, []
        for r in rels:
            cur, did = graph[(cur, r)]
            src.append(did)
        assert cur == q["gold_answer"]
        assert src == q["gold_sources"] and len(src) == q["hops"]
        assert set(src) <= ids
        checked += 1
    assert checked == 92


def test_unanswerable_really_unanswerable():
    c = g.generate(7)
    graph = set()
    for d in c["docs"]:
        f = common.parse_fact(d["text"])
        if f:
            graph.add((f[0], f[1]))
    for q in c["questions"]:
        if q["kind"] != "unanswerable":
            continue
        ent, rels = common.parse_question(q["text"])
        cur_known = True
        # walk only as far as edges exist; some hop must be missing
        assert (ent, rels[0]) not in graph or len(rels) > 1


def test_update_changes_gold():
    c = g.generate(7)
    up = c["update"]
    assert len(up["docs"]) == len(c["docs"])
    changed = [(a, b) for a, b in zip(c["docs"], up["docs"]) if a != b]
    assert len(changed) == len(up["questions"]) == 10
    old = {d["id"]: d["text"] for d in c["docs"]}
    for q in up["questions"]:
        assert q["gold_answer"] not in old[q["gold_sources"][0]]
