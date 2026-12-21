from dataclasses import replace

import pytest

from lewis_prover.derived import Policy
from lewis_prover.search import BOUNDED, PROVED, SearchConfig
from lewis_prover.search.global_planner import Agenda
from lewis_prover.syntax import Atom, StrictImp as I, parse_formula
from .test_structural import run_for
from .test_acceptance import assert_native

GOAL = "~(q | p) strictif ~((p | q) & r)"
ONLY = SearchConfig(global_only=True)
COMPOSE = SearchConfig(exact=False, direct=False)


def test_discovery(engine):
    g = parse_formula(GOAL)
    assert engine.prove(g, "S1", config=SearchConfig(global_search=False)).result == BOUNDED
    for cfg in (SearchConfig(), ONLY):
        r = engine.prove(g, "S1", config=cfg, policy=Policy(forbid={"B5", "B7"}))
        assert_native(engine, r, g, "S1", "S1_B1_B7")
        assert r.summary["middle_proposals"]
        assert any(t["method"] == "global-chain" for t in r.summary["plan"])
        assert r.summary["strategy"] == "global-contra"


def test_actuality(engine):
    goal = parse_formula("~<>p strictif ~p")
    r = engine.prove(goal, "S1", config=COMPOSE, policy=Policy(forbid={"B5"}))
    c = assert_native(engine, r, goal, "S1", "S1_B1_B7")
    assert [t["detail"]["name"] for t in r.summary["plan"][:-1]] == ["double", "S1-006"]
    assert all(n.conclusion != goal for key, n in c.nodes.items() if key != c.root)
    assert c.nodes[c.root].justification.occurrence_path == ("left", "arg", "arg")


def test_improvement(engine):
    g = parse_formula("p strictif (p | q)")
    first = engine.prove(g, "S1")
    cfg = SearchConfig(improve=True)
    other = engine.prove(g, "S1", config=cfg)
    assert_native(engine, other, g, "S1", "S1_B1_B7")
    assert len(other.proof.ids) < len(first.proof.ids)
    small = replace(cfg, max_candidates=first.summary["generated_candidates"])
    kept = engine.prove(g, "S1", config=small)
    assert kept.proof.raw == first.proof.raw
    assert kept.summary["improvement_stop"] == "max_candidates"


@pytest.mark.parametrize("text", [
    "(p & q) strictif p", "p strictif q", "<>p strictif <>q",
    "(p strictif q) strictif (<>p strictif <>q)",
    "(p strictif q) strictif (~p strictif ~q)",
    "(p strictif q) strictif (p <=> q)",
    "(p strictif q) strictif ((p strictif r) strictif (q strictif r))",
    "(~p | q) strictif (p strictif q)",
])
def test_controls(engine, text):
    cfg = replace(COMPOSE, max_candidates=150)
    r = engine.prove(text, "S1", config=cfg)
    assert r.result == BOUNDED and r.summary["generated_candidates"] <= 150


def test_cycles(engine):
    r = run_for(engine, "p strictif q", ONLY, Policy())
    a = Agenda(r)
    a.propose(r.goal, 1, "chain", (r.goal, r.goal), Atom("p"))
    assert not a.pending and r.info["global_cycles"] == 1
    x, y = map(Atom, "xy")
    a.propose(I(x, y), 1, "chain", (I(x, y), r.goal), x)
    a.search()
    assert not r.facts[r.goal]


def test_policy_and_session_isolation(engine):
    cfg = replace(ONLY, improve=True)
    r = engine.prove(GOAL, "S1", config=cfg)
    assert r.result == PROVED
    assert engine.prove(GOAL, "S1", config=cfg, policy=Policy(forbid={"B1"})).result == BOUNDED
    a = run_for(engine, GOAL, cfg)
    b = run_for(engine, GOAL, cfg)
    arrow = a.s.identity(Atom("p"))
    with pytest.raises(ValueError):
        b.s.formula(arrow)
    with pytest.raises(ValueError):
        a.s.sb(arrow, arrow, "left")
    with pytest.raises(ValueError):
        a.s.postulate("A8", P=Atom("p"), Q=Atom("q"))
