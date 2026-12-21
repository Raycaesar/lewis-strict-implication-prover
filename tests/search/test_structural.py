from collections import Counter
from itertools import permutations
import os
import subprocess
import sys
from time import monotonic

import pytest

from lewis_prover.derived import Modal, Policy
from lewis_prover.kernel import check_certificate
from lewis_prover.search import BOUNDED, PROVED, SearchConfig
from lewis_prover.search.engine import Run, Solved
from lewis_prover.search.structural import Planner
from lewis_prover.syntax import parse_formula
from scripts.benchmark_structural import family, MODES, TARGETS
from .test_acceptance import assert_native

BACK = SearchConfig(exact=False, direct=False, forward=False)
FREE = Policy(forbid={"B5"})


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("goal", family() + list(map(parse_formula, TARGETS)))
def test_generated(engine, mode, goal):
    cfg, policy = MODES[mode]
    result = engine.prove(goal, "S1", config=cfg, policy=policy)
    assert_native(engine, result, goal, "S1", "S1_B1_B7")
    if policy.forbid:
        assert result.proof.dependencies <= {"B1", "B2", "B3", "B6"}


@pytest.mark.parametrize("goal", [
    "<>((Delta & q) & p) <=> <>((q & ~~Delta) & ~~p)",
    "~((p & q) & r) <=> ~(p & (q & r))",
    "~(p & (q & r)) <=> ~((p & q) & r)",
    "(p & p) <=> (~~p & p)",
    "<>(p & p) <=> <>p",
    "(<>(q | p) & (q strictif p)) <=> ((q strictif p) & <>(q | p))",
    "(p & q) strictif (~~p & ~~q)",
    "(p <=> q) <=> ((q strictif p) & (p strictif q))",
    "((p | q) strictif p) <=> ~<>(~(~q & ~p) & ~p)",
    "~<>(~(~q & ~p) & ~p) <=> ((p | q) strictif p)",
    "((p | q) & (p & q)) <=> ((q | p) & ~~(q & p))",
])
def test_generalization(engine, goal):
    result = engine.prove(goal, "S1", config=BACK, policy=FREE)
    assert_native(engine, result, parse_formula(goal), "S1", "S1_B1_B7")
    assert result.summary["strategy"].startswith("structural-")


def test_paths_and_sharing(engine):
    result = engine.prove(TARGETS[1], "S1", config=BACK)
    c = check_certificate(result.proof.raw, engine.spec).certificate
    last = c.nodes[c.root].justification
    first = c.nodes[last.parents[1]].justification
    assert first.kind == last.kind == "Sb"
    assert first.parents[0] == last.parents[0]
    assert first.occurrence_path == ("right", "left")
    assert last.occurrence_path == ("right", "right")
    assert result.summary["reused_proofs"] >= 1
    one = engine.prove("(p & p) <=> (p & ~~p)", "S1", config=BACK)
    assert one.summary["plan"][-1]["detail"]["path"] == ("right", "right")


def test_inverse_and_definitions(engine):
    r = engine.prove(TARGETS[0], "S1", config=BACK)
    assert r.summary["definition_expand"] == r.summary["definition_contract"] == 1
    assert [s["detail"]["path"] for s in r.summary["plan"] if
            s["method"].startswith("structural-")] == [("right",), ("right", "arg"), ("right",)]
    rev = engine.prove("<>~~p <=> <>p", "S1", config=BACK)
    assert rev.summary["plan"][-1]["detail"]["reverse"]


def test_basis(engine):
    goal = "~<><>p <=> ~<>p"
    assert engine.prove(goal, "S1", config=BACK).result == BOUNDED
    result = engine.prove(goal, "S4", config=BACK)
    assert_native(engine, result, parse_formula(goal), "S4", "S4_B1_B7_C10")


