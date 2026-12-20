"""Small source-checkout demonstration, separate from the trusted CLI."""

import argparse
import json
from pathlib import Path

from ..kernel import load_frozen_spec
from ..syntax import And, EquivS, Neg, StrictImp, parse_formula
from . import Core, Policy

S1 = "S1_B1_B7"
CORPUS = Path("proofs/historical")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["12.44", "12.6"])
    parser.add_argument("terms", nargs="+", help="quoted object formulas")
    parser.add_argument("--output", required=True, type=Path, help="new directory")
    parser.add_argument("--goal", help="additional exact target check")
    parser.add_argument("--no-b5", action="store_true", help="use McKinsey and forbid B5")
    parser.add_argument("--require", action="append", default=[])
    parser.add_argument("--forbid", action="append", default=[])
    args = parser.parse_args()
    try:
        s = Core(load_frozen_spec(Path.cwd()), "S1", S1)
        terms = list(map(parse_formula, args.terms))
        reduced = CORPUS if args.no_b5 else None
        if args.name == "12.44":
            x, y = terms
            goal = EquivS(StrictImp(x, y), StrictImp(Neg(y), Neg(x)))
            root = s.contraposition(x, y, reduced=reduced)
        else:
            x, y, z = terms
            goal = EquivS(StrictImp(And(x, y), z), StrictImp(And(y, Neg(z)), Neg(x)))
            root = s.rotate(x, y, z, reduced=reduced)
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
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
