"""Build native examples from the checkout root. Use --list for signatures."""

import argparse
import json
import sys
from pathlib import Path

from ..kernel import instantiate_schema, load_frozen_spec
from .feys import material
from ..syntax import And, EquivS, Formula, Neg, Poss, StrictImp, parse_formula
from .modal import ALT, PRIMARY, S1, S2, S3, S4, Modal, necessary
from .session import Policy, Ref

CORPUS = Path("proofs/historical")
SIGNATURES = {
    "12.5": (3, (S1,)), "12.44": (2, (S1,)), "12.6": (3, (S1,)),
    "actuality": (1, (S1,)), "a7": (1, (S1,)), "possible": (1, (S1,)),
    "iterate": (1, (S1,)), "projection": (2, (S2, S3)),
    "monotone": (2, (S3,)), "dual": (2, (S3,)), "fold": (1, (S4,)),
    "C10": (1, (PRIMARY, ALT)), "C11": (1, (PRIMARY, ALT)),
    "C12": (1, (PRIMARY, ALT)), "c11-equiv": (1, (PRIMARY, ALT)),
    "combined": (1, (PRIMARY, ALT)),
    "32.02": (2, (S1,)), "32.12": (3, (S1,)), "33.11": (1, (S1,)),
    "33.31": (2, (S1,)), "33.4": (3, (S1,)), "G": (2, (S1,)),
    "A8": (2, (S4,)), "60.43": (2, (S4,)), "B8": (2, (S4,)),
}


def build(s: Modal, name: str, terms: list[Formula], no_b5: bool,
          layers: int) -> tuple[Ref, Formula]:
    x = terms[0]
    reduced = CORPUS if no_b5 else None
    f = s.feys()
    if name == "33.11":
        return f.necessity(x), EquivS(necessary(x), StrictImp(Neg(x), x))
    if name in ("32.12", "33.4"):
        x, y, z = terms
        a = StrictImp(And(x, y), z)
        if name == "32.12":
            return f.exportation(x, y, z), EquivS(a, StrictImp(x, material(y, z)))
        return f.lemma(x, y, z), StrictImp(And(a, necessary(x)), StrictImp(y, z))
    if name in ("32.02", "33.31", "G", "A8", "60.43", "B8"):
        x, y = terms
        a = StrictImp(x, y)
        if name == "32.02":
            return f.strict(x, y), EquivS(a, necessary(material(x, y)))
        if name == "33.31":
            return f.distribution(x, y), StrictImp(And(a, necessary(x)), necessary(y))
        if name == "G":
            return f.g(x, y), StrictImp(And(a, Neg(Poss(y))), Neg(Poss(x)))
        if name == "60.43":
            return f.monotone(x, y), StrictImp(a, StrictImp(Poss(x), Poss(y)))
        root = f.a8(x, y) if name == "A8" else f.b8(x, y)
        return root, instantiate_schema(name, dict(P=x, Q=y), s.spec)
    if name == "12.5":
        x, y, z = terms
        return s.associate(x, y, z), EquivS(And(And(x, y), z), And(x, And(y, z)))
    if name == "12.44":
        x, y = terms
        goal = EquivS(StrictImp(x, y), StrictImp(Neg(y), Neg(x)))
        return s.contraposition(x, y, reduced=reduced), goal
    if name == "12.6":
        x, y, z = terms
        goal = EquivS(StrictImp(And(x, y), z), StrictImp(And(y, Neg(z)), Neg(x)))
        return s.rotate(x, y, z, reduced=reduced), goal
    if name == "actuality":
        return s.actuality(x), StrictImp(necessary(x), x)
    if name == "a7":
        return s.a7(x, reduced=no_b5), StrictImp(Neg(Poss(x)), Neg(x))
    if name == "possible":
        return s.possible(x, reduced=no_b5), StrictImp(x, Poss(x))
    if name == "iterate":
        return s.iterate(x), StrictImp(Poss(x), Poss(Poss(x)))
    if name == "projection":
        x, y = terms
        return s.projection(x, y, right=True), StrictImp(Poss(And(x, y)), Poss(y))
    if name in ("monotone", "dual"):
        x, y = terms
        op = necessary if name == "dual" else Poss
        goal = StrictImp(StrictImp(x, y), StrictImp(op(x), op(y)))
        return s.monotone(x, y, dual=name == "dual"), goal
    if name == "fold":
        root = s.fold(x, layers)
        tower = x
        for _ in range(layers):
            tower = Poss(tower)
        return root, EquivS(tower, Poss(x))
    if name == "c11-equiv":
        return s.c11_equivalence(x), EquivS(Poss(x), necessary(Poss(x)))
    if name == "combined":
        return s.combined(x), EquivS(Poss(Poss(x)), necessary(Poss(x)))
    goals = {"C10": StrictImp(necessary(x), necessary(necessary(x))),
             "C11": StrictImp(Poss(x), necessary(Poss(x))),
             "C12": StrictImp(x, necessary(Poss(x)))}
    return s.s5(name, x), goals[name]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--list", action="store_true", help="show allowed bases, default first")
    parser.add_argument("name", nargs="?", choices=SIGNATURES)
    parser.add_argument("terms", nargs="*", help="quoted object formulas")
    parser.add_argument("--basis", help="exact basis ID")
    parser.add_argument("--layers", type=int, help="positive diamond count for fold (default 3)")
    parser.add_argument("--output", type=Path, help="new directory under an existing parent")
    parser.add_argument("--goal", help="additional exact target check")
    parser.add_argument("--no-b5", action="store_true", help="use McKinsey where needed and forbid B5")
    parser.add_argument("--require", action="append", default=[])
    parser.add_argument("--forbid", action="append", default=[])
    args = parser.parse_args()
    if args.list:
        if len(sys.argv) != 2:
            parser.error("--list must be used alone")
        for name, (count, bases) in SIGNATURES.items():
            print(name, *"XYZ"[:count], " / ".join(bases))
        return
    if not args.name or args.output is None:
        parser.error("provide a name and --output")
    count, bases = SIGNATURES[args.name]
    if len(args.terms) != count:
        parser.error(f"{args.name} needs {count} formula arguments")
    if args.layers is not None and args.name != "fold":
        parser.error("--layers applies only to fold")
    basis = bases[0] if args.basis is None else args.basis
    if basis not in bases:
        parser.error(f"{args.name} needs one of {bases}")
    try:
        s = Modal(load_frozen_spec(Path.cwd()), basis[:2], basis, CORPUS)
        terms = list(map(parse_formula, args.terms))
        root, goal = build(s, args.name, terms, args.no_b5,
                           3 if args.layers is None else args.layers)
        if args.goal is not None and parse_formula(args.goal) != goal:
            parser.error("requested goal differs from theorem")
        if args.no_b5:
            args.forbid.append("B5")
        policy = Policy(frozenset(args.require), frozenset(args.forbid))
        result = s.export(root, goal, policy=policy)
        summary = dict(dependencies=sorted(result.dependencies), rules=dict(result.rules),
                       nodes=len(result.ids))
        outputs = {"proof.json": result.raw, "proof.txt": (result.text + "\n").encode(),
                   "summary.json": (json.dumps(summary, sort_keys=True) + "\n").encode()}
        out = args.output.resolve()
        if out.is_relative_to(CORPUS.resolve()):
            parser.error("protected corpus directory")
        out.mkdir()
        for name, content in outputs.items():
            with (out / name).open("xb") as stream:
                stream.write(content)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
