"""Regenerate all historical proofs with python -m scripts.build_historical_corpus."""

import argparse
from pathlib import Path

from lewis_prover.kernel import load_frozen_spec
from lewis_prover.syntax import And, Atom, Neg, Poss

from scripts.build_s1_corpus import (
    ROOT, Construction, actuality, build as build_s1, commutativity, export,
    mckinsey, preliminaries, reduced_possibility, reduced_theorems, serialize,
)


def double_negation(c):
    identity, _, commute, elimination = preliminaries(c)
    introduction = mckinsey(c, identity, commute, elimination)
    return identity, commute, c.equivalence(introduction, elimination)


def contrapose_negatives(c, source, commute, double):
    """Expand ∼A ⥽ ∼B and turn ∼◇(∼A ∧ ∼∼B) into ∼◇(B ∧ ∼A)."""
    strict = "DEF_STRICT_IMP"
    expanded = c.convert(source, strict, "expand")
    swap = c.sa(commute, p=source.left, q=Neg(source.right))
    swapped = c.sb(swap, expanded, "arg", "arg")
    cancel = c.sa(double, p=source.right.arg)
    reduced = c.sb(cancel, swapped, "arg", "arg", "left", reverse=True)
    return c.convert(reduced, strict, "contract")


def second_projection(c):
    p, q = Atom("p"), Atom("q")
    exchanged = c.postulate("B8", P=q, Q=p)
    return c.sb(commutativity(c), exchanged, "left", "arg", reverse=True)


def parry(c):
    p, q = Atom("p"), Atom("q")
    projection = c.postulate("B2", P=p, Q=q)
    axiom = c.postulate("A8", P=And(p, q), Q=p)
    negatives = c.add(axiom.right, "Smp", projection, axiom)
    _, commute, double = double_negation(c)
    return contrapose_negatives(c, negatives, commute, double)


def becker(c):
    p = Atom("p")
    _, commute, double = double_negation(c)
    instance = c.postulate("C10", P=Neg(p))
    left = c.sb(double, instance, "left", "arg", "arg", reverse=True)
    inner = c.sb(double, left, "right", "arg", "arg", "arg", "arg", "arg", reverse=True)
    cancel = c.sa(double, p=Poss(p))
    negatives = c.sb(cancel, inner, "right", "arg", "arg", reverse=True)
    return contrapose_negatives(c, negatives, commute, double)


def becker_equivalence(c):
    forward = becker(c)
    _, _, converse = reduced_theorems(c)
    return c.equivalence(forward, converse)


def c11_equivalence(c):
    p = Atom("p")
    _, idem, commute, _ = preliminaries(c)
    _, actual = actuality(c, idem, commute)
    return c.equivalence(c.postulate("C11", P=p), c.sa(actual, p=Poss(p)))


def shen(c):
    """Appendix II (14). Expand both directions of C10.1 in the alternative basis."""
    equivalence = becker_equivalence(c)
    instance = c.postulate("C12", P=Poss(Atom("p")))
    return c.sb(equivalence, instance, "right", "arg", "arg", "arg")


def c10_equivalence(c):
    """Appendix II (12). Replace one occurrence at a time in the C11 equivalence."""
    p = Atom("p")
    z = Neg(Poss(Neg(p)))
    identity, _, double = double_negation(c)
    reflexive = c.sa(c.equivalence(identity, identity), p=z)
    equiv = c11_equivalence(c)
    nested = c.sb(c.sa(equiv, p=Neg(p)), reflexive, "right", "arg")
    possible = c.sb(c.sa(double, p=Poss(z)), nested, "right", reverse=True)
    left = c.sb(possible, c.sa(equiv, p=z), "left", reverse=True)
    return c.sb(possible, left, "right", "arg", "arg", "arg", reverse=True)


def recover_c10(c):
    pair = c.convert(c10_equivalence(c), "DEF_EQUIV_S", "expand")
    projection = c.postulate("B2", P=pair.left, Q=pair.right)
    return c.add(pair.left, "Smp", pair, projection)


