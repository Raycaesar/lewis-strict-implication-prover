"""Cases reduced from the independent M4.2 audit."""

from pathlib import Path
import sys

import pytest

from lewis_prover.derived import Policy
from lewis_prover.kernel import check_certificate
from lewis_prover.search import BOUNDED, PROVED, SearchConfig
from lewis_prover.search.__main__ import destination, main
from lewis_prover.search.engine import Solved
from lewis_prover.syntax import parse_formula
from .test_structural import run_for

THREE = "(((a | b) & (c | d)) & (e | f)) <=> (((b | a) & (d | c)) & (f | e))"


def test_grouped(engine):
    result = engine.prove(THREE, "S1")
    assert result.result == PROVED
    assert result.summary["grouped_branches"] == 2
    assert result.summary["explored_depth"] <= 8
    check_certificate(result.proof.raw, engine.spec)


def test_long_path(engine):
    prefix = "<>~" * 10
    goal = f"{prefix}(a & b) <=> {prefix}(b & ~~a)"
    cfg = SearchConfig(forward=False, direct=False)
    result = engine.prove(goal, "S1", config=cfg)
    assert result.result == PROVED
    assert result.summary["unary_segments"] >= 20
    assert result.summary["generated_candidates"] >= 20
    smaller = SearchConfig(forward=False, direct=False, max_candidates=12)
    assert engine.prove(goal, "S1", config=smaller).result == BOUNDED


def test_modal_premise(engine):
    cfg = SearchConfig(exact=False, direct=False)
    goal = "(x strictif y) strictif (<>x strictif <>y)"
    for system in ("S1", "S2"):
        assert engine.prove(goal, system, config=cfg).result == BOUNDED
    for system, required in (("S3", "A8"), ("S4", "C10")):
        result = engine.prove(goal, system, config=cfg, policy=Policy(forbid={"B5"}))
        assert result.result == PROVED
        assert result.summary["strategy"] == "contraposition-Sb"
        assert required in result.proof.dependencies


@pytest.mark.parametrize("goal,parents,method", [
    ("~~p strictif p", ["p <=> ~~p"], "direction"),
    ("(p strictif p) & (q strictif q)", ["p strictif p", "q strictif q"], "Ad"),
    ("~<>(p & ~p)", ["p strictif p"], "definition"),
    ("(p & q) strictif q", ["(p & q) strictif (q & p)", "(q & p) strictif q"], "chain"),
    ("~~(p strictif p)",
     ["p strictif p", "(p strictif p) strictif ~~(p strictif p)"], "Smp"),
])
def test_drained_parents(engine, goal, parents, method):
    r = run_for(engine, goal, SearchConfig(backward=False, direct=False))
    for p in parents:
        r.enter(parse_formula(p), 2)
        r.saturate()
    with pytest.raises(Solved) as found:
        r.enter(r.goal, 1)
    fact = found.value.args[0]
    assert fact.method == "forward-" + method
    r.s.export(fact.ref, r.goal)


def test_late_projection(engine):
    r = run_for(engine, "p strictif p", SearchConfig(backward=False, direct=False))
    s = r.s
    pair = parse_formula("(p strictif p) & (q strictif q)")
    r.offer(pair, "pair", lambda: s.ad(s.identity(pair.left.left), s.identity(pair.right.left)))
    r.saturate()
    with pytest.raises(Solved) as found:
        r.enter(r.goal, 1)
    assert found.value.args[0].method == "forward-project"


def test_incremental_alternative(engine):
    r = run_for(engine, "<>p strictif <>~~p", SearchConfig(backward=False, direct=False),
                Policy(require={"B5"}))
    s = r.s
    eq = parse_formula("p <=> ~~p")
    r.enter(r.goal, 1)
    r.enter(parse_formula("<>p strictif <>p"), 2)
    r.saturate()
    r.offer(eq, "free", lambda: s.double(eq.left, reduced=s.corpus))
    r.saturate()
    assert len(r.facts[r.goal]) == 1
    r.offer(eq, "ordinary", lambda: s.double(eq.left))
    with pytest.raises(Solved) as found:
        r.saturate()
    assert "B5" in s.export(found.value.args[0].ref, r.goal).dependencies


