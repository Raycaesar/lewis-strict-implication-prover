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
from scripts.build_historical_corpus import build

CORPUS = Path(__file__).resolve().parents[2] / "proofs/historical"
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
    "S1-011": "◇p ⥽ ◇◇p",
    "S2-001": "◇(p ∧ q) ⥽ ◇q",
    "S3-001": "◇(p ∧ q) ⥽ ◇p",
    "S4-001": "◇◇p ⥽ ◇p",
    "S4-002": "◇◇p ≡ₛ ◇p",
    "S5-001": "◇p ≡ₛ ∼◇∼◇p",
    "S5-002": "◇p ⥽ ∼◇∼◇p",
    "S5-003": "∼◇∼p ≡ₛ ∼◇∼∼◇∼p",
    "S5-004": "∼◇∼p ⥽ ∼◇∼∼◇∼p",
    "S5-005": "p ⥽ ∼◇∼◇p",
}
BASES = {
    "S1": "S1_B1_B7", "S2": "S2_B1_B8", "S3": "S3_B1_B7_A8",
    "S4": "S4_B1_B7_C10", "S5": "S5_PRIMARY_B1_B7_C11",
}
S5_ALT = "S5_ALT_B1_B7_C10_C12"
DEPENDENCIES = {
    "S1-001": "B2 B3 B6",
    "S1-002": "B2 B3",
    "S1-003": "B1",
    "S1-004": "B1 B2 B3 B5 B6",
    "S1-005": "B1 B2 B3 B4",
    "S1-006": "B1 B2 B3 B4 B7",
    "S1-007": "B1 B2 B3 B4 B5 B6 B7",
    "S1-008": "B1 B2 B3 B4 B5 B6 B7",
    "S1-009": "B1 B2 B3 B6",
    "S1-010": "B1 B2 B3 B4 B6 B7",
    "S1-011": "B1 B2 B3 B4 B6 B7",
    "S2-001": "B1 B8",
    "S3-001": "A8 B1 B2 B3 B6",
    "S4-001": "B1 B2 B3 B6 C10",
    "S4-002": "B1 B2 B3 B4 B6 B7 C10",
    "S5-001": "B1 B2 B3 B4 B7 C11",
    "S5-002": "B1 B2 B3 B4 B6 B7 C10 C12",
    "S5-003": "B1 B2 B3 B4 B6 B7 C11",
    "S5-004": "B1 B2 B3 B4 B6 B7 C11",
    "S5-005": "B1 B2 B3 B4 B6 B7 C11",
}
REDUCED = (
    "S1-009", "S1-010", "S1-011", "S3-001", "S4-001", "S4-002",
    "S5-002", "S5-003", "S5-004", "S5-005",
)
SOURCES = {
    "S1-009": ("MCKINSEY1934", "Theorem 4", [426, 427]),
    "S1-010": ("LL1932", "18.41", [163]),
    "S1-011": ("LL1932", "18.4 at ◇p", [163, 497]),
    "S2-001": ("LL1932", "19.13", [167]),
    "S3-001": ("PARRY1939", "19.01", [137, 138]),
    "S4-001": ("LL1932", "C10.1", [497]),
    "S4-002": ("LL1932", "C10.1", [497]),
    "S5-001": ("LL1932", "C11", [163, 497, 501]),
    "S5-002": ("LL1932", "(14)", [492, 497, 498, 501]),
    "S5-003": ("LL1932", "(12)", [497, 498]),
    "S5-004": ("LL1932", "(12)", [497, 498]),
    "S5-005": ("LL1932", "(13)", [497, 498]),
}


@pytest.fixture(scope="module")
def frozen(repo_root):
    return load_frozen_spec(repo_root)


def directory(key):
    return CORPUS / key.split("-")[0].lower()


def document(key):
    return json.loads((directory(key) / f"{key}.json").read_bytes())


@pytest.fixture(scope="module")
def catalogue():
    result = {}
    for system in BASES:
        entries = json.loads((CORPUS / system.lower() / "catalogue.json").read_bytes())
        assert [entry["id"] for entry in entries] == [k for k in TARGETS if k.startswith(system + "-")]
        result.update({entry["id"]: entry for entry in entries})
    return result


