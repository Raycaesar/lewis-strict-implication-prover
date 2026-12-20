"""Untrusted, fixed S1 constructions. Check every exported document with M1."""

import argparse
import json
from pathlib import Path

from lewis_prover.kernel import (
    check_certificate, convert_definition, instantiate_schema, load_frozen_spec,
    replace_occurrence, substitute_atoms,
)
from lewis_prover.render import render_proof
from lewis_prover.syntax import And, Atom, Neg, Poss, StrictImp, pretty_formula

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "proofs/historical/s1"


def ast_map(values):
    return {key: value.to_ast() for key, value in values.items()}


class Construction:
    """Keep one recipe per surface formula and export only a goal's ancestors."""

    def __init__(self, spec, basis_id="S1_B1_B7"):
        self.spec = spec
        self.basis = spec.bases[basis_id]
        self.steps = {}

    def add(self, formula, kind, *parents, **fields):
        self.steps.setdefault(formula, (parents, {"kind": kind, **fields}))
        return formula

    def postulate(self, schema, **values):
        return self.add(instantiate_schema(schema, values, self.spec), "postulate_instance",
                        schema_id=schema, schema_substitution=ast_map(values))

    def ad(self, a, b):
        return self.add(And(a, b), "Ad", a, b)

    def sa(self, source, **values):
        return self.add(substitute_atoms(source, values, self.spec), "Sa", source,
                        atom_substitution=ast_map(values))

    def sb(self, equivalence, target, *path, reverse=False):
        replacement = equivalence.left if reverse else equivalence.right
        result = replace_occurrence(target, path, replacement, self.spec)
        return self.add(result, "Sb", equivalence, target, occurrence_path=path,
                        direction="right_to_left" if reverse else "left_to_right")

    def convert(self, source, definition, direction, *path):
        result = convert_definition(source, definition, direction, path, self.spec)
        return self.add(result, "definition_conversion", source, definition_id=definition,
                        direction=direction, occurrence_path=path)

    def equivalence(self, forward, backward):
        return self.convert(self.ad(forward, backward), "DEF_EQUIV_S", "contract")

    def certificate(self, proof_id, goal):
        ids = {}
        nodes = {}

        def emit(formula):
            if formula not in ids:
                parents, reason = self.steps[formula]
                justification = reason.copy()
                if parents:
                    justification["parents"] = [emit(parent) for parent in parents]
                key = f"n{len(nodes) + 1:02}"
                ids[formula] = key
                nodes[key] = {"conclusion": formula.to_ast(), "justification": justification}
            return ids[formula]

        return {"proof_id": proof_id, "system": self.basis.system_id,
                "basis_id": self.basis.basis_id,
                "goal": goal.to_ast(), "root": emit(goal), "nodes": nodes}


def commutativity(c):
    p, q = Atom("p"), Atom("q")
    return c.equivalence(c.postulate("B1", P=p, Q=q), c.postulate("B1", P=q, Q=p))


def preliminaries(c):
    """McKinsey Theorems 1–3 and the idempotence used for A7."""
    p = Atom("p")
    pp = And(p, p)
    strict = "DEF_STRICT_IMP"
    b = c.postulate

    duplicate = b("B3", P=p)
    project = b("B2", P=p, Q=p)
    pair = c.ad(duplicate, project)
    transitivity = b("B6", P=p, Q=pp, R=p)
    reflexive = c.add(StrictImp(p, p), "Smp", pair, transitivity)
    idem = c.equivalence(duplicate, project)
    commute = commutativity(c)

    x = Neg(p)
    expanded = c.convert(c.sa(reflexive, p=x), strict, "expand")
    swapped = c.sb(c.sa(commute, p=x, q=Neg(x)), expanded, "arg", "arg")
    elimination = c.convert(swapped, strict, "contract")
    return reflexive, idem, commute, elimination


def mckinsey(c, reflexive, commute, elimination):
    """Theorem 4, printed pp. 426–427. No B5 postulate in this construction."""
    p = Atom("p")
    x = Neg(p)
    xx = Neg(x)
    xxxx = Neg(Neg(xx))
    strict = "DEF_STRICT_IMP"

    pair = c.ad(c.sa(elimination, p=xx), elimination)
    chain = c.postulate("B6", P=xxxx, Q=xx, R=p)
    four = c.add(StrictImp(xxxx, p), "Smp", pair, chain)
    expanded = c.convert(four, strict, "expand")
    swapped = c.sb(c.sa(commute, p=xxxx, q=x), expanded, "arg", "arg")
    forward = c.convert(swapped, strict, "contract")
    odd = c.equivalence(forward, c.sa(elimination, p=x))

    identity = c.convert(reflexive, strict, "expand")
    replaced = c.sb(odd, identity, "arg", "arg", "right")
    return c.convert(replaced, strict, "contract")


def actuality(c, idem, commute):
    p, q = Atom("p"), Atom("q")
    x, pq = Neg(p), And(p, q)
    strict = "DEF_STRICT_IMP"
    b = c.postulate

    # B4 gives (pp)q ⥽ p(pq). Change the antecedent twice, then the consequent.
    forward = c.sb(commute, b("B2", P=pq, Q=p), "right")
    back = c.sb(idem, b("B4", P=p, Q=p, R=q), "left", "left", reverse=True)
    back = c.sb(commute, back, "left")
    back = c.sb(c.sa(commute, q=pq), back, "right")
    repeated = c.equivalence(forward, back)

    # Fold the repeated X in the expansion of B7, then expose Y's inner XX.
    y = StrictImp(x, p)
    expanded = c.convert(b("B7", P=x, Q=p), strict, "expand")
    reduced = c.sb(c.sa(repeated, p=x, q=y), expanded, "arg", "arg")
    detached_form = c.convert(reduced, strict, "contract")
    exposed = c.convert(detached_form, strict, "expand", "left")
    actual = c.sb(c.sa(idem, p=x), exposed, "left", "arg", "arg", reverse=True)
    return repeated, actual


