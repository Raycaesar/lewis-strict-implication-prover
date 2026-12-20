# M4.1 reproducible search experiments

From the checkout root with project dependencies installed run

```sh
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
PYTHONHASHSEED=13 python -m scripts.benchmark_search > "$d/results.jsonl"
python -m pytest tests/search
```

The [inputs](../scripts/search_cases.py) are six ordinary positive targets
and six composition targets. All runs forbid B5. The script emits one JSON
object per run with strategy, outcome, stop reason, counters, elapsed seconds,
native dependencies and proof size. Selection uses stable ordering without
random sampling. Compare non-time fields only when no timeout occurs.

| Mode | Enabled | Solved / 12 | States | Candidates | Native nodes in successes |
|---|---|---:|---:|---:|---:|
| exact | Exact proof lookup only | 3 | 12 | 4 | 126 |
| match | Schemas and structural templates | 5 | 12 | 6 | 136 |
| backward | Matching plus backward plans | 12 | 60 | 39 | 1593 |
| combined | Matching and both search directions | 12 | 92 | 43 | 1561 |
| full | Combined with exact retrieval | 12 | 92 | 43 | 1551 |
| compose | Both directions, no exact or direct goal match | 10 | 115 | 72 | 1570 |

These are local observations with [default bounds](SEARCH.md). The last
mode misses the ordinary projection and A7. All six composition targets
succeed in each of the four modes with backward plans. The controls p,
∼p and p ⥽ q are tested separately as bounded misses.

| Composition | Full plan | States | Candidates | Native nodes |
|---|---|---:|---:|---:|
| S1 nested projection | two right projections and transitivity | 17 | 8 | 13 |
| S2 diamond projection | forward chain through ◇(p ∧ q) | 10 | 4 | 10 |
| S3 repeated lifting | forward chain through ◇p ⥽ ◇q | 7 | 3 | 64 |
| S4 collapse and projection | collapse, project twice | 13 | 5 | 351 |
| S5 primary | extend to N(◇p) with C11 | 17 | 7 | 485 |
| S5 alternative | extend with recovered C11 | 17 | 7 | 425 |

These measurements describe this small regression set. They do not establish
performance on arbitrary goals or minimality of the returned proofs.

## Recheck independently

With a fresh detached checkout of the certified M1 commit, the following
runs the verifier from that checkout. The standalone review driver imports
only the standard library and M1. Omit --mutate for a quick positive check.

```sh
set -eu
candidate=$PWD
d=$(mktemp -d)
PYTHONPATH="$PWD/src" python -m scripts.export_search_review "$d/suite"
git worktree add --detach "$d/m1" 775c8ed2b78f7d1dfde8da19dc7da0dbd68a0d39
cd "$d/m1"
PYTHONPATH="$PWD/src" python "$candidate/scripts/check_search_review.py" "$d/suite" --jobs 4 --mutate
```

The suite has 20 original historical goals, two extra A7 policies,
19 compound template goals, 12 full-mode goals and six goals without
direct hits. Counts include repeated goals. Each mutation replaces
one conclusion by a different atom, then resubmits the document to M1.
This checks that particular corruption at every vertex, leaving other
possible changes outside the experiment.