def expected_basis(key):
    return S5_ALT if key == "S5-002" else BASES[key[:2]]


def check_identity(key, proof):
    assert proof.proof_id == key
    assert proof.system == key.split("-")[0]
    assert proof.basis_id == expected_basis(key)
    assert proof.goal == parse_formula(TARGETS[key]), "unexpected theorem"


def check_dependencies(key, proof):
    schemas = {node.justification.schema_id for node in proof.nodes.values()
               if node.justification.kind == "postulate_instance"}
    if key in REDUCED or key == "S5-001":
        assert "B5" not in schemas, "primitive B5 shortcut"
    assert schemas == set(DEPENDENCIES[key].split())
    return schemas


def check_declared_schemas(entry, schemas):
    assert entry["schemas"] == sorted(schemas), "incorrect dependency declaration"


@pytest.mark.parametrize("key", TARGETS)
def test_standalone_proof(key, catalogue, frozen):
    entry = catalogue[key]
    assert entry["certificate"] == f"{key}.json"
    checked = check_certificate((directory(key) / entry["certificate"]).read_bytes(), frozen)
    proof = checked.certificate
    check_identity(key, proof)
    assert proof.system == entry["system"]
    if proof.system == "S1":
        assert entry["minimal_system"] == "S1"
    assert proof.basis_id == entry["basis_id"]
    assert entry["ast"] == proof.goal.to_ast()
    assert entry["formula"] == pretty_formula(proof.goal)
    assert entry["node_count"] == len(proof.nodes)
    assert entry["name"] and entry["reconstruction"] == "modern_native_reconstruction"
    provenance = entry["provenance"]
    if key == "S1-005":
        assert provenance["status"] == "project_auxiliary"
    elif key in SOURCES:
        pages = provenance.get("printed_pages", [provenance.get("printed_page")])
        assert (provenance["source"], provenance["label"], pages) == SOURCES[key]
        status = "attested_statement" if key == "S1-010" else "attested_derivation"
        assert provenance["status"] == status and provenance["note"]
    else:
        assert provenance["status"] == "attested_statement"
        assert provenance["source"] == "LL1932" and provenance["label"] and provenance["printed_page"]
    reasons = [node.justification for node in proof.nodes.values()]
    kinds = {j.kind for j in reasons}
    schemas = check_dependencies(key, proof)
    assert kinds <= set(frozen.canonical_certificate_contract["kinds"])
    check_declared_schemas(entry, schemas)
    assert entry["kinds"] == sorted(kinds)
    assert (render_proof(checked) + "\n").encode() == (directory(key) / f"{key}.txt").read_bytes()


@pytest.mark.parametrize("key", TARGETS)
def test_verifier_cli(repo_root, key, catalogue):
    result = subprocess.run(
        [sys.executable, "-m", "lewis_prover", "verify", directory(key) / f"{key}.json"],
        cwd=repo_root, env={**os.environ, "PYTHONPATH": str(repo_root / "src")},
        capture_output=True, text=True, check=True,
    )
    status, details = result.stdout.splitlines()
    assert status == "VALID_CERTIFICATE"
    assert json.loads(details) == {
        "proof_id": key, "basis_id": expected_basis(key), "system": key[:2],
        "node_count": catalogue[key]["node_count"], "root": document(key)["root"],
    }


