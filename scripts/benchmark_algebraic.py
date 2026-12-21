"""Generate the 410 surface goals independently of the search planner."""

import argparse
import json
from functools import reduce
from hashlib import sha256
from itertools import permutations
from pathlib import Path

from lewis_prover.derived import Policy
from lewis_prover.search import SearchConfig, SearchEngine
from lewis_prover.syntax import And, Atom, EquivS, Or, StrictImp, pretty_formula
from scripts.benchmark_structural import LARGE, MODES

PROFILES = {
    **MODES,
    "large": (LARGE, Policy()),
    "minimal": (SearchConfig(), Policy(forbid={"B5", "B7"})),
}
EXAMPLES = (
    "((p & q) & r) strictif (p & r)",
    "p strictif (p | q)",
    "p <=> (p | p)",
    "((p | q) | r) <=> (p | (q | r))",
    "((p & q) & r) strictif (r & p)",
)


def trees(op, items):
    if len(items) == 1:
        yield items[0]
    for split in range(1, len(items)):
        for left in trees(op, items[:split]):
            for right in trees(op, items[split:]):
                yield op(left, right)


def population():
    for op in And, Or:
        for names in "pqr", "pqrs":
            atoms = tuple(map(Atom, names))
            x = reduce(op, atoms)
            for k in range(1, len(atoms) + 1):
                for order in permutations(atoms, k):
                    for y in trees(op, order):
                        if k == len(atoms):
                            yield EquivS(x, y)
                        elif op is And:
                            yield StrictImp(x, y)
                        else:
                            yield StrictImp(y, x)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    config, policy = PROFILES[args.profile]
    if args.export:
        args.export.mkdir()
    goals = list(population())
    assert len(set(goals)) == len(set(map(pretty_formula, goals))) == len(goals) == 410
    manifest = []
    engine = SearchEngine()
    for i, goal in enumerate([*goals, *EXAMPLES]):
        result = engine.prove(goal, "S1", config=config, policy=policy)
        if args.export and result.proof:
            raw = result.proof.raw
            (args.export / f"{i}.json").write_bytes(raw)
            manifest.append(dict(case=str(i), ast=result.proof.checked.certificate.goal.to_ast(),
                                 sha256=sha256(raw).hexdigest(), **result.summary))
        group = ("example" if i >= 410 else ("And" if i < 205 else "Or") + type(goal).__name__)
        print(json.dumps(dict(index=i, group=group, **result.summary)), flush=True)
    if args.export:
        (args.export / "manifest.json").write_text(json.dumps(manifest, sort_keys=True))
