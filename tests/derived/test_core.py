import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from lewis_prover.derived import Core, Policy, PolicyError, Ref, TargetError
from lewis_prover.errors import CertificateValidationError
from lewis_prover.kernel import check_certificate
from lewis_prover.syntax import (
    And, Atom, EquivS, Neg, Or, Poss, StrictImp as I, parse_formula,
)

C = Path(__file__).resolve().parents[2] / "proofs/historical"
p, q, r = map(Atom, "pqr")
NO = Policy(forbid=frozenset({"B5"}))
A7 = I(Neg(Poss(p)), Neg(p))


def raw(i):
    return (C / "s1" / f"S1-{i:03}.json").read_bytes()


@pytest.mark.parametrize("order", [(7, 10), (10, 7)])
def test_identity(s, order):
    roots = {i: s.import_bytes(raw(i), goal=A7) for i in order}
    a, b = roots[7], roots[10]
    for x, y in [(a, b), (s.sa(a, p=q), s.sa(b, p=q)), (s.sa(a, p=q), s.sa(b, p=And(p, q)))]:
        joint = s.export(s.ad(x, y), And(x.formula, y.formula))
        c = joint.checked.certificate
        assert c.nodes[c.root].justification.parents == (joint.ids[x], joint.ids[y])
        for ref, index in [(x, 7), (y, 10)]:
            result = s.export(ref, ref.formula)
            assert len(result.ids) == (37 if index == 7 else 50) + (ref is not roots[index])
            assert ("B5" in result.dependencies) == (index == 7)
            pending, seen, deps = [joint.ids[ref]], set(), set()
            while pending:
                key = pending.pop()
                if key not in seen:
                    seen.add(key)
                    j = c.nodes[key].justification
                    if j.kind == "postulate_instance":
                        deps.add(j.schema_id)
                    else:
                        pending.extend(j.parents)
            assert deps == result.dependencies
    with pytest.raises(PolicyError):
        s.export(a, A7, policy=NO)
    with pytest.raises(PolicyError):
        s.export(b, A7, policy=Policy(require=frozenset({"B5"})))
    assert len(s.export(b, A7, policy=NO).ids) == 50


@pytest.mark.parametrize("x,y,z", [
    (p, q, r), (Neg(Poss(q)), And(p, q), I(p, q)),
    (Or(p, q), EquivS(p, q), Poss(q)), (I(p, q), I(p, q), p),
])
@pytest.mark.parametrize("reduced", [None, C])
def test_closed(s, x, y, z, reduced):
    assoc = EquivS(And(And(x, y), z), And(x, And(y, z)))
    assert s.export(s.associate(x, y, z), assoc).dependencies == {"B1", "B4"}
    policy = NO if reduced else Policy(require=frozenset({"B5"}))
    cp = EquivS(I(x, y), I(Neg(y), Neg(x)))
    s.export(s.contraposition(x, y, reduced=reduced), cp, policy=policy)
    rot = EquivS(I(And(x, y), z), I(And(y, Neg(z)), Neg(x)))
    result = s.export(s.rotate(x, y, z, reduced=reduced), rot, policy=policy)
    for line in result.text.splitlines()[1:-1]:
        key = json.loads(line.split("[id=")[1][:-1])
        assert parse_formula(line.split(". ", 1)[1].split("    ")[0]) == (
            result.checked.certificate.nodes[key].conclusion)
    h = s.postulate("B2", P=x, Q=y)
    k = s.contrapose(h, reduced=reduced)
    s.export(k, I(Neg(x), Neg(And(x, y))), policy=policy)
    s.export(s.uncontrapose(k, reduced=reduced), I(And(x, y), x), policy=policy)
    eq = s.commute(x, y)
    a, b = And(x, y), And(y, x)
    ctx = Or(a, a)
    t = s.congruence(eq, ctx, "left")
    s.export(t, EquivS(ctx, Or(b, a)))
    u = s.sb(eq, t, "right", "right")
    s.export(u, EquivS(ctx, Or(b, b)))
    s.export(s.transitive(eq, s.symmetric(eq)), EquivS(a, a))