def historical_a7(c, actual, double):
    return c.sb(double, c.sa(actual, p=Neg(Atom("p"))), "left", "arg", "arg", reverse=True)


def possibility(c, a7, commute, double):
    strict = "DEF_STRICT_IMP"
    expanded = c.convert(a7, strict, "expand")
    swap = c.sa(commute, p=a7.left, q=Neg(a7.right))
    swapped = c.sb(swap, expanded, "arg", "arg")
    reduced = c.sb(double, swapped, "arg", "arg", "left", reverse=True)
    return c.convert(reduced, strict, "contract")


def reduced_possibility(c):
    """Recover 18.4 from A7 without primitive B5."""
    identity, idem, commute, elimination = preliminaries(c)
    introduction = mckinsey(c, identity, commute, elimination)
    double = c.equivalence(introduction, elimination)
    _, actual = actuality(c, idem, commute)
    a7 = historical_a7(c, actual, double)
    return introduction, a7, possibility(c, a7, commute, double)


def reduced_theorems(c):
    introduction, a7, first = reduced_possibility(c)
    return introduction, a7, c.sa(first, p=Poss(Atom("p")))


def theorems(c):
    p = Atom("p")
    reflexive, idem, commute, elimination = preliminaries(c)
    double = c.equivalence(c.postulate("B5", P=p), elimination)
    repeated, actual = actuality(c, idem, commute)
    a7 = historical_a7(c, actual, double)
    possible = possibility(c, a7, commute, double)

    # Printed loci identify statements. All proof recipes above are modern.
    return {
        "S1-001": ("Reflexivity of strict implication", reflexive, 127, "12.1"),
        "S1-002": ("Idempotence of conjunction", idem, 132, "12.7"),
        "S1-003": ("Commutativity of conjunction", commute, 128, "12.15"),
        "S1-004": ("Double-negation equivalence", double, 130, "12.3"),
        "S1-005": ("Repeated-factor elimination", repeated, None, None),
        "S1-006": ("Actuality principle", actual, 163, "18.42"),
        "S1-007": ("Historical A7", a7, 163, "18.41"),
        "S1-008": ("Possibility introduction", possible, 163, "18.4"),
    }


def serialize(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def export(output, construction, key, name, goal, provenance):
    payload = serialize(construction.certificate(key, goal))
    checked = check_certificate(payload, construction.spec)
    nodes = checked.certificate.nodes
    reasons = [node.justification for node in nodes.values()]
    certificate = f"{key}.json"
    output.mkdir(parents=True, exist_ok=True)
    (output / certificate).write_bytes(payload)
    (output / f"{key}.txt").write_bytes((render_proof(checked) + "\n").encode())
    return {
        "id": key, "name": name, "formula": pretty_formula(goal), "ast": goal.to_ast(),
        "system": checked.certificate.system, "basis_id": checked.certificate.basis_id,
        **({"minimal_system": "S1"} if checked.certificate.system == "S1" else {}),
        "certificate": certificate, "node_count": len(nodes),
        "schemas": sorted({j.schema_id for j in reasons if j.kind == "postulate_instance"}),
        "kinds": sorted({j.kind for j in reasons}),
        "provenance": provenance, "reconstruction": "modern_native_reconstruction",
    }


def build(output):
    spec = load_frozen_spec(ROOT)
    construction = Construction(spec)
    catalogue = []
    for key, (name, goal, page, label) in theorems(construction).items():
        provenance = {"status": "project_auxiliary", "historical_attribution": "pending"}
        if label:
            provenance = {"status": "attested_statement", "source": "LL1932",
                          "printed_page": page, "label": label}
        if key == "S1-007":
            provenance["also"] = "LL1932 Appendix II p. 493 A7. See PARRY1939 pp. 137–138."
        catalogue.append(export(output, construction, key, name, goal, provenance))

    # Separate recipe maps because the same formula has two derivations.
    reduced = Construction(spec)
    introduction, a7, iteration = reduced_theorems(reduced)
    catalogue.append(export(output, reduced, "S1-009", "McKinsey’s reduction of B5", introduction, {
        "status": "attested_derivation", "source": "MCKINSEY1934",
        "printed_pages": [426, 427], "label": "Theorem 4",
        "note": "Theorems 1–3 supply reflexivity, commutativity and double-negation elimination.",
    }))
    catalogue.append(export(output, reduced, "S1-010", "Historical A7 without primitive B5", a7, {
        "status": "attested_statement", "source": "LL1932", "printed_page": 163, "label": "18.41",
        "also": "LL1932 Appendix II p. 493 A7.",
        "note": "Alternative to S1-007 using McKinsey Theorem 4 (pp. 426–427) for B5.",
    }))
    catalogue.append(export(output, reduced, "S1-011", "Iteration of possibility", iteration, {
        "status": "attested_derivation", "source": "LL1932", "printed_pages": [163, 497],
        "label": "18.4 at ◇p",
        "note": "The converse of C10.1 already holds in S1. Recover 18.4 from the B5-free A7 proof.",
    }))
    (output / "catalogue.json").write_bytes(serialize(catalogue))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CORPUS)
    build(parser.parse_args().output)
