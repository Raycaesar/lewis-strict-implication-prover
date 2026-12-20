import subprocess
import sys
from pathlib import Path

import pytest

from lewis_prover.derived import Policy
from lewis_prover.kernel import check_certificate, resolve_occurrence
from lewis_prover.search import PROVED, SearchConfig
from lewis_prover.syntax import parse_formula


@pytest.mark.parametrize("left,right", [
    ("~(p | q)", "~(~~p | q)"), ("<>p", "<>~~p"), ("p & q", "~~p & q"),
    ("p | q", "~~p | q"), ("p strictif q", "~~p strictif q"),
    ("p <=> q", "~~p <=> q"), ("p | p", "p | ~~p"),
])
def test_single_occurrence(engine, left, right):
    goal = parse_formula(f"({left}) strictif ({right})")
    out = engine.prove(goal, "S1", config=SearchConfig(backward=False, direct=False),
                       policy=Policy(forbid={"B5"}))
    assert out.result == PROVED
    c = check_certificate(out.proof.raw, engine.spec).certificate
    j = c.nodes[c.root].justification
    assert j.kind == "Sb"
    assert resolve_occurrence(goal, j.occurrence_path, engine.spec) == parse_formula("~~p")
    assert tuple(out.summary["plan"][-1]["detail"]["path"]) == j.occurrence_path


@pytest.mark.parametrize("goal,system,method", [
    ("(p strictif p) & (q strictif q)", "S1", "forward-Ad"),
    ("(p strictif q) strictif (~q strictif ~p)", "S1", "forward-direction"),
    ("<>(p & q) strictif <>p", "S3", "forward-Smp"),
    ("~<>(p & ~p)", "S1", "forward-definition"),
    ("<><><>p <=> <>p", "S4", "forward-Sb"),
])
def test_forward_only(engine, goal, system, method):
    out = engine.prove(goal, system, config=SearchConfig(backward=False, direct=False))
    assert out.result == PROVED and out.summary["strategy"] == method
    assert check_certificate(out.proof.raw, engine.spec).certificate.goal == parse_formula(goal)


@pytest.mark.parametrize("goal", [
    "(p | q) strictif ~(~p & ~q)",
    "((p strictif q) & (q strictif p)) strictif (p <=> q)",
    "~<>(p & ~p)",
])
def test_conversions(engine, goal):
    result = engine.prove(goal, "S1", config=SearchConfig(forward=False))
    assert result.result == PROVED
    c = check_certificate(result.proof.raw, engine.spec).certificate
    assert c.nodes[c.root].justification.kind == "definition_conversion"


def test_index_rebuild():
    actual = subprocess.check_output([sys.executable, "-m", "scripts.build_search_index"])
    assert actual == Path("src/lewis_prover/search/index.py").read_bytes()
