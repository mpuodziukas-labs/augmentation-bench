import common
from cag import CagSolver
from conftest import DOCS, Q_CITY, Q_TEAM, Q_UNKNOWN
from kag import KagSolver
from rag import RagSolver


def test_parse_fact_and_question():
    assert common.parse_fact("Bela reports to Aldor.") == ("Bela", "reports_to", "Aldor")
    assert common.parse_fact("Corin attended the annual offsite.") is None
    assert common.parse_question(Q_CITY) == ("Aldor", ["works_in", "owns", "based_in"])
    assert common.parse_question("What is the weather?") is None


def test_rag_single_hop_grounded():
    s = RagSolver(k=3)
    s.load(DOCS)
    a = s.answer(Q_TEAM)
    assert a.answer == "Quenta" and a.sources == ["d1"]
    assert len(a.retrieved) == 3 and a.context_tokens > 0


def test_rag_returns_exactly_k():
    for k in (1, 2, 4):
        s = RagSolver(k=k)
        s.load(DOCS)
        assert len(s.answer(Q_TEAM).retrieved) == k


def test_rag_single_pass_cannot_chain_with_k1():
    s = RagSolver(k=1)
    s.load(DOCS)
    assert s.answer(Q_CITY).answer is None


def test_rag_refuses_unknown_entity():
    s = RagSolver(k=3)
    s.load(DOCS)
    a = s.answer(Q_UNKNOWN)
    assert a.answer is None and a.sources == []


def test_kag_multi_hop_with_path():
    s = KagSolver()
    s.load(DOCS)
    a = s.answer(Q_CITY)
    assert a.answer == "Malvora"
    assert a.sources == ["d1", "d3", "d4"]
    assert [p["r"] for p in a.path] == ["works_in", "owns", "based_in"]
    assert a.path[0] == {"s": "Aldor", "r": "works_in", "o": "Quenta", "doc": "d1"}


def test_kag_refuses_missing_edge():
    s = KagSolver()
    s.load(DOCS)
    assert s.answer(Q_UNKNOWN).answer is None
    assert s.answer("Who does Aldor report to?").answer is None


def test_cag_exact_match_cache_and_prefix_reuse():
    s = CagSolver()
    s.load(DOCS)
    a1 = s.answer(Q_CITY)
    a2 = s.answer(Q_CITY)
    a3 = s.answer(Q_TEAM)
    assert a1.answer == a2.answer == "Malvora" and a3.answer == "Quenta"
    assert not a1.cache_hit and a2.cache_hit and a2.context_tokens == 0
    assert a1.context_tokens == sum(common.count_tokens("[%s] %s" % (d["id"], d["text"])) for d in DOCS)
    st = s.stats()
    assert st["queries"] == 3 and st["cache_hits"] == 1
    assert st["prefix_builds"] == 1 and st["prefix_reuses"] == 1
    assert len(s.prefix_key) == 64


def test_cag_key_changes_with_corpus_and_serves_fresh_answers():
    s = CagSolver()
    s.load(DOCS)
    k1 = s.prefix_key
    assert s.answer(Q_TEAM).answer == "Quenta"
    new = [dict(d) for d in DOCS]
    new[0]["text"] = "Aldor works in team Zeta."
    s.load(new)
    assert s.prefix_key != k1
    assert s.answer(Q_TEAM).answer == "Zeta"
    s.load(DOCS)
    assert s.prefix_key == k1
