"""Run from the checkout with python -m scripts.benchmark_search."""

import json

from lewis_prover.derived import Policy
from lewis_prover.derived.modal import PRIMARY, ALT
from lewis_prover.search import SearchConfig, SearchEngine
from scripts.search_cases import COMBINATIONS, ORDINARY

MODES = {
    "exact": SearchConfig(matching=False, backward=False, forward=False),
    "match": SearchConfig(exact=False, backward=False, forward=False),
    "backward": SearchConfig(exact=False, forward=False),
    "combined": SearchConfig(exact=False),
    "full": SearchConfig(),
    "compose": SearchConfig(exact=False, direct=False),
}


def benchmark():
    engine = SearchEngine()
    for mode, config in MODES.items():
        for name, system, goal in ORDINARY + COMBINATIONS:
            basis = {"PRIMARY": PRIMARY, "ALT": ALT}.get(system)
            result = engine.prove(goal, "S5" if basis else system, basis, config=config,
                                  policy=Policy(forbid=frozenset({"B5"})))
            yield dict(mode=mode, case=name, **result.summary)


if __name__ == "__main__":
    for row in benchmark():
        print(json.dumps(row, ensure_ascii=False, sort_keys=True), flush=True)
