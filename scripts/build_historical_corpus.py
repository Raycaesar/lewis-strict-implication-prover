"""Regenerate all historical proofs with python -m scripts.build_historical_corpus."""

import argparse
from pathlib import Path

from lewis_prover.kernel import load_frozen_spec
from lewis_prover.syntax import And, Atom, Neg, Poss

from scripts.build_s1_corpus import (
    ROOT, Construction, build as build_s1, commutativity, export, mckinsey,
    preliminaries, serialize,
)


def double_negation(c):
    identity, _, commute, elimination = preliminaries(c)
    introduction = mckinsey(c, identity, commute, elimination)
    return commute, c.equivalence(introduction, elimination)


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
    commute, double = double_negation(c)
    return contrapose_negatives(c, negatives, commute, double)


def becker(c):
    p = Atom("p")
    commute, double = double_negation(c)
    instance = c.postulate("C10", P=Neg(p))
    left = c.sb(double, instance, "left", "arg", "arg", reverse=True)
    inner = c.sb(double, left, "right", "arg", "arg", "arg", "arg", "arg", reverse=True)
    cancel = c.sa(double, p=Poss(p))
    negatives = c.sb(cancel, inner, "right", "arg", "arg", reverse=True)
    return contrapose_negatives(c, negatives, commute, double)


def build(output):
    build_s1(output / "s1")
    spec = load_frozen_spec(ROOT)
    for basis, recipe, name, provenance in [
        ("S2_B1_B8", second_projection, "Second possibility projection", {
            "source": "LL1932", "printed_page": 167, "label": "19.13",
            "note": "Exchange the variables in 19.01 and use 12.15 under possibility.",
        }),
        ("S3_B1_B7_A8", parry, "Derivation of B8 from A8", {
            "source": "PARRY1939", "printed_pages": [137, 138], "label": "19.01",
            "note": "Expand Parry’s use of 11.2, 30.1 and 12.44 with McKinsey’s reduction of 11.5.",
        }),
        ("S4_B1_B7_C10", becker, "Becker C10 in possibility form", {
            "source": "LL1932", "printed_page": 497, "label": "C10.1",
            "note": "Appendix II (b), implication only. Expand 12.3 and the use of 12.44 without primitive B5.",
        }),
    ]:
        c = Construction(spec, basis)
        directory = output / c.basis.system_id.lower()
        key = f"{c.basis.system_id}-001"
        entry = export(directory, c, key, name, recipe(c), {"status": "attested_derivation", **provenance})
        (directory / "catalogue.json").write_bytes(serialize([entry]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "proofs/historical")
    build(parser.parse_args().output)
