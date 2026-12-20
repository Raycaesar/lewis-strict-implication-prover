from collections import Counter
from pathlib import Path

import pytest

from lewis_prover.derived import Policy
from lewis_prover.derived.modal import PRIMARY, ALT
from lewis_prover.derived.session import dependencies
from lewis_prover.kernel import check_certificate, instantiate_schema, schema_metavariables
from lewis_prover.search import PROVED, SearchConfig
from lewis_prover.search.library import entries, match
from lewis_prover.syntax import And, Atom, Neg, Poss, StrictImp as I, parse_formula
from scripts.search_cases import COMBINATIONS
from .cases import TEMPLATES, p, q, r, x, y

NO = Policy(forbid=frozenset({"B5"}))
CORPUS = sorted(Path("proofs/historical").glob("s*/S*.json"))


def assert_native(engine, result, goal, system, basis):
    assert result.result == PROVED, result.summary
    doc = check_certificate(result.proof.raw, engine.spec).certificate
    assert doc.goal == doc.nodes[doc.root].conclusion == goal
    assert doc.system == system and doc.basis_id == basis
    assert dependencies(doc) == set(result.summary["primitive_dependencies"])
    assert Counter(n.justification.kind for n in doc.nodes.values()) == result.summary["rules"]
    assert result.summary["primitive_node_count"] == len(doc.nodes)
    return doc


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: p.stem)
def test_historical(engine, path):
    assert len(CORPUS) == 20
    c = check_certificate(path.read_bytes(), engine.spec).certificate
    result = engine.prove(c.goal, c.system, c.basis_id)
    assert_native(engine, result, c.goal, c.system, c.basis_id)


@pytest.mark.parametrize("name,basis,goal", TEMPLATES, ids=[t[0] for t in TEMPLATES])
def test_templates(engine, name, basis, goal):
    target = {"PRIMARY": PRIMARY, "ALT": ALT}.get(basis)
    system = "S5" if target else basis
    result = engine.prove(goal, system, target, policy=NO)
    assert_native(engine, result, goal, system, target or next(
        b for b, v in engine.spec.bases.items() if v.system_id == system))
    assert "B5" not in result.proof.dependencies


@pytest.mark.parametrize("basis", ["S1_B1_B7", "S2_B1_B8", "S3_B1_B7_A8",
                                   "S4_B1_B7_C10", PRIMARY, ALT])
def test_all_admitted_schemas(engine, basis):
    b = engine.spec.bases[basis]
    for name in sorted(b.schemas):
        for term in [x, Atom("Delta_42")]:
            args = {a: term for a in schema_metavariables(name, engine.spec)}
            goal = instantiate_schema(name, args, engine.spec)
            result = engine.prove(goal, b.system_id, basis, policy=Policy(require={name}))
            assert_native(engine, result, goal, b.system_id, basis)
            assert result.proof.dependencies == {name} and len(result.proof.ids) == 1


@pytest.mark.parametrize("direct", [True, False])
@pytest.mark.parametrize("name,basis,goal", COMBINATIONS)
def test_composition(engine, name, basis, goal, direct):
    target = {"PRIMARY": PRIMARY, "ALT": ALT}.get(basis)
    system = "S5" if target else basis
    result = engine.prove(goal, system, target, policy=NO,
                          config=SearchConfig(exact=direct, direct=direct))
    assert_native(engine, result, parse_formula(goal), system, target or next(
        b for b, v in engine.spec.bases.items() if v.system_id == system))
    assert result.summary["strategy"] in ("transitivity", "forward-chain")
    assert "B5" not in result.proof.dependencies


@pytest.mark.parametrize("system,goal", [
    ("S1", "(a & (b & (c & d))) strictif d"),
    ("S1", "((Delta & q) & r) strictif q"),
    ("S2", "<>(u & ((v & w) & z)) strictif <>w"),
    ("S3", "((a | b) strictif (c & d)) strictif (<><>(a | b) strictif <><>(c & d))"),
    ("S4", "<><>((a & (x | y)) & z) strictif <>(x | y)"),
    ("S5", "<><>((a & b) & c) strictif ~<>~<>b"),
])
def test_variants(engine, system, goal):
    r = engine.prove(goal, system, policy=NO, config=SearchConfig(direct=False, exact=False))
    assert_native(engine, r, parse_formula(goal), system, r.summary["basis_id"])


@pytest.mark.parametrize("a,b", [(x, q), (q, p), (Poss(p), r), (I(q, p), y), (x, x)])
def test_simultaneous(engine, a, b):
    pattern = I(p, I(q, p))
    assert match(pattern, I(a, I(b, a)), {"p", "q"}) == {"p": a, "q": b}
    assert match(I(p, p), I(p, q), {"p"}) is None
    assert match(p, q, set()) is None
    goal = I(a, a)
    result = engine.prove(goal, "S1", config=SearchConfig(exact=False))
    c = assert_native(engine, result, goal, "S1", "S1_B1_B7")
    assert c.nodes[c.root].justification.kind == "Sa"


def test_different_proofs(engine):
    goal = I(Neg(Poss(p)), Neg(p))
    assert len([e for e in entries("S1_B1_B7") if e.goal == goal]) == 2
    for policy, expected in [(NO, False), (Policy(), True), (Policy(require={"B5"}), True)]:
        result = engine.prove(goal, "S1", policy=policy)
        assert_native(engine, result, goal, "S1", "S1_B1_B7")
        assert ("B5" in result.proof.dependencies) == expected
    pair = engine.prove(And(goal, goal), "S1", policy=Policy(require={"B5"}))
    assert "B5" in pair.proof.dependencies