def test_regeneration(tmp_path):
    build(tmp_path)
    expected = {p.relative_to(CORPUS): p.read_bytes() for p in CORPUS.rglob("*")
                if p.suffix in {".json", ".txt"}}
    assert {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == expected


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


@pytest.mark.parametrize("key", TARGETS)
def test_valid_but_unintended_theorem(key, frozen):
    data = document(key)
    # Adjoin the theorem to itself. Same proof ID, basis and schema set.
    data["nodes"]["other"] = {
        "conclusion": {"op": "and", "left": data["goal"], "right": data["goal"]},
        "justification": {"kind": "Ad", "parents": [data["root"], data["root"]]},
    }
    data["root"] = "other"
    data["goal"] = data["nodes"]["other"]["conclusion"]
    proof = check_certificate(json.dumps(data).encode(), frozen).certificate
    check_dependencies(key, proof)
    with pytest.raises(AssertionError, match="unexpected theorem"):
        check_identity(key, proof)


def prune_unused(data):
    nodes = data["nodes"]
    # Keep the shared ancestors that other branches still need.
    reachable = {}
    pending = [data["root"]]
    while pending:
        current = pending.pop()
        if current not in reachable:
            reachable[current] = nodes[current]
            pending.extend(nodes[current]["justification"].get("parents", []))
    data["nodes"] = reachable


@pytest.mark.parametrize("key", REDUCED)
def test_kernel_accepts_b5_but_reduced_proof_policy_rejects_it(key, frozen):
    data = document(key)
    nodes = data["nodes"]
    goal = parse_formula("p ⥽ ∼∼p").to_ast()
    step, = [k for k, n in nodes.items() if n["conclusion"] == goal]
    nodes[step]["justification"] = {
        "kind": "postulate_instance", "schema_id": "B5",
        "schema_substitution": {"P": Atom("p").to_ast()},
    }
    prune_unused(data)
    proof = check_certificate(json.dumps(data).encode(), frozen).certificate
    check_identity(key, proof)
    with pytest.raises(AssertionError, match="primitive B5 shortcut"):
        check_dependencies(key, proof)


@pytest.mark.parametrize("key", SOURCES)
def test_inconsistent_basis(key, frozen):
    data = document(key)
    data["basis_id"] = BASES["S1" if data["system"] != "S1" else "S2"]
    reject(data, frozen, None, "invalid_basis")


@pytest.mark.parametrize("key,schema", [
    ("S2-001", "B8"), ("S3-001", "A8"), ("S4-001", "C10"),
    ("S4-002", "C10"), ("S5-001", "C11"),
    ("S5-003", "C11"), ("S5-004", "C11"), ("S5-005", "C11"),
])
def test_extension_forbidden_in_s1(key, schema, frozen):
    data = document(key)
    data.update(system="S1", basis_id=BASES["S1"])
    step, = [k for k, n in data["nodes"].items() if n["justification"].get("schema_id") == schema]
    reject(data, frozen, step, "invalid_postulate_instance", "SCHEMA_ADMISSION")


@pytest.mark.parametrize("key", ["S1-011", "S3-001", "S4-001", "S4-002", "S5-001", "S5-002"])
def test_direct_b8_citation(key, frozen):
    data = document(key)
    env = {"P": Atom("p"), "Q": Atom("q")}
    data["goal"] = instantiate_schema("B8", env, frozen).to_ast()
    data["nodes"] = {data["root"]: {"conclusion": data["goal"], "justification": {
        "kind": "postulate_instance", "schema_id": "B8",
        "schema_substitution": {k: v.to_ast() for k, v in env.items()},
    }}}
    reject(data, frozen, data["root"], "invalid_postulate_instance", "SCHEMA_ADMISSION")


@pytest.mark.parametrize("key", SOURCES)
def test_misdirected_replacement(key, frozen):
    data = document(key)
    step = next(k for k, n in reversed(data["nodes"].items()) if n["justification"]["kind"] == "Sb")
    data["nodes"][step]["justification"]["occurrence_path"] = []
    reject(data, frozen, step, "invalid_Sb", "SB_SOURCE_MATCH")


@pytest.mark.parametrize("key", SOURCES)
def test_altered_substitution(key, frozen):
    data = document(key)
    step = next(k for k, n in data["nodes"].items() if n["justification"]["kind"] == "postulate_instance")
    data["nodes"][step]["justification"]["schema_substitution"]["P"] = Atom("r").to_ast()
    reject(data, frozen, step, "invalid_postulate_instance", "CONCLUSION_MISMATCH")


@pytest.mark.parametrize("schema", ["C10", "C12"])
def test_s5_primary_rejects_alternative_postulates(schema, frozen):
    key = {"C10": "S5-004", "C12": "S5-005"}[schema]
    data = document(key)
    p = Atom("p")
    assert data["goal"] == instantiate_schema(schema, {"P": p}, frozen).to_ast()
    data["nodes"] = {data["root"]: {"conclusion": data["goal"], "justification": {
        "kind": "postulate_instance", "schema_id": schema,
        "schema_substitution": {"P": p.to_ast()},
    }}}
    reject(data, frozen, data["root"], "invalid_postulate_instance", "SCHEMA_ADMISSION")
    data["basis_id"] = S5_ALT
    proof = check_certificate(json.dumps(data).encode(), frozen).certificate
    assert proof.goal == parse_formula(TARGETS[key])


@pytest.mark.parametrize("key", ["S5-001", "S5-003", "S5-004", "S5-005"])
def test_s5_alternative_rejects_c11(key, frozen):
    data = document(key)
    data["basis_id"] = S5_ALT
    step, = [k for k, n in data["nodes"].items() if n["justification"].get("schema_id") == "C11"]
    reject(data, frozen, step, "invalid_postulate_instance", "SCHEMA_ADMISSION")


def test_s5_kernel_accepts_b5_but_corpus_rejects_it(frozen):
    # S5-001 needs no double negation. Adjoin B5 and project the original goal.
    key = "S5-001"
    data = document(key)
    nodes = data["nodes"]
    p = Atom("p")
    goal = parse_formula(TARGETS[key])
    b5 = instantiate_schema("B5", {"P": p}, frozen)
    projection = instantiate_schema("B2", {"P": goal, "Q": b5}, frozen)
    nodes["extra"] = {"conclusion": b5.to_ast(), "justification": {
        "kind": "postulate_instance", "schema_id": "B5", "schema_substitution": {"P": p.to_ast()},
    }}
    nodes["pair"] = {"conclusion": projection.left.to_ast(), "justification": {
        "kind": "Ad", "parents": [data["root"], "extra"],
    }}
    nodes["projection"] = {"conclusion": projection.to_ast(), "justification": {
        "kind": "postulate_instance", "schema_id": "B2",
        "schema_substitution": {"P": goal.to_ast(), "Q": b5.to_ast()},
    }}
    nodes["result"] = {"conclusion": data["goal"], "justification": {
        "kind": "Smp", "parents": ["pair", "projection"],
    }}
    data["root"] = "result"
    proof = check_certificate(json.dumps(data).encode(), frozen).certificate
    check_identity(key, proof)
    with pytest.raises(AssertionError, match="primitive B5 shortcut"):
        check_dependencies(key, proof)


def test_shen_direction_and_final_step(catalogue, frozen):
    data = document("S5-002")
    assert catalogue["S5-002"]["bridge"] == {
        "id": "C10_C12_DERIVE_C11",
        "from_basis_id": "S5_PRIMARY_B1_B7_C11",
        "into_basis_id": S5_ALT,
        "expanded_certificate_basis_id": S5_ALT,
        "recovered_primitive_schemas": ["C11"],
    }
    assert data["basis_id"] == S5_ALT
    assert data["goal"] == instantiate_schema("C11", {"P": Atom("p")}, frozen).to_ast()
    nodes = data["nodes"]
    root = nodes[data["root"]]["justification"]
    assert root["kind"] == "Sb" and root["direction"] == "left_to_right"
    assert root["occurrence_path"] == ["right", "arg", "arg", "arg"]
    eq, instance = (nodes[k] for k in root["parents"])
    assert eq["conclusion"] == parse_formula("◇◇p ≡ₛ ◇p").to_ast()
    assert instance["conclusion"] == parse_formula("◇p ⥽ ∼◇∼◇◇p").to_ast()
    assert instance["justification"] == {
        "kind": "postulate_instance", "schema_id": "C12",
        "schema_substitution": {"P": parse_formula("◇p").to_ast()},
    }


def test_direct_c11_requires_primary_basis(frozen):
    data = document("S5-002")
    data["nodes"] = {data["root"]: {"conclusion": data["goal"], "justification": {
        "kind": "postulate_instance", "schema_id": "C11",
        "schema_substitution": {"P": Atom("p").to_ast()},
    }}}
    reject(data, frozen, data["root"], "invalid_postulate_instance", "SCHEMA_ADMISSION")
    data["basis_id"] = BASES["S5"]
    proof = check_certificate(json.dumps(data).encode(), frozen).certificate
    assert proof.goal == parse_formula(TARGETS["S5-002"])


def test_shen_expansion_rejected_on_primary_basis(frozen):
    data = document("S5-002")
    data["basis_id"] = BASES["S5"]
    c10, = [k for k, n in data["nodes"].items() if n["justification"].get("schema_id") == "C10"]
    reject(data, frozen, c10, "invalid_postulate_instance", "SCHEMA_ADMISSION")


@pytest.mark.parametrize("side", [0, 1])
def test_shen_implication_cannot_replace_equivalence(side, frozen):
    data = document("S5-002")
    nodes = data["nodes"]
    parents = nodes[data["root"]]["justification"]["parents"]
    pair, = nodes[parents[0]]["justification"]["parents"]
    parents[0] = nodes[pair]["justification"]["parents"][side]
    prune_unused(data)
    reject(data, frozen, data["root"], "invalid_Sb", "SB_EQUIVALENCE_ROOT")


@pytest.mark.parametrize("change", [
    {"direction": "right_to_left"},
    {"occurrence_path": ["right", "arg", "arg"]},
    {"occurrence_path": ["right", "arg", "arg", "arg", "arg"]},
])
def test_shen_wrong_replacement(change, frozen):
    data = document("S5-002")
    data["nodes"][data["root"]]["justification"].update(change)
    reject(data, frozen, data["root"], "invalid_Sb", "SB_SOURCE_MATCH")


def test_shen_forged_dependencies(catalogue, frozen):
    data = document("S5-002")
    proof = check_certificate(json.dumps(data).encode(), frozen).certificate
    actual = check_dependencies("S5-002", proof)
    forged = sorted((actual - {"C12"}) | {"C11"})
    with pytest.raises(AssertionError, match="incorrect dependency declaration"):
        check_declared_schemas({**catalogue["S5-002"], "schemas": forged}, actual)
    data["schemas"] = forged
    reject(data, frozen, None, "closed_world_field_error", "CertificateFieldError")


@pytest.mark.parametrize("key", [k for k in TARGETS if k.startswith("S5-")])
def test_s5_union_basis_is_invalid(key, frozen):
    data = document(key)
    data["basis_id"] = "S5_B1_B7_C10_C11_C12"
    reject(data, frozen, None, "invalid_basis")


@pytest.mark.parametrize("key,schema", [("S5-004", "C10"), ("S5-005", "C12")])
def test_converse_recovery(key, schema, catalogue, frozen):
    data = document(key)
    expected = instantiate_schema(schema, {"P": Atom("p")}, frozen).to_ast()
    assert data["goal"] == data["nodes"][data["root"]]["conclusion"] == expected
    assert catalogue[key]["bridge"] == {
        "id": "C11_DERIVES_C10_C12",
        "from_basis_id": S5_ALT,
        "into_basis_id": BASES["S5"],
        "expanded_certificate_basis_id": data["basis_id"],
        "recovered_primitive_schemas": [schema],
    }


def test_c10_auxiliary_replacements(catalogue):
    assert "bridge" not in catalogue["S5-003"]
    data = document("S5-003")
    nodes = data["nodes"]

    def replacement(step, direction, path):
        reason = nodes[step]["justification"]
        assert reason["kind"] == "Sb" and reason["direction"] == direction
        assert reason["occurrence_path"] == path
        return reason["parents"]

    possible, left = replacement(data["root"], "right_to_left", ["right", "arg", "arg", "arg"])
    same, instance = replacement(left, "right_to_left", ["left"])
    assert same == possible
    assert nodes[instance]["conclusion"] == parse_formula("◇∼◇∼p ≡ₛ ∼◇∼◇∼◇∼p").to_ast()
    assert nodes[possible]["conclusion"] == parse_formula("∼◇∼p ≡ₛ ◇∼◇∼p").to_ast()
    _, nested = replacement(possible, "right_to_left", ["right"])
    _, reflexive = replacement(nested, "left_to_right", ["right", "arg"])
    assert nodes[reflexive]["conclusion"] == parse_formula("∼◇∼p ≡ₛ ∼◇∼p").to_ast()
