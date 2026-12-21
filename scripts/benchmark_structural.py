"""Structural search regression families. Run with python -m scripts.benchmark_structural."""

import json
from itertools import product

from lewis_prover.derived import Policy
from lewis_prover.search import SearchConfig, SearchEngine
from lewis_prover.syntax import And, Atom, EquivS, Neg, Or, Poss, StrictImp

TARGETS = (
    "(p | q) <=> (q | p)",
    "((p & q) strictif (p & q)) <=> ((q & p) strictif (q & p))",
    "((p & q) & (r & t)) <=> ((q & p) & (t & r))",
    "(p & q) <=> (~~p & ~~q)",
)
LARGE = SearchConfig(max_depth=16, max_states=3000, max_candidates=12000,
                     max_formula_size=320, max_proof_nodes=6000, timeout=40)
MODES = {
    "default": (SearchConfig(), Policy()),
    "free": (SearchConfig(), Policy(forbid={"B5"})),
    "compose": (SearchConfig(exact=False, direct=False), Policy()),
    "both": (SearchConfig(exact=False, direct=False), Policy(forbid={"B5"})),
}


def pairs(a, b):
    return ((And(a, b), And(b, a)), (Or(a, b), Or(b, a)), (a, Neg(Neg(a))))


def family():
    x, y, z, w = map(Atom, "xyzw")
    goals = []
    for (a, b), (c, d), op in product(pairs(x, y), pairs(z, w), (And, Or, StrictImp, EquivS)):
        u, v = op(a, c), op(b, d)
        goals.extend((EquivS(u, v), EquivS(Poss(Neg(v)), Poss(Neg(u)))))
    assert len(goals) == len(set(goals)) == 72
    return goals


def cases():
    for name, cfg in (("T", SearchConfig()), ("large", LARGE)):
        yield name, cfg, Policy(), TARGETS
    for name, (cfg, policy) in MODES.items():
        yield name, cfg, policy, family()


if __name__ == "__main__":
    engine = SearchEngine()
    for mode, config, policy, goals in cases():
        for i, goal in enumerate(goals, 1):
            result = engine.prove(goal, "S1", config=config, policy=policy)
            print(json.dumps(dict(mode=mode, case=i, **result.summary), sort_keys=True), flush=True)
