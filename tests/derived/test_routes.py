import json
from pathlib import Path

import pytest

from lewis_prover.derived import Modal, Policy, PolicyError, TargetError
from lewis_prover.derived.modal import ALT, PRIMARY, ROUTES, S1, S2, S3, S4, replay_path
from lewis_prover.errors import CertificateValidationError
from lewis_prover.kernel import check_certificate
from lewis_prover.syntax import And, Atom, Poss

C = Path("proofs/historical")
p, q = Atom("p"), Atom("q")


def raw(name):
    return (C / name[:2].lower() / (name + ".json")).read_bytes()


def session(spec, basis):
    return Modal(spec, basis[:2], basis, C)


@pytest.mark.parametrize("dest", [PRIMARY, ALT])
@pytest.mark.parametrize("name", ["S1-009", "S2-001", "S3-001", "monotone", "dual"])
def test_path(spec, name, dest):
    path = (S1, S2, S3, S4, dest)
    if name.startswith("S"):
        data = raw(name)
    else:
        s = session(spec, S3)
        h = s.monotone(p, q, dual=name == "dual")
        data = s.export(h, h.formula).raw
    src = check_certificate(data, spec).certificate
    path = path[path.index(src.basis_id):]
    runs = replay_path(spec, C, data, path, policy=Policy(forbid={"B5", "A8", "B8"}))
    assert len(runs) == len(path) - 1
    for basis, run in zip(path[1:], runs):
        dst = check_certificate(run.result.raw, spec).certificate
        assert dst.goal == src.goal and dst.basis_id == basis
        assert set(run.mapping) == set(src.nodes)
        assert run.mapping[src.root] == dst.root
        assert "B5" not in run.result.dependencies
        for key, node in src.nodes.items():
            assert dst.nodes[run.mapping[key]].conclusion == node.conclusion
        src = dst


@pytest.mark.parametrize("path", [(S3,), (S3, PRIMARY), (PRIMARY, ALT, PRIMARY), (S1, "S2")])
def test_bad_path(spec, path):
    with pytest.raises(PolicyError):
        replay_path(spec, C, raw("S3-001"), path)


def test_authorizations(spec):
    for (source, target), keys in ROUTES.items():
        if not keys:
            continue
        s = session(spec, source)
        roots = [s.postulate(key, **(dict(P=p, Q=q) if key in ("A8", "B8") else dict(P=p)))
                 for key in sorted(keys)]
        root = s.ad(*roots) if len(roots) == 2 else roots[0]
        data = s.export(root, root.formula).raw
        out = session(spec, target)
        out.replay(data, source_basis=source, replace=keys)
        for missing in keys:
            with pytest.raises(PolicyError, match=missing):
                out.replay(data, source_basis=source, replace=keys - {missing})
        with pytest.raises(PolicyError, match="unknown"):
            out.replay(data, source_basis=source, replace=keys | {"B50"})


def test_a8_sharing(spec):
    s = session(spec, S3)
    pair = s.ad(s.postulate("A8", P=q, Q=p), s.postulate("A8", P=And(p, q), Q=Poss(p)))
    root = s.ad(pair, pair)
    data = s.export(root, root.formula).raw
    run, = replay_path(spec, C, data, (S3, S4))
    dst = run.result.checked.certificate
    template = check_certificate(Path("proofs/derived/A8.json").read_bytes(), spec).certificate
    assert len(dst.nodes) == len(template.nodes) + 4
    assert len(set(dst.nodes[dst.root].justification.parents)) == 1


def test_recheck_a8(spec, tmp_path):
    target = Modal(spec, "S4", S4, tmp_path / "historical")
    file = tmp_path / "derived/A8.json"
    file.parent.mkdir()
    data = Path("proofs/derived/A8.json").read_bytes()
    file.write_bytes(data)

    def run():
        target.replay(raw("S3-001"), source_basis=S3, replace={"A8"})

    run()
    file.write_bytes(b'{"nodes":{},' + data[1:])
    with pytest.raises(CertificateValidationError):
        run()
    doc = json.loads(data)
    doc["nodes"][doc["root"]]["conclusion"] = p.to_ast()
    file.write_text(json.dumps(doc))
    with pytest.raises(CertificateValidationError):
        run()
    source = session(spec, S3)
    h = source.postulate("A8", P=p, Q=q)
    file.write_bytes(source.export(h, h.formula).raw)
    with pytest.raises(TargetError):
        run()
    file.unlink()
    with pytest.raises(FileNotFoundError):
        run()


def test_mutate_translated_b8(spec):
    run, = replay_path(spec, C, raw("S3-001"), (S3, S4))
    doc = json.loads(run.result.raw)
    for node in doc["nodes"].values():
        old = node["conclusion"]
        node["conclusion"] = Atom("r").to_ast()
        assert old != node["conclusion"]
        with pytest.raises(CertificateValidationError):
            check_certificate(json.dumps(doc).encode(), spec)
        node["conclusion"] = old


def test_kernel_import_isolation():
    import subprocess
    import sys

    subprocess.run([sys.executable, "-c", """
import sys
import lewis_prover.kernel
assert not any(name.startswith(('lewis_prover.derived', 'lewis_prover.bridge'))
               for name in sys.modules)
"""], check=True)
