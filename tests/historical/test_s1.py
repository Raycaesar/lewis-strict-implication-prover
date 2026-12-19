"""Independent targets and adversarial checks against serialized corpus files."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from lewis_prover.errors import CertificateValidationError
from lewis_prover.kernel import check_certificate, instantiate_schema, load_frozen_spec
from lewis_prover.render import render_proof
from lewis_prover.syntax import Atom, parse_formula, pretty_formula
from scripts.build_s1_corpus import build

CORPUS = Path(__file__).resolve().parents[2] / "proofs/historical/s1"
TARGETS = {
    "S1-001": "p ⥽ p",
    "S1-002": "p ≡ₛ (p ∧ p)",
    "S1-003": "(p ∧ q) ≡ₛ (q ∧ p)",
    "S1-004": "p ≡ₛ ∼∼p",
    "S1-005": "((p ∧ q) ∧ p) ≡ₛ (q ∧ p)",
    "S1-006": "∼◇∼p ⥽ p",
    "S1-007": "∼◇p ⥽ ∼p",
    "S1-008": "p ⥽ ◇p",
    "S1-009": "p ⥽ ∼∼p",
    "S1-010": "∼◇p ⥽ ∼p",
}


@pytest.fixture(scope="module")
def frozen(repo_root):
    return load_frozen_spec(repo_root)


def document(key):
    return json.loads((CORPUS / f"{key}.json").read_bytes())


@pytest.fixture(scope="module")
def catalogue():
    entries = json.loads((CORPUS / "catalogue.json").read_bytes())
    assert [entry["id"] for entry in entries] == list(TARGETS)
    return {entry["id"]: entry for entry in entries}


@pytest.mark.parametrize("key", TARGETS)
def test_standalone_proof(key, catalogue, frozen):
    entry = catalogue[key]
    assert entry["certificate"] == f"{key}.json"
    checked = check_certificate((CORPUS / entry["certificate"]).read_bytes(), frozen)
    proof = checked.certificate
    assert proof.proof_id == key
    assert proof.system == entry["minimal_system"] == "S1"
    assert proof.basis_id == entry["basis_id"] == "S1_B1_B7"
    assert proof.goal == parse_formula(TARGETS[key])
    assert entry["ast"] == proof.goal.to_ast()
    assert entry["formula"] == pretty_formula(proof.goal)
    assert entry["node_count"] == len(proof.nodes)
    assert entry["name"] and entry["reconstruction"] == "modern_native_reconstruction"
    provenance = entry["provenance"]
    if key == "S1-005":
        assert provenance["status"] == "project_auxiliary"
    elif key == "S1-009":
        assert provenance["status"] == "attested_derivation"
        assert provenance["source"] == "MCKINSEY1934"
        assert provenance["printed_pages"] == [426, 427] and provenance["label"] == "Theorem 4"
    else:
        assert provenance["status"] == "attested_statement"
        assert provenance["source"] == "LL1932" and provenance["label"] and provenance["printed_page"]
    reasons = [node.justification for node in proof.nodes.values()]
    kinds = {j.kind for j in reasons}
    schemas = {j.schema_id for j in reasons if j.kind == "postulate_instance"}
    assert kinds <= set(frozen.canonical_certificate_contract["kinds"])
    assert schemas and schemas <= {f"B{i}" for i in range(1, 8)}
    assert entry["schemas"] == sorted(schemas)
    assert entry["kinds"] == sorted(kinds)
    assert (render_proof(checked) + "\n").encode() == (CORPUS / f"{key}.txt").read_bytes()


@pytest.mark.parametrize("key", TARGETS)
def test_verifier_cli(repo_root, key, catalogue):
    result = subprocess.run(
        [sys.executable, "-m", "lewis_prover", "verify", CORPUS / f"{key}.json"],
        cwd=repo_root, env={**os.environ, "PYTHONPATH": str(repo_root / "src")},
        capture_output=True, text=True, check=True,
    )
    status, details = result.stdout.splitlines()
    assert status == "VALID_CERTIFICATE"
    assert json.loads(details) == {
        "proof_id": key, "basis_id": "S1_B1_B7", "system": "S1",
        "node_count": catalogue[key]["node_count"], "root": document(key)["root"],
    }


def test_regeneration(tmp_path):
    build(tmp_path)
    expected = {p.name: p.read_bytes() for p in CORPUS.iterdir() if p.suffix in {".json", ".txt"}}
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == expected


def reject(data, frozen, node_id, code, detail=None):
    with pytest.raises(CertificateValidationError) as caught:
        check_certificate(json.dumps(data).encode(), frozen)
    error = caught.value
    assert (error.node_id, error.code) == (node_id, code)
    if detail:
        assert error.detail_code == detail


@pytest.mark.parametrize("key,node_id", [
    (key, node_id) for key in TARGETS for node_id in document(key)["nodes"]
])
def test_reject_each_changed_conclusion(key, node_id, frozen):
    data = document(key)
    node = data["nodes"][node_id]
    node["conclusion"] = {"op": "neg", "arg": node["conclusion"]}
    if node_id == data["root"]:
        data["goal"] = node["conclusion"]
    reject(data, frozen, node_id, "invalid_" + node["justification"]["kind"], "CONCLUSION_MISMATCH")


@pytest.mark.parametrize("schema", ["A7", "B8", "A8"])
def test_reject_nonprimitive(schema, frozen):
    data = document("S1-007")
    goal = data["goal"]
    env = {"P": Atom("p")}
    if schema != "A7":
        env["Q"] = Atom("q")
        goal = instantiate_schema(schema, env, frozen).to_ast()
    data["goal"] = goal
    data["nodes"] = {data["root"]: {"conclusion": goal, "justification": {
        "kind": "postulate_instance", "schema_id": schema,
        "schema_substitution": {k: v.to_ast() for k, v in env.items()},
    }}}
    reject(data, frozen, data["root"], "invalid_postulate_instance", "SCHEMA_ADMISSION")


def test_wrong_schema_substitution(frozen):
    data = document("S1-001")
    data["nodes"]["n02"]["justification"]["schema_substitution"]["Q"] = Atom("q").to_ast()
    reject(data, frozen, "n02", "invalid_postulate_instance", "CONCLUSION_MISMATCH")


def test_nonuniform_sa(frozen):
    data = document("S1-004")
    data["nodes"]["n12"]["conclusion"]["right"] = Atom("p").to_ast()
    reject(data, frozen, "n12", "invalid_Sa", "CONCLUSION_MISMATCH")


def test_reverse_ad(frozen):
    data = document("S1-001")
    data["nodes"]["n03"]["justification"]["parents"].reverse()
    reject(data, frozen, "n03", "invalid_Ad", "CONCLUSION_MISMATCH")


def test_wrong_smp_antecedent(frozen):
    data = document("S1-001")
    nodes = data["nodes"]
    nodes["n05"]["justification"]["parents"][0] = "n01"
    # Prune the displaced antecedent so the graph still passes reachability.
    del nodes["n03"], nodes["n02"]
    reject(data, frozen, "n05", "invalid_Smp", "SMP_ANTECEDENT")


@pytest.mark.parametrize("change,detail", [
    ({"direction": "right_to_left"}, "SB_SOURCE_MATCH"),
    ({"occurrence_path": ["arg"]}, "SB_SOURCE_MATCH"),
    ({"parents": ["n13", "n06"]}, "SB_EQUIVALENCE_ROOT"),
])
def test_invalid_sb(change, detail, frozen):
    data = document("S1-004")
    data["nodes"]["n14"]["justification"].update(change)
    reject(data, frozen, "n14", "invalid_Sb", detail)


def test_invalid_contraction(frozen):
    data = document("S1-002")
    data["nodes"][data["root"]]["justification"]["definition_id"] = "DEF_STRICT_IMP"
    reject(data, frozen, data["root"], "invalid_definition_conversion", "DEFINITION_CONVERSION")


@pytest.mark.parametrize("code,node_id", [
    ("missing_parent", "n05"), ("cycle", "n05"),
    ("unreachable_node", "unused"), ("root_goal_mismatch", "n05"),
])
def test_graph_and_goal(code, node_id, frozen):
    data = document("S1-001")
    nodes = data["nodes"]
    if code == "unreachable_node":
        nodes["unused"] = nodes["n01"]
    elif code == "root_goal_mismatch":
        data["goal"] = nodes["n01"]["conclusion"]
    else:
        nodes["n05"]["justification"]["parents"][0] = "n05" if code == "cycle" else "absent"
    reject(data, frozen, node_id, code)


def test_sb_requires_surface_equivalence(frozen):
    data = document("S1-005")
    nodes = data["nodes"]
    # Supply the two implications just before contraction. Other consumers
    # still need the contracted equivalence, keeping both nodes reachable.
    step = next(n for n in nodes if nodes[n]["justification"]["kind"] == "Sb")
    parents = nodes[step]["justification"]["parents"]
    parents[0] = nodes[parents[0]]["justification"]["parents"][0]
    reject(data, frozen, step, "invalid_Sb", "SB_EQUIVALENCE_ROOT")
