# Spec

Goal: compare RAG, CAG and KAG on one synthetic corpus with a deterministic, offline harness (no model, no network) whose results are byte-identical across runs.

Inputs: a seeded synthetic corpus (seed 7, 181 documents, 112 questions, a scored workload of 150 items) from `gen_corpus.py`; `thresholds.json`.

Outputs: `results.json`, a sha256 receipt `results.sha256`, and the results table in the README (exact match, groundedness, context tokens, refusal, freshness, cache and prefix reuse, path provenance, gold-source recall).

Invariants: two runs give byte-identical `results.json` and receipt, the receipt matches the committed `results.sha256`, and the gate passes its thresholds. Four planted defects each turn the gate RED and a clean control stays GREEN.

Limits: synthetic data only, no model quality is measured, and the numbers hold for this corpus and seed. See the README.

| step | command | what it proves |
|---|---|---|
| oracle | `bash scripts/verify.sh` | the gate is green, two runs are byte-identical and match the committed receipt |
| test suite | `make test` | the pytest suite and the verify script pass on the working tree and in a fresh clone |
| mutation pass | `make mutants` | each planted defect turns the gate RED and the control stays GREEN |
| results block | `make check` | the README results table equals what `harness.py --table` prints |
