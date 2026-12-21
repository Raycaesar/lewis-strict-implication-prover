"""Positive families, opaque factors, policy boundaries and resource retries."""

from collections import Counter
from functools import reduce

import pytest

from lewis_prover.derived import Policy
from lewis_prover.search import BOUNDED, PROVED, SearchConfig
from lewis_prover.syntax import And, Atom, EquivS as E, Neg, Or, Poss, StrictImp as I, parse_formula
from scripts.benchmark_algebraic import EXAMPLES, population
from .test_acceptance import assert_native

REDUCED = Policy(forbid={"B5", "B7"})


def test_population(engine):
    goals = list(population())
    assert len(goals) == len(set(goals)) == 410
    groups = Counter((type(g), type(g.right if isinstance(g.right, Or) else g.left))
                     for g in goals)
    assert groups == {(E, And): 132, (I, And): 73, (E, Or): 132, (I, Or): 73}
    used = set()
    for g in goals:
        r = engine.prove(g, "S1", policy=REDUCED)
        assert r.result == PROVED, r.summary
        assert r.proof.checked.certificate.goal == g
        used.update(r.proof.dependencies)
    assert used == {"B1", "B2", "B3", "B4", "B6"}


@pytest.mark.parametrize("text", EXAMPLES)
def test_examples(engine, text):
    goal = parse_formula(text)
    assert len(engine.spec.bases) == 6
    for basis, b in engine.spec.bases.items():
        r = engine.prove(goal, b.system_id, basis, policy=REDUCED)
        assert_native(engine, r, goal, b.system_id, basis)
        assert not REDUCED.forbid & r.proof.dependencies


@pytest.mark.parametrize("op", [And, Or])
@pytest.mark.parametrize("n", [5, 6, 8, 12])
def test_products(engine, n, op):
    atoms = [Atom(f"x{i}") for i in range(n)]
    x = reduce(op, atoms)
    for seq in [atoms[::-1], atoms[1:] + atoms[:1], atoms[1:] + atoms[:3]]:
        y = reduce(lambda a, b: op(b, a), reversed(seq))
        g = E(x, y)
        r = engine.prove(g, "S1", policy=REDUCED)
        assert_native(engine, r, g, "S1", "S1_B1_B7")


@pytest.mark.parametrize("op,other", [(And, Or), (Or, And)])
def test_compounds(engine, op, other):
    a, b, c = map(Atom, "abc")
    u = I(Poss(Neg(other(a, b))), E(c, a))
    v, w = Neg(u), other(u, Poss(u))
    x = op(op(u, v), op(w, op(v, u)))
    y = op(w, op(u, w))
    for g in (E(x, op(v, y)), I(x, y) if op is And else I(y, x)):
        r = engine.prove(g, "S1", policy=REDUCED)
        assert_native(engine, r, g, "S1", "S1_B1_B7")


@pytest.mark.parametrize("text", [
    "p strictif q", "p <=> q", "(p & q) strictif r", "p strictif (q | r)",
    "(p & q) <=> (p & r)", "(p | q) <=> (p | r)", "<>p strictif <>q",
    "(p strictif q) strictif (<>p strictif <>q)",
])
def test_controls(engine, text):
    r = engine.prove(text, "S1")
    assert r.result == BOUNDED and r.proof is None


@pytest.mark.parametrize("key", ["max_candidates", "max_states", "max_formula_size",
                                 "max_depth", "max_proof_nodes", "timeout"])
def test_limits(engine, key):
    cfg = SearchConfig(**{key: 0 if key == "timeout" else 2})
    miss = engine.prove(EXAMPLES[3], "S1", config=cfg)
    assert miss.result == BOUNDED and miss.proof is None
    assert engine.prove(EXAMPLES[3], "S1").result == PROVED


def test_policies(engine):
    cfg = SearchConfig(exact=False, direct=False)
    r = engine.prove(EXAMPLES[1], "S1", config=cfg, policy=Policy(require={"B5"}))
    assert r.result == PROVED and "B5" in r.proof.dependencies
    assert engine.prove(EXAMPLES[1], "S1", policy=Policy(require={"B7"})).result == BOUNDED
    assert engine.prove("(p & q) strictif p", "S1", config=cfg).result == BOUNDED


def test_context_and_subgoal(engine):
    g = parse_formula(EXAMPLES[3])
    for goal in (E(Poss(g.left), Poss(g.right)), And(g, g)):
        r = engine.prove(goal, "S1", policy=REDUCED)
        assert_native(engine, r, goal, "S1", "S1_B1_B7")
        assert r.summary["algebraic_plans"] > 0
