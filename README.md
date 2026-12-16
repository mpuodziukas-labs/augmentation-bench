# augmentation-bench

Shows: a deterministic, offline harness (no model, no network) that compares RAG, CAG and KAG on one synthetic corpus. Its results are byte-identical across runs, and its gate turns RED on planted defects.

<!-- if-then:begin sha=2a6446fd -->
Turns the benchmark gate RED when a retrieval strategy loses groundedness or provenance.

| if | then | expect |
|---|---|---|
| you want to see a planted defect (KAG answers carry no path) turn the gate RED | run `bash scripts/planted-demo.sh` | exit 1, last lines below |

```text
| Path provenance on answers | n/a | n/a | 0.0 |
| Gold-source recall in top-k | 0.4633 | n/a | n/a |
GATE: RED
  BREACH strategies.kag.grounded: measured 0.0 below floor 0.95
  BREACH strategies.kag.provenance: measured 0.0 below floor 0.95
```

| caught | limit |
|---|---|
| 2 breaches: strategies.kag.grounded 0.0 below floor 0.95; strategies.kag.provenance 0.0 below floor 0.95 | One synthetic corpus and one question grammar with no language model, so scores reflect each strategy structure, not a production system. |

Exit 1 here is the gate holding this repo's own planted cases. It does not grade any other result.
<!-- if-then:end -->

Requirements: Python 3, pytest.

[![CI](https://github.com/mpuodziukas-labs/augmentation-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/mpuodziukas-labs/augmentation-bench/actions/workflows/ci.yml)

Result: `python3 -m pytest -q` prints `25 passed`.

Quickstart: `bash scripts/verify.sh` prints `GREEN` (details: [Run it in 60s](#verify-in-60s)).

## Honesty Statement

The corpus is synthetic and seeded, and no model is called, so every number comes from deterministic code. The table shows how the three strategies behave on one shared question grammar and fact grammar. It does not show how any of them performs on a production system or on real documents. See Limitations.

## Quickstart

```sh
make test
```

## What it compares

- **RAG** (`rag.py`): BM25 top-k retrieval, then an extractive answerer that may only use the retrieved documents. One retrieval pass.
- **CAG** (`cag.py`): the whole corpus is preloaded as a prefix keyed by sha256 (a stand-in for a KV cache). Answers come from that prefix, and an exact-match answer cache sits on top. Reports cache hit rate and prefix reuse.
- **KAG** (`kag.py`): subject-relation-object triples in an in-memory graph; multi-hop questions are answered by path traversal, and every answer carries its path as provenance.
- **Harness** (`harness.py`): one task / solver / scorer interface over all three. Writes `results.json` and a sha256 receipt (`results.sha256`).
- **Corpus** (`gen_corpus.py`): seeded synthetic org (people, teams, projects, cities, noise documents) with questions labeled single-hop or multi-hop (two or three hops). It also has gold answers and gold source ids, plus a corpus-update scenario for freshness.

## Results (synthetic corpus, seed 7)

The corpus has 181 documents (888 whitespace tokens) and 112 questions. The scored workload is the question set plus a repeat of every third question, 150 items: 56 single-hop, 67 multi-hop, 27 unanswerable.

<!-- results:start -->
| Metric (synthetic corpus) | RAG | CAG | KAG |
|---|---|---|---|
| Exact match, single-hop | 1.0 | 1.0 | 1.0 |
| Exact match, multi-hop | 0.0 | 1.0 | 1.0 |
| Groundedness | 1.0 | 1.0 | 1.0 |
| Context tokens per question (mean) | 15.1733 | 798.1867 | 7.1867 |
| Refusal on unanswerable | 1.0 | 1.0 | 1.0 |
| Freshness after corpus update | 1.0 | 1.0 | 1.0 |
| Cache hit rate | n/a | 0.2533 | n/a |
| Prefix reuse rate | n/a | 0.9911 | n/a |
| Path provenance on answers | n/a | n/a | 1.0 |
| Gold-source recall in top-k | 0.4633 | n/a | n/a |
<!-- results:end -->

Groundedness means the answer's source ids are a non-empty subset of the gold ids. Context tokens are whitespace tokens of the text each strategy consulted. A CAG answer-cache hit consults nothing, a miss reads the whole prefix (1069 tokens including id tags).

## Limitations

All three strategies share one small question grammar and one fact grammar (`common.py`), so there is no language model anywhere. Accuracy here is therefore a property of each strategy's structure, not of any production system. What the table does measure honestly:

- RAG multi-hop is zero because a single retrieval pass finds the first-hop document (the question names the entity) but not the later hops. Their text shares no terms with the question. Gold-source recall in the top-k shows the same gap.
- CAG gets the multi-hop answers right because it reads everything. It pays for it in context: its mean context per question is far above RAG and KAG. The answer cache only amortizes that cost when questions repeat (here, the cache hit rate shown above).
- KAG reaches the same accuracy as CAG with the smallest context and a verifiable path on every answer. This holds only because the corpus is clean enough to extract triples without error.
- Refusal, groundedness and freshness are at the ceiling for all three. They are kept as regression guards, not as differentiators.

## When to choose which

- **Choose RAG** when questions are answered by one document and the corpus is too large to preload. In this run it uses small context and is exact on single-hop, but fails on every multi-hop question.
- **Choose CAG** when the corpus is small and stable, questions repeat, and you want multi-hop answers without building structure. It is the most expensive per miss in context, and its cache key must change when the corpus changes (the freshness metric guards this).
- **Choose KAG** when questions chain across entities and you need auditable provenance. It has the lowest context and full multi-hop accuracy here, at the cost of extracting and maintaining a graph.

## Run it in 60s

```
python3 -m pip install --require-hashes -r requirements-dev.txt
python3 -m pytest -q
bash scripts/verify.sh              # gate + two byte-identical runs + committed receipt
bash scripts/verify.sh --selftest   # planted defects must each turn RED, clean control GREEN
shellcheck scripts/verify.sh
```

`thresholds.json` holds floors set just below the measured run; the gate (`python3 harness.py --gate`) exits 1 on any breach, any missing metric, or a failed scorer probe. The selftest plants these defects in a temporary copy: KAG path dropped, CAG stale cache key, RAG off-by-one top-k, groundedness check disabled. Each must be RED on the metric that should catch it.

To regenerate the table and receipt after an intentional change: `python3 harness.py --gate`, then paste the output of `python3 harness.py --table` between the results markers above.

## License

MIT
