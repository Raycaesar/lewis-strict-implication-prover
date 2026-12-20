import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from lewis_prover.derived import Modal, PolicyError
from lewis_prover.derived.modal import S1, S4
from lewis_prover.errors import CertificateValidationError
from lewis_prover.kernel import check_certificate, instantiate_schema
from lewis_prover.syntax import And, Atom, Neg, Poss, StrictImp as I

p, q, r = map(Atom, "pqr")
C = Path("proofs/historical")
A8 = Path("proofs/derived/A8.json")
BASE = {"B1", "B2", "B3", "B4", "B6"}


def n(x):
    return Neg(Poss(Neg(x)))


@pytest.mark.parametrize("x,y", [(p, p), (q, p), (And(p, q), I(q, p))])
def test_compose(spec, x, y):
    s = Modal(spec, "S1", S1, C)
    f = s.feys()
    h = s.postulate("B2", P=x, Q=y)
    k = s.postulate("B2", P=x, Q=x)
    assert s.export(f.compose(h, k), I(And(And(x, y), x), x)).dependencies == BASE
    with pytest.raises(ValueError):
        f.compose(h, s.postulate("B2", P=Neg(x), Q=x))
    with pytest.raises(ValueError):
        f.compose(h, Modal(spec, "S1", S1, C).identity(p))
    with pytest.raises(ValueError):
        f.compose(x, k)
    with pytest.raises(PolicyError):
        f.persistence(I(x, y))
    z = I(And(p, r), q)
    goal = I(And(I(And(x, y), z), n(x)), I(y, z))
    out = s.export(f.lemma(x, y, z), goal)
    assert out.checked.certificate.nodes[out.checked.certificate.root].justification.kind == "Sa"
    assert out.dependencies == BASE


@pytest.mark.parametrize("x,y", [(p, q), (q, p), (p, p), (And(q, p), I(p, q))])
def test_s4(spec, x, y):
    s = Modal(spec, "S4", S4, C)
    f = s.feys()
    with pytest.raises(ValueError):
        f.persistence(And(x, y))
    t = I(x, y)
    s.export(f.persistence(t), I(t, n(t)))
    for name, root in [("A8", f.a8(x, y)), ("B8", f.b8(x, y))]:
        result = s.export(root, instantiate_schema(name, dict(P=x, Q=y), spec))
        assert result.dependencies == BASE | {"C10"}
        if name == "A8" and (x, y) == (p, q):
            assert result.raw == A8.read_bytes()
        with pytest.raises(PolicyError):
            s.postulate(name, P=x, Q=y)


@pytest.mark.parametrize("name,args", [
    ("32.02", "pq"), ("32.12", "pqr"), ("33.11", "p"), ("33.31", "pq"),
    ("33.4", "pqr"), ("G", "pq"), ("A8", "pq"), ("60.43", "pq"), ("B8", "pq"),
])
def test_cli(spec, tmp_path, name, args):
    out = tmp_path / name
    cmd = [sys.executable, "-m", "lewis_prover.derived", name, *args, "--output", out]
    bad = subprocess.run(cmd + ["--goal", "q"], capture_output=True)
    assert bad.returncode and not out.exists()
    for seed in (13, 42) if name == "A8" else (13,):
        target = tmp_path / str(seed)
        subprocess.run(cmd[:-1] + [target, "--no-b5"], check=True,
                       env=dict(os.environ, PYTHONHASHSEED=str(seed)))
        data = (target / "proof.json").read_bytes()
        check_certificate(data, spec)
        if name == "A8":
            assert data == A8.read_bytes()


def test_mutate_each_a8_conclusion(spec):
    raw = A8.read_bytes()
    check_certificate(raw, spec)
    doc = json.loads(raw)
    for node in doc["nodes"].values():
        original = node["conclusion"]
        node["conclusion"] = r.to_ast()
        assert original != node["conclusion"]
        with pytest.raises(CertificateValidationError):
            check_certificate(json.dumps(doc).encode(), spec)
        node["conclusion"] = original