def run_for(engine, goal, config, policy=Policy()):
    s = Modal(engine.spec, "S1", "S1_B1_B7", engine.corpus)
    return Run(s, parse_formula(goal), config, policy, Counter(), [], monotonic())


@pytest.mark.parametrize("order", list(permutations(range(3))))
@pytest.mark.parametrize("drain", [False, True])
def test_incremental_join(engine, order, drain):
    r = run_for(engine, "<>p strictif <>~~p", SearchConfig(backward=False, direct=False))
    terms = [r.goal, parse_formula("<>p strictif <>p"), parse_formula("p <=> ~~p")]
    with pytest.raises(Solved) as found:
        for i in order:
            r.enter(terms[i], 1 if i == 0 else 2)
            if drain:
                r.saturate()
        r.saturate()
    fact = found.value.args[0]
    assert fact.method == "forward-Sb"
    assert len(r.s.export(fact.ref, r.goal).ids) == 24


def test_late_backward_evidence(engine):
    r = run_for(engine, "<>p <=> <>~~p", SearchConfig(forward=False, exact=False, matching=False))
    assert not r.solve(r.goal)
    eq = parse_formula("p <=> ~~p")
    r.offer(eq, "late", lambda: r.s.double(eq.left))
    assert (r.goal, 1) in r.dirty
    fact = r.search()
    assert fact and r.s.export(fact.ref, r.goal)


def test_dependency_alternatives(engine):
    policy = Policy(require={"B5"})
    r = run_for(engine, TARGETS[3], BACK, policy)
    eq = parse_formula("p <=> ~~p")
    r.enter(eq, 2)
    assert {"B5" in f.deps for f in r.facts[eq]} == {False, True}
    result = engine.prove(r.goal, "S1", policy=policy, config=BACK)
    assert_native(engine, result, r.goal, "S1", "S1_B1_B7")
    assert "B5" in result.proof.dependencies
    miss = engine.prove("(p & q) <=> (~~p & r)", "S1", policy=FREE, config=BACK)
    assert miss.result == BOUNDED and miss.summary["pruned_dependency_policy"]
    assert miss.summary["stop_reason"] != "dependency_policy"


@pytest.mark.parametrize("goal", ["p", "~p", "p strictif q", "p <=> q",
                                  "<>p <=> <>q", "(p & q) <=> (p & r)",
                                  "<>(p & q) <=> <>p", "(p strictif q) strictif (<>p strictif <>q)"])
def test_controls(engine, goal):
    r = engine.prove(goal, "S1")
    assert r.result == BOUNDED and r.proof is None


@pytest.mark.parametrize("key", ["max_depth", "max_states", "max_candidates",
                                 "max_formula_size", "max_proof_nodes", "timeout"])
def test_limits(engine, key):
    r = engine.prove(TARGETS[0], "S1", config=SearchConfig(**{key: 0 if key == "timeout" else 2}))
    assert r.result == BOUNDED and r.proof is None
    assert engine.prove(TARGETS[0], "S1").result == PROVED


def test_interrupt(engine, monkeypatch):
    def interrupt(*args):
        raise KeyboardInterrupt
    monkeypatch.setattr(Planner, "compare", interrupt)
    r = engine.prove(TARGETS[0], "S1")
    assert r.result == BOUNDED and r.summary["stop_reason"] == "interrupted"


def test_determinism():
    code = """
import json
from hashlib import sha256
from lewis_prover.search import SearchEngine
from scripts.benchmark_structural import MODES, family
e = SearchEngine()
cfg, policy = MODES['both']
for goal in family()[::7]:
    r = e.prove(goal, 'S1', config=cfg, policy=policy)
    del r.summary['elapsed_time']
    print(json.dumps([r.summary, r.trace, sha256(r.proof.raw).hexdigest()], sort_keys=True))
"""
    assert len({subprocess.check_output([sys.executable, "-c", code],
                                        env=dict(os.environ, PYTHONHASHSEED=seed))
                for seed in ("3", "41", "92")}) == 1