def test_depth_subscriptions(engine):
    r = run_for(engine, "<>p <=> <>~~p", SearchConfig(exact=False, matching=False))
    for depth in (3, 1):
        assert not r.solve(r.goal, depth)
    eq = parse_formula("p <=> ~~p")
    r.offer(eq, "late", lambda: r.s.double(eq.left))
    assert {(r.goal, 1), (r.goal, 3)} <= r.dirty.keys()
    assert r.search()


@pytest.mark.parametrize("failed", ["proof.json", "proof.txt", "summary.json", "search_trace.json"])
def test_delivery_failure(monkeypatch, tmp_path, failed, capsys):
    out = tmp_path / "new"
    original = Path.open

    def fail(path, *args, **kw):
        if path == out / failed:
            raise OSError("injected delivery failure")
        return original(path, *args, **kw)

    monkeypatch.setattr(Path, "open", fail)
    monkeypatch.setattr(sys, "argv", ["search", "prove", "--goal", "a strictif a",
                                     "--system", "S1", "--output", str(out)])
    assert main() == 3
    assert "injected delivery failure" in capsys.readouterr().out
    assert not out.exists()


def test_nested_working_directory(monkeypatch, tmp_path):
    (tmp_path / ".git").mkdir()
    protected = tmp_path / "spec"
    protected.mkdir()
    monkeypatch.chdir(protected)
    with pytest.raises(ValueError):
        destination(Path("new"))


@pytest.mark.parametrize("reverse", [True, False])
def test_two_late_rewrites(engine, reverse):
    r = run_for(engine, "(p & q) strictif (~~p & ~~q)", SearchConfig(backward=False, direct=False))
    r.enter(r.goal, 1)
    r.enter(parse_formula("(p & q) strictif (~~p & q)"), 2)
    r.enter(parse_formula("(p & q) strictif (p & q)"), 2)
    r.saturate()
    names = "qp" if reverse else "pq"
    with pytest.raises(Solved) as found:
        for name in names:
            r.enter(parse_formula(f"{name} <=> ~~{name}"), 2)
            r.saturate()
    final = found.value.args[0]
    assert [step["detail"]["path"] for step in final.plan if step["method"] == "forward-Sb"] == [
        ("right", "left"), ("right", "right")]
    r.s.export(final.ref, r.goal)


def test_nonshortest_replay(engine):
    from lewis_prover.derived.modal import ALT, PRIMARY, S4

    goal = "<><>(a strictif <>b) <=> <>(a strictif <>b)"
    short = engine.prove(goal, "S5", ALT)
    assert short.result == PROVED and "C12" not in short.proof.dependencies
    policy = Policy(require={"C10", "C12"}, forbid={"C11"})
    other = engine.prove(goal, "S5", ALT, policy=policy)
    assert other.result == PROVED
    assert other.summary["plan"][-1]["detail"]["path"] == (S4, PRIMARY, ALT)
    assert {"C10", "C12"} <= other.proof.dependencies
    assert "C11" not in other.proof.dependencies


@pytest.mark.parametrize("left,right", [(2, 2), (3, 4), (4, 4)])
def test_repeated_conjunctions(engine, left, right):
    from lewis_prover.syntax import And, EquivS

    def copies(term, layers):
        for _ in range(layers):
            term = And(term, term)
        return term

    g = EquivS(copies(parse_formula("u | v"), left), copies(parse_formula("v | u"), right))
    result = engine.prove(g, "S1", config=SearchConfig(direct=False, exact=False),
                          policy=Policy(forbid={"B5"}))
    assert result.result == PROVED
    assert result.summary["factored_endpoints"] == 2
    assert check_certificate(result.proof.raw, engine.spec).certificate.goal == g
