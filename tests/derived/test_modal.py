import json
from pathlib import Path

import pytest

from lewis_prover.derived import Modal, Policy, PolicyError, TargetError
from lewis_prover.derived.modal import ALT, PRIMARY, S1, S2, S3, S4
from lewis_prover.errors import CertificateValidationError
from lewis_prover.kernel import PostulateInstance, check_certificate, instantiate_schema
from lewis_prover.syntax import And, Atom, EquivS, Neg, Or, Poss, StrictImp as I

C = Path(__file__).resolve().parents[2] / "proofs/historical"
p, q = Atom("p"), Atom("q")
XS = [q, Neg(Poss(q)), And(p, q), I(p, q), EquivS(q, Poss(p)), Or(Poss(p), Neg(q)), p]
NO = Policy(forbid=frozenset({"B5"}))


def session(spec, basis):
    return Modal(spec, basis[:2], basis, C)


def raw(name):
    return (C / name[:2].lower() / (name + ".json")).read_bytes()


def n(x):
    return Neg(Poss(Neg(x)))


def goal(key, x):
    return {"C10": I(n(x), n(n(x))), "C11": I(Poss(x), n(Poss(x))),
            "C12": I(x, n(Poss(x)))}[key]


@pytest.mark.parametrize("x", XS)
def test_families(spec, x):
    y = p
    s = session(spec, S1)
    s.export(s.actuality(x), I(n(x), x))
    for reduced in (False, True):
        policy = NO if reduced else Policy(require=frozenset({"B5"}))
        s.export(s.a7(x, reduced=reduced), I(Neg(Poss(x)), Neg(x)), policy=policy)
        s.export(s.possible(x, reduced=reduced), I(x, Poss(x)), policy=policy)
    s.export(s.iterate(x), I(Poss(x), Poss(Poss(x))), policy=NO)
    with pytest.raises(PolicyError):
        s.fold(x, 2)
    for basis, must, excluded in [(S2, "B8", "A8"), (S3, "A8", "B8")]:
        s = session(spec, basis)
        policy = Policy(frozenset({must}), frozenset({excluded, "B5"}))
        for right in (True, False):
            target = I(Poss(And(x, y)), Poss(y if right else x))
            s.export(s.projection(x, y, right=right), target, policy=policy)
        if basis == S2:
            with pytest.raises(PolicyError):
                s.monotone(x, y)
    for dual, wrap in [(False, Poss), (True, n)]:
        s.export(s.monotone(x, y, dual=dual), I(I(x, y), I(wrap(x), wrap(y))), policy=policy)
        h = s.postulate("B2", P=x, Q=y)
        result = s.export(s.lift(h, dual=dual), I(wrap(And(x, y)), wrap(x)), policy=policy)
        if not dual:
            historical = s.sa(s.import_bytes(raw("S3-001")), p=x, q=y)
            assert historical.formula == result.checked.certificate.goal
    s = session(spec, S4)
    t = Poss(x)
    for depth in range(1, 6):
        h = s.fold(x, depth)
        out = s.export(h, EquivS(t, Poss(x)), policy=NO)
        if depth == 2:
            assert s.sa(s.import_bytes(raw("S4-002")), p=x).formula == h.formula
            assert out.checked.certificate.nodes[out.ids[h]].justification.direction == "contract"
        if depth == 3:
            ctx = And(t, t)
            s.export(s.congruence(h, ctx, "right"), EquivS(ctx, And(t, Poss(x))))
        t = Poss(t)
    for invalid in (0, -1, True, 1.2):
        with pytest.raises(ValueError):
            s.fold(x, invalid)
    for basis in (PRIMARY, ALT):
        s = session(spec, basis)
        s.export(s.c11_equivalence(x), EquivS(Poss(x), n(Poss(x))), policy=NO)
        result = s.export(s.combined(x), EquivS(Poss(Poss(x)), n(Poss(x))), policy=NO)
        assert result.dependencies <= set(s.basis.schemas)


@pytest.mark.parametrize("key,origin,target", [
    ("C11", PRIMARY, ALT), ("C10", ALT, PRIMARY), ("C12", ALT, PRIMARY)])
