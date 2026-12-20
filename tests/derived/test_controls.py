"""Negative controls keep delivery errors separate from M1 failures."""

import json
from pathlib import Path

import pytest

from lewis_prover.derived import Modal, Policy, PolicyError, TargetError
from lewis_prover.derived.modal import ALT, PRIMARY
from lewis_prover.errors import CertificateValidationError
from lewis_prover.kernel import check_certificate, resolve_occurrence
from lewis_prover.syntax import Atom, EquivS, Neg, Poss, StrictImp

C = Path(__file__).resolve().parents[2] / "proofs/historical"
p, q = Atom("p"), Atom("q")


@pytest.mark.parametrize("fault", ["n41", "n67", "direction", "path"])
def test_shen(spec, fault):
    data = (C / "s5/S5-002.json").read_bytes()
    c = check_certificate(data, spec).certificate
    a, b = Poss(Poss(p)), Poss(p)
    assert c.nodes["n41"].conclusion == StrictImp(a, b)
    assert c.nodes["n67"].conclusion == StrictImp(b, a)
    assert c.nodes["n68"].justification.parents == ("n41", "n67")
    assert c.nodes["n68"].justification.kind == "Ad"
    assert c.nodes["n69"].conclusion == EquivS(a, b)
    conv = c.nodes["n69"].justification
    assert (conv.definition_id, conv.direction, conv.parents) == ("DEF_EQUIV_S", "contract", ("n68",))
    j = c.nodes["n70"].justification
    assert j.schema_id == "C12" and j.schema_substitution == {"P": b}
    doc = json.loads(data)
    sb = doc["nodes"]["n71"]["justification"]
    assert sb == dict(kind="Sb", parents=["n69", "n70"], direction="left_to_right",
                      occurrence_path=["right", "arg", "arg", "arg"])
    assert resolve_occurrence(c.nodes["n70"].conclusion, sb["occurrence_path"], spec) == a
    if fault.startswith("n"):
        sb["parents"][0] = fault
        live, todo = {}, ["n71"]
        while todo:
            key = todo.pop()
            if key not in live:
                live[key] = doc["nodes"][key]
                todo.extend(live[key]["justification"].get("parents", []))
        doc["nodes"] = live
        expected = "SB_EQUIVALENCE_ROOT"
    else:
        if fault == "direction":
            sb["direction"] = "right_to_left"
        else:
            sb["occurrence_path"].pop()
        expected = "SB_SOURCE_MATCH"
    with pytest.raises(CertificateValidationError) as err:
        check_certificate(json.dumps(doc).encode(), spec)
    assert (err.value.node_id, err.value.detail_code) == ("n71", expected)


def test_delivery(spec):
    s = Modal(spec, "S5", PRIMARY, C)
    root = s.bridge("C12")
    expected = StrictImp(q, Neg(Poss(Neg(Poss(q)))))
    with pytest.raises(TargetError):
        s.export(root, expected)
    s.export(s.sa(root, p=q), expected)
    shortcut = s.chain(s.possible(q, reduced=False), s.s5("C11", q))
    checked = s.export(shortcut, expected)
    assert "B5" in checked.dependencies
    with pytest.raises(PolicyError):
        s.export(shortcut, expected, policy=Policy(forbid=frozenset({"B5"})))
    doc = json.loads(checked.raw)
    doc["system"] = "S4"
    with pytest.raises(CertificateValidationError) as err:
        check_certificate(json.dumps(doc).encode(), spec)
    assert err.value.code == "invalid_basis"
    with pytest.raises(PolicyError):
        Modal(spec, "S5", ALT, C).bridge("C10")