def test_operations(s):
    a, b = And(p, q), And(q, p)
    e = s.commute(p, q)
    f, g = s.directions(e)
    s.export(s.chain(f, g, f), I(a, b))
    s.export(s.sa(f, p=q, q=p), I(b, a))
    s.export(s.sa(f, p=a), I(And(a, q), And(q, a)))
    s.export(s.sb(e, f, "right", reverse=True), I(a, a))
    t = s.identity(Or(p, q))
    exp = s.convert(t, "DEF_OR", "expand", "right")
    s.export(s.convert(exp, "DEF_OR", "contract", "right"), I(Or(p, q), Or(p, q)))
    pair = s.convert(e, "DEF_EQUIV_S", "expand")
    for failure in (lambda: s.sa(f), lambda: s.sa(f, P=q), lambda: s.sa(f, r=q),
                    lambda: s.postulate("B1", P=p), lambda: s.postulate("B1", P=p, Q=q, R=r),
                    lambda: s.sb(pair, f, "left"), lambda: s.sb(f, f, "left"),
                    lambda: s.sb(e, f, "right"), lambda: s.sb(e, f, "arg"),
                    lambda: s.chain(f, f), lambda: s.smp(g, f), lambda: s.smp(f, e),
                    lambda: s.smp(pair, s.identity(e.formula)), lambda: s.postulate("B8", P=p, Q=q)):
        with pytest.raises(ValueError):
            failure()
    for fake in (Core(s.spec, "S1", "S1_B1_B7").identity(p), Ref(p), p, "n01", True, {}):
        with pytest.raises(ValueError):
            s.ad(f, fake)
    with pytest.raises(TargetError):
        s.export(f, I(b, a))
    s.export(f, I(a, b))


def test_boundary(s):
    data = raw(7)
    with pytest.raises(TargetError):
        s.import_bytes(data, proof_id="S1-010")
    with pytest.raises(TargetError):
        s.import_bytes(data, goal=p)
    with pytest.raises(TargetError):
        s.import_bytes((C / "s2/S2-001.json").read_bytes())
    doc = json.loads(data)
    doc["nodes"]["extra"] = doc["nodes"]["n01"]
    with pytest.raises(CertificateValidationError, match="outside"):
        s.import_bytes(json.dumps(doc).encode())
    with pytest.raises(CertificateValidationError) as err:
        s.import_bytes(data.replace(b'"kind":', b'"kind":"Ad","kind":', 1))
    assert err.value.detail_code == "DuplicateCertificateKeyError"
    out = json.loads(s.export(s.identity(p), I(p, p)).raw)
    out["nodes"]["n000001"]["conclusion"] = q.to_ast()
    with pytest.raises(CertificateValidationError) as err:
        check_certificate(json.dumps(out).encode(), s.spec)
    assert err.value.detail_code == "CONCLUSION_MISMATCH"


def test_deep(s):
    t = s.identity(p)
    for _ in range(1200):
        t = s.sa(t, p=p)
    u = s.export(s.ad(t, t), And(I(p, p), I(p, p)))
    assert len(u.ids) == 1206
    c = u.checked.certificate
    assert c.nodes[c.root].justification.parents == (u.ids[t], u.ids[t])
    assert s.import_bytes(u.raw).formula == c.goal


def test_cli(tmp_path):
    for seed in ("1", "87"):
        out = tmp_path / seed
        cmd = [sys.executable, "-m", "lewis_prover.derived", "12.6", "~<>q", "p&q", "p",
               "--no-b5", "--output", str(out)]
        subprocess.run(cmd, env=dict(os.environ, PYTHONHASHSEED=seed), check=True)
        subprocess.run([sys.executable, "-m", "lewis_prover", "verify", out / "proof.json"],
                       check=True)
        assert subprocess.run(cmd).returncode
    for name in ("proof.json", "proof.txt", "summary.json"):
        assert (tmp_path / "1" / name).read_bytes() == (tmp_path / "87" / name).read_bytes()