def recover_c12(c):
    """Appendix II (13). Compose 18.4 and C11 using B6."""
    p = Atom("p")
    _, _, first = reduced_possibility(c)
    second = c.postulate("C11", P=p)
    chain = c.postulate("B6", P=p, Q=Poss(p), R=second.right)
    return c.add(chain.right, "Smp", c.ad(first, second), chain)


def build(output):
    build_s1(output / "s1")
    spec = load_frozen_spec(ROOT)
    catalogues = {}
    for key, basis, recipe, name, provenance in [
        ("S2-001", "S2_B1_B8", second_projection, "Second possibility projection", {
            "source": "LL1932", "printed_page": 167, "label": "19.13",
            "note": "Exchange the variables in 19.01 and use 12.15 under possibility.",
        }),
        ("S3-001", "S3_B1_B7_A8", parry, "Derivation of B8 from A8", {
            "source": "PARRY1939", "printed_pages": [137, 138], "label": "19.01",
            "note": "Expand Parry’s use of 11.2, 30.1 and 12.44 with McKinsey’s reduction of 11.5.",
        }),
        ("S4-001", "S4_B1_B7_C10", becker, "Becker C10 in possibility form", {
            "source": "LL1932", "printed_page": 497, "label": "C10.1",
            "note": "Appendix II (b), implication only. Expand 12.3 and the use of 12.44 without primitive B5.",
        }),
        ("S4-002", "S4_B1_B7_C10", becker_equivalence, "Possibility idempotence", {
            "source": "LL1932", "printed_page": 497, "label": "C10.1",
            "note": "Combine the implication proved from C10 with the S1 instance of 18.4 at ◇p.",
        }),
        ("S5-001", "S5_PRIMARY_B1_B7_C11", c11_equivalence, "Equivalence form of C11", {
            "source": "LL1932", "printed_pages": [163, 497, 501], "label": "C11",
            "note": "Use C11 on the primary S5 basis and instantiate 18.42 at ◇p for the converse.",
        }),
        ("S5-002", "S5_ALT_B1_B7_C10_C12", shen, "C11 from C10 and C12", {
            "source": "LL1932", "printed_pages": [492, 497, 498, 501], "label": "(14)",
            "note": "Page 492, footnote 1 credits Y. T. Shen (Shen Yuting) with (14) on p. 498. "
                    "This reconstruction expands C10.1 and applies it to C12 at ◇p.",
        }),
        ("S5-003", "S5_PRIMARY_B1_B7_C11", c10_equivalence, "Equivalence used to recover C10", {
            "source": "LL1932", "printed_pages": [497, 498], "label": "(12)",
            "note": "Reconstruct the equality chain with the equivalence form of C11 and double negation.",
        }),
        ("S5-004", "S5_PRIMARY_B1_B7_C11", recover_c10, "C10 from C11", {
            "source": "LL1932", "printed_pages": [497, 498], "label": "(12)",
            "note": "Expand the auxiliary equivalence and project its forward implication with B2 and Smp.",
        }),
        ("S5-005", "S5_PRIMARY_B1_B7_C11", recover_c12, "C12 from C11", {
            "source": "LL1932", "printed_pages": [497, 498], "label": "(13)",
            "note": "Combine the B5-free proof of 18.4 with C11 by adjunction, B6 and strict detachment.",
        }),
    ]:
        c = Construction(spec, basis)
        directory = output / c.basis.system_id.lower()
        entry = export(directory, c, key, name, recipe(c), {"status": "attested_derivation", **provenance})
        recovered = {"S5-002": "C11", "S5-004": "C10", "S5-005": "C12"}.get(key)
        if recovered:
            obligations = spec.systems["systems"]["S5"]["bridge_obligations"]
            bridge, = [item for item in obligations if recovered in item["recovered_primitive_schemas"]]
            entry["bridge"] = {field: bridge[field] for field in (
                "id", "from_basis_id", "into_basis_id", "expanded_certificate_basis_id",
            )}
            entry["bridge"]["recovered_primitive_schemas"] = [recovered]
        catalogues.setdefault(directory, []).append(entry)
    for directory, entries in catalogues.items():
        (directory / "catalogue.json").write_bytes(serialize(entries))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "proofs/historical")
    build(parser.parse_args().output)
