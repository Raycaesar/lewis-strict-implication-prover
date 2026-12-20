from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from lewis_prover.derived import Modal, Policy
from lewis_prover.derived.modal import ALT, PRIMARY
from lewis_prover.kernel import check_certificate
from lewis_prover.search import BOUNDED, ERROR, INVALID, PROVED, SearchConfig, SearchEngine
from lewis_prover.search.library import Library
from scripts.search_cases import COMBINATIONS, CONTROLS

GOAL = COMBINATIONS[0][2]


@pytest.mark.parametrize("args", [
    ("p", "S0"), ("p", "S5", "S5_UNION"), ("p", "S4", PRIMARY), ("p", "S3", ALT),
    ("(", "S1"), ("", "S1"), ("□p", "S1"), ("p = q", "S1"), (None, "S1"),
])
def test_inputs(engine, args):
    r = engine.prove(*args)
    assert r.result == INVALID and r.proof is None


@pytest.mark.parametrize("policy", [Policy(require={"B9"}), Policy(forbid={"b5"}),
                                    Policy(require={"c10"}), Policy({"B1"}, {"B1"})])
def test_names(engine, policy):
    assert engine.prove(GOAL, "S1", policy=policy).result == INVALID


@pytest.mark.parametrize("key,limit", [
    ("max_depth", 0), ("max_depth", 1), ("max_states", 1), ("max_candidates", 1),
    ("max_formula_size", 3), ("max_proof_nodes", 1), ("timeout", 0.0),
])
def test_retry(engine, key, limit):
    small = engine.prove(GOAL, "S1", config=SearchConfig(**{key: limit}))
    assert small.result == BOUNDED and small.proof is None
    assert engine.prove(GOAL, "S1").result == PROVED


@pytest.mark.parametrize("key,value", [("timeout", float("nan")), ("timeout", float("inf")),
                                        ("max_states", -1), ("max_depth", True)])
def test_bad_budget(engine, key, value):
    assert engine.prove(GOAL, "S1", config=SearchConfig(**{key: value})).result == INVALID


@pytest.mark.parametrize("name,system,goal", CONTROLS + [
    ("rewrites", "S1", "((p & q) & (q & p)) strictif ~r"),
    ("modal", "S1", "(p strictif q) strictif (<>p strictif <>q)"),
])
def test_controls(engine, name, system, goal):
    r = engine.prove(goal, system, config=SearchConfig(max_candidates=50, max_states=50))
    assert r.result == "NO_PROOF_FOUND_WITHIN_CURRENT_BOUNDS" and r.proof is None
    assert r.summary["generated_candidates"] <= 50 and r.summary["expanded_states"] <= 50


def test_excluded(engine):
    r = engine.prove("p strictif p", "S1", policy=Policy(forbid={"B6"}))
    assert r.result == BOUNDED
    r = engine.prove("p strictif p", "S1", policy=Policy(require={"C10"}))
    assert r.result == BOUNDED


def test_external_file(tmp_path, engine):
    relative = Path("s1/S1-001.json")
    f = tmp_path / relative
    f.parent.mkdir()
    f.write_bytes((engine.corpus / relative).read_bytes())
    other = SearchEngine(engine.spec, tmp_path)
    assert other.prove("p strictif p", "S1").result == PROVED
    f.write_bytes(b'{"nodes":{},' + f.read_bytes()[1:])
    assert other.prove("p strictif p", "S1").result == ERROR


def test_substituted_content(engine, monkeypatch):
    # Even a valid variant at the same identity must match the indexed bytes.
    read = Library.read
    monkeypatch.setattr(Library, "read", lambda self, e: read(self, e) + b" ")
    assert engine.prove("p strictif p", "S1").result == ERROR


def test_corrupt_session_cache(engine, monkeypatch):
    root = Library.root

    def corrupt(lib, entry):
        ref = root(lib, entry)
        lib.s._steps[lib.roots[entry]][1]["kind"] = "theorem"
        return ref

    monkeypatch.setattr(Library, "root", corrupt)
    r = engine.prove("p strictif p", "S1")
    assert r.result == ERROR and r.proof is None


def test_final_recheck(engine, monkeypatch):
    export = Modal.export

    def corrupt(*args, **kw):
        out = export(*args, **kw)
        return replace(out, raw=b'{"nodes":{},' + out.raw[1:])

    monkeypatch.setattr(Modal, "export", corrupt)
    assert engine.prove("(p & q) strictif p", "S1").result == ERROR


def cli(out, *args, seed="1"):
    return subprocess.run([sys.executable, "-m", "lewis_prover.search", "prove",
                           "--system", "S1", "--output", out, *args],
                          capture_output=True, env=dict(os.environ, PYTHONHASHSEED=seed))


def test_cli(engine, tmp_path):
    outputs = []
    for seed in ("1", "77"):
        out = tmp_path / seed
        proc = cli(out, "--goal", GOAL, "--no-direct", "--no-exact", "--no-b5",
                   "--require", "B6", seed=seed)
        assert proc.returncode == 0, proc.stdout
        summary = json.loads(proc.stdout)
        assert summary == json.loads((out / "summary.json").read_bytes())
        assert json.loads((out / "search_trace.json").read_bytes())["events"]
        assert (out / "proof.txt").read_text()
        raw = (out / "proof.json").read_bytes()
        check_certificate(raw, engine.spec)
        summary.pop("elapsed_time")
        outputs.append((summary, raw))
        assert cli(out, "--goal", GOAL).returncode == 2
    assert outputs[0] == outputs[1]
    out = tmp_path / "failure"
    proc = cli(out, "--goal", GOAL, "--max-states", "1")
    assert proc.returncode == 1 and json.loads(proc.stdout)["result"] == BOUNDED
    assert not list(out.glob("proof.*"))


@pytest.mark.parametrize("extra", [
    ["--goal", "("], ["--goal", GOAL, "--basis", "bad"], ["--goal", "p", "--forbid", "b5"],
    ["--goal", "p", "--require", "B50"], ["--goal", "p", "--no-b5", "--require", "B5"],
    ["--goal", GOAL, "--max-depth", "-1"], ["--typo"], [],
])
def test_cli_errors(tmp_path, extra):
    out = tmp_path / "absent"
    proc = cli(out, *extra)
    assert proc.returncode == 2 and json.loads(proc.stdout)["result"] == INVALID
    assert not out.exists()


@pytest.mark.parametrize("base", ["proofs/historical", "spec", "audit", "src"])
def test_protected(tmp_path, base):
    alias = tmp_path / "link"
    alias.symlink_to(Path(base).resolve(), target_is_directory=True)
    assert cli(alias / "attempt", "--goal", GOAL).returncode == 2


def test_isolation():
    subprocess.run([sys.executable, "-c", """
import sys
import lewis_prover.kernel, lewis_prover.syntax, lewis_prover.render
assert not any(m.startswith('lewis_prover.search') for m in sys.modules)
"""], check=True)