@pytest.mark.parametrize("x", XS)
def test_recovery(spec, key, origin, target, x):
    expected = goal(key, x)
    assert instantiate_schema(key, {"P": x}, spec) == expected
    source = session(spec, origin)
    native = source.export(source.postulate(key, P=x), expected)
    assert len(native.ids) == 1
    doc = json.loads(native.raw)
    doc["basis_id"] = target
    with pytest.raises(CertificateValidationError) as err:
        check_certificate(json.dumps(doc).encode(), spec)
    assert err.value.detail_code == "SCHEMA_ADMISSION"
    s = session(spec, target)
    with pytest.raises(PolicyError):
        s.postulate(key, P=x)
    template = s.bridge(key)
    for root in [s.sa(template, p=x), s.s5(key, x)]:
        result = s.export(root, expected, policy=NO)
        assert result.dependencies == {"B1", "B2", "B3", "B4", "B6", "B7"} | (
            {"C11"} if target == PRIMARY else {"C10", "C12"})
    if x not in (p, q, Neg(Poss(q))):
        with pytest.raises(TargetError):
            s.export(s.sa(s.sa(template, p=x), p=x), expected)
    for env in ({}, {"P": x}, {"q": x}):
        with pytest.raises(ValueError):
            s.sa(template, **env)


def transplant(spec, data, basis, replace):
    source = check_certificate(data, spec).certificate
    s = session(spec, basis)
    replay = s.replay(data, source_basis=source.basis_id, replace=frozenset(replace), policy=NO)
    target = check_certificate(replay.result.raw, spec).certificate
    assert (target.system, target.basis_id, target.goal) == (basis[:2], basis, source.goal)
    assert replay.mapping.keys() == source.nodes.keys()
    assert len(set(replay.mapping.values())) == len(source.nodes)
    assert replay.mapping[source.root] == target.root
    for key, node in source.nodes.items():
        other = target.nodes[replay.mapping[key]]
        assert node.conclusion == other.conclusion
        j, k = node.justification, other.justification
        if isinstance(j, PostulateInstance):
            if j.schema_id in s.basis.schemas:
                assert j == k
            else:
                assert k.kind == "Sa"
                assert k.atom_substitution == {a.lower(): b for a, b in j.schema_substitution.items()}
        else:
            assert k.parents == tuple(replay.mapping[parent] for parent in j.parents)
            for attr in ("kind", "direction", "occurrence_path", "atom_substitution", "definition_id"):
                assert getattr(j, attr, None) == getattr(k, attr, None)
    assert replay.result.dependencies <= set(s.basis.schemas)
    return replay.result.raw


@pytest.mark.parametrize("i", range(1, 6))
def test_round_trip(spec, i):
    original = raw(f"S5-00{i}")
    doc = json.loads(original)
    a = doc["basis_id"]
    b = ALT if a == PRIMARY else PRIMARY
    doc["basis_id"] = b
    with pytest.raises(CertificateValidationError) as err:
        check_certificate(json.dumps(doc).encode(), spec)
    assert err.value.detail_code == "SCHEMA_ADMISSION"
    replacements = {PRIMARY: {"C10", "C12"}, ALT: {"C11"}}
    there = transplant(spec, original, b, replacements[b])
    back = transplant(spec, there, a, replacements[a])
    assert json.loads(back)["goal"] == doc["goal"]


def test_one_way(spec):
    transplant(spec, raw("S2-001"), S3, {"B8"})
    transplant(spec, raw("S4-002"), PRIMARY, {"C10"})
    s = session(spec, S4)
    with pytest.raises(PolicyError, match="missing explicit"):
        s.replay(raw("S3-001"), source_basis=S3, replace=frozenset())
    transplant(spec, raw("S3-001"), S4, {"A8"})
    with pytest.raises(PolicyError, match="no template"):
        session(spec, S2).replay(raw("S3-001"), source_basis=S3, replace=frozenset({"A8"}))
    with pytest.raises(PolicyError, match="missing explicit"):
        session(spec, PRIMARY).replay(raw("S4-002"), source_basis=S4, replace=frozenset())
    with pytest.raises(TargetError):
        s.replay(raw("S3-001"), source_basis=S1, replace=frozenset())


def test_repeated(spec):
    s = session(spec, PRIMARY)
    a, b = I(p, q), Or(q, p)
    left, right = s.s5("C11", a), s.s5("C11", b)
    pair = s.ad(left, right)
    g = And(goal("C11", a), goal("C11", b))
    data = s.export(s.ad(pair, pair), And(g, g), proof_id="unrelated").raw
    out = json.loads(transplant(spec, data, ALT, {"C11"}))
    assert len(out["nodes"]) == 71 + 4


def test_no_stale_file(spec, tmp_path):
    s = Modal(spec, "S5", ALT, tmp_path)
    f = tmp_path / "s5/S5-002.json"
    f.parent.mkdir()
    f.write_bytes(raw("S5-002"))
    s.bridge("C11")
    doc = json.loads(f.read_bytes())
    doc["nodes"]["n71"]["justification"]["direction"] = "right_to_left"
    f.write_text(json.dumps(doc))
    with pytest.raises(CertificateValidationError) as err:
        s.bridge("C11")
    assert err.value.detail_code == "SB_SOURCE_MATCH"
    f.unlink()
    with pytest.raises(FileNotFoundError):
        s.bridge("C11")
