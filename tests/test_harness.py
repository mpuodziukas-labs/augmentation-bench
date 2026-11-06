import hashlib
import json
import os
import subprocess
import sys

import harness

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "harness.py")] + args,
                          cwd=ROOT, capture_output=True, text=True)


def test_groundedness_rule():
    assert harness.groundedness_ok(["d1"], ["d1", "d2"]) is True
    assert harness.groundedness_ok(["d_bogus"], ["d1"]) is False
    assert harness.groundedness_ok([], ["d1"]) is False


def test_scorer_probe_true():
    assert harness.scorer_probe() is True


def test_two_runs_byte_identical_and_receipt(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert run(["--out", str(a)]).returncode == 0
    assert run(["--out", str(b)]).returncode == 0
    ra, rb = (a / "results.json").read_bytes(), (b / "results.json").read_bytes()
    assert ra == rb and len(ra) > 100
    want = hashlib.sha256(ra).hexdigest()
    assert (a / "results.sha256").read_text() == want + "  results.json\n"
    assert (a / "results.sha256").read_bytes() == (b / "results.sha256").read_bytes()


def test_results_have_all_strategies(tmp_path):
    assert run(["--out", str(tmp_path)]).returncode == 0
    r = json.loads((tmp_path / "results.json").read_text())
    assert set(r["strategies"]) == {"rag", "cag", "kag"}
    for s in r["strategies"].values():
        for key in ("em_single", "em_multi", "grounded", "ctx_tokens_mean", "refusal_unanswerable", "freshness"):
            assert key in s
    assert r["workload"]["n_single"] > 0 and r["workload"]["n_multi"] > 0


def test_gate_breach_exits_1(tmp_path):
    th = tmp_path / "t.json"
    th.write_text(json.dumps({"floors": {"strategies.kag.em_multi": 1.01}, "required_true": []}))
    p = run(["--out", str(tmp_path), "--gate", "--thresholds", str(th)])
    assert p.returncode == 1 and "strategies.kag.em_multi" in p.stdout


def test_gate_missing_key_fails_closed(tmp_path):
    th = tmp_path / "t.json"
    th.write_text(json.dumps({"floors": {"strategies.nope.x": 0.0}, "required_true": []}))
    assert run(["--out", str(tmp_path), "--gate", "--thresholds", str(th)]).returncode == 1


def test_gate_passes_with_repo_thresholds(tmp_path):
    p = run(["--out", str(tmp_path), "--gate"])
    assert p.returncode == 0, p.stdout
    assert "GATE: GREEN" in p.stdout


def test_readme_table_matches_results(tmp_path):
    assert run(["--out", str(tmp_path), "--table"]).returncode == 0
    table = run(["--out", str(tmp_path), "--table"]).stdout.strip()
    readme = open(os.path.join(ROOT, "README.md")).read()
    assert table in readme
