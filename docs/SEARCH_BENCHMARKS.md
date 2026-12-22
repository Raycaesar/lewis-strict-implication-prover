# Reproducible search experiments

## M4.1 reference runs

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

## M4.2 local measurements

Run the same [generator](../scripts/benchmark_structural.py) against
both source trees. K is 5fdac07167124cdc86f7d3117cce0ea6dc63e9a6.
From the M4.2 checkout with project dependencies available run

```sh
set -eu
d=$(mktemp -d)
candidate=$PWD
git worktree add --detach "$d/base" 5fdac07167124cdc86f7d3117cce0ea6dc63e9a6
export PYTHONHASHSEED=13
for version in base candidate
do
    ( if test "$version" = base; then cd "$d/base"; fi
      export PYTHONPATH="$PWD/src"
      python "$candidate/scripts/benchmark_structural.py" > "$d/$version.structural"
      python -m scripts.benchmark_search > "$d/$version.original"
      python -m scripts.export_search_review "$d/$version.exports" )
done
```

T comprises disjunction commutation, two copies of a commuted conjunction
in an implication, two independent conjunction swaps, and double negation
on two arguments. Large repeats T with depth 16, 3000 states, 12000
candidates, formula size 320, 6000 nodes and 40 seconds. All other
structural runs use default limits. The 72 unique S1 targets combine
two changes drawn from conjunction swap, disjunction swap and double
negation under four binary heads, either directly or reversed under
possibility and negation. Free forbids B5. Compose disables exact and
direct matching. Both applies these restrictions together. The original
12-case benchmark always forbids B5.

| Goal | K states / generated | M4.2 states / generated | M4.2 nodes | Native Sb / conversions |
|---|---:|---:|---:|---:|
| T1 | 9 / 0 | 9 / 9 | 15 | 1 / 4 |
| T2 | 23 / 8 | 9 / 13 | 13 | 2 / 2 |
| T3 | 115 / 92 | 12 / 8 | 14 | 2 / 2 |
| T4 | 41 / 52 | 10 / 8 | 27 | 3 / 5 |

The larger limits gave identical counts. The first three proofs use
B1, B2, B3 and B6. T4 also uses B5 by default. Forbidding B5 selects
the reduced template. The tests check all four in each mode.

### Search work and delivered proofs

Each row sums per-call measurements. Hits include repeated states and
dominated candidates. Compare and solved count structural comparisons
and selected equivalence premises. K has no structural planner. Sb and
conversion counts come from verified DAGs only. Dependencies are unions
over successes. R denotes B1 B2 B3 B6. H denotes R plus B4 B7 C10 C12.
M denotes H plus A8 B8 C11. Stop counts use V for verified, X for plans
exhausted and P for dependency_policy. Seconds are one local observation,
including verification, with no timing guarantee.

| Run | Proved | States | Generated | Admitted | Hits | Compare | Solved | Sb | Conversions | Nodes | Dependencies | Seconds | Stops |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| K T | 0/4 | 188 | 152 | 59 | 285 | 0 | 0 | 0 | 0 | 0 | – | 0.0548 | 4X |
| K large | 0/4 | 188 | 152 | 59 | 285 | 0 | 0 | 0 | 0 | 0 | – | 0.0475 | 4X |
| K default | 0/72 | 2042 | 660 | 369 | 1576 | 0 | 0 | 0 | 0 | 0 | – | 0.5681 | 72X |
| K free | 0/72 | 2042 | 708 | 369 | 1576 | 0 | 0 | 0 | 0 | 0 | – | 1.0545 | 32X 40P |
| K compose | 0/72 | 2042 | 660 | 369 | 1576 | 0 | 0 | 0 | 0 | 0 | – | 0.5264 | 72X |
| K both | 0/72 | 2042 | 708 | 369 | 1576 | 0 | 0 | 0 | 0 | 0 | – | 1.043 | 32X 40P |
| M4.2 T | 4/4 | 40 | 38 | 21 | 11 | 13 | 7 | 8 | 13 | 69 | R + B5 | 0.0257 | 4V |
| M4.2 large | 4/4 | 40 | 38 | 21 | 11 | 13 | 7 | 8 | 13 | 69 | R + B5 | 0.025 | 4V |
| M4.2 default | 72/72 | 1140 | 888 | 456 | 72 | 432 | 144 | 184 | 392 | 1824 | R + B5 | 0.7166 | 72V |
| M4.2 free | 72/72 | 1140 | 936 | 456 | 72 | 432 | 144 | 304 | 712 | 2864 | R | 1.4933 | 72V |
| M4.2 compose | 72/72 | 1140 | 888 | 456 | 72 | 432 | 144 | 184 | 392 | 1824 | R + B5 | 0.6901 | 72V |
| M4.2 both | 72/72 | 1140 | 936 | 456 | 72 | 432 | 144 | 304 | 712 | 2864 | R | 1.3876 | 72V |
| K 12 exact | 3/12 | 12 | 4 | 3 | 0 | 0 | 0 | 28 | 33 | 126 | H | 0.0516 | 3V 9X |
| K 12 match | 5/12 | 12 | 6 | 5 | 0 | 0 | 0 | 28 | 33 | 136 | H | 0.0506 | 5V 7X |
| K 12 backward | 12/12 | 60 | 39 | 38 | 14 | 0 | 0 | 272 | 356 | 1593 | M | 0.9339 | 12V |
| K 12 combined | 12/12 | 92 | 43 | 42 | 37 | 0 | 0 | 269 | 347 | 1561 | M | 0.9246 | 12V |
| K 12 full | 12/12 | 92 | 43 | 42 | 37 | 0 | 0 | 269 | 347 | 1551 | M | 0.9077 | 12V |
| K 12 compose | 10/12 | 115 | 72 | 51 | 75 | 0 | 0 | 268 | 350 | 1570 | M | 0.9423 | 10V 2X |
| M4.2 12 exact | 3/12 | 12 | 4 | 3 | 0 | 0 | 0 | 28 | 33 | 126 | H | 0.0514 | 3V 9X |
| M4.2 12 match | 5/12 | 12 | 6 | 5 | 0 | 0 | 0 | 28 | 33 | 136 | H | 0.0537 | 5V 7X |
| M4.2 12 backward | 12/12 | 60 | 39 | 38 | 14 | 0 | 0 | 272 | 356 | 1593 | M | 0.9159 | 12V |
| M4.2 12 combined | 12/12 | 92 | 44 | 42 | 39 | 1 | 0 | 269 | 347 | 1561 | M | 0.9194 | 12V |
| M4.2 12 full | 12/12 | 92 | 44 | 42 | 39 | 1 | 0 | 269 | 347 | 1551 | M | 0.8888 | 12V |
| M4.2 12 compose | 10/12 | 121 | 90 | 53 | 152 | 11 | 0 | 268 | 350 | 1570 | M | 0.9368 | 10V 2X |
| K exports | 59/59 | 214 | 121 | 117 | 72 | 0 | 0 | 948 | 1292 | 5515 | M + B5 | 2.9803 | 59V |
| M4.2 exports | 59/59 | 214 | 123 | 117 | 76 | 2 | 0 | 948 | 1292 | 5515 | M + B5 | 2.9179 | 59V |

Each B5-free family proof used exactly R. In each unrestricted family
run 40 proofs also used B5. K reported policy rejection on 40 misses
in each restricted run after incidental candidates failed. M4.2 keeps
such rejections local. The two original compose misses remain projection
and A7. The 59 exported certificates were byte-identical across versions.
Only the manifests differ in search diagnostics and timing.

For the forward-only demand `<>p strictif <>~~p`, saturating after
`<>p strictif <>p` and again after `p <=> ~~p` gave a miss at K.
Reversing those insertions gave 24 nodes. M4.2 produced 24 nodes in
both orders, also when demand arrived last. See
[the regression tests](../tests/search/test_structural.py) for the
controlled runs. These experiments leave independent audit open.

## M4.3A factor benchmark

The [generator](../scripts/benchmark_algebraic.py) uses the two ordered
atom lists p,q,r and p,q,r,s. For each connective it fixes the original
left fold and enumerates permutations of every nonempty selection.
Recursive splits at each interior boundary produce all full binary
parenthesizations. Full selections give equivalences. Proper selections
give arrows out of the conjunction or into the disjunction. The two
sizes contribute 12 + 120 equivalences and 9 + 64 arrows per connective.
Both AST and printed-form uniqueness checks give 410. Rows 410 through
414 are supplementary examples excluded from all population totals.

Run from the implementation checkout. Use the same generator and
structural profile definitions with the baseline package to compare.

```sh
set -eu
candidate=$PWD
d=$(mktemp -d)
echo "$d"
git worktree add --detach "$d/F" 03384e2a33174d59dd3733c86627204d46fb2365
export PYTHONHASHSEED=17
for mode in default free minimal large compose both
do
  PYTHONPATH="$d/F/src:$candidate" python -m scripts.benchmark_algebraic "$mode" > "$d/F-$mode"
  PYTHONPATH="$candidate/src" python -m scripts.benchmark_algebraic "$mode" --export "$d/proof-$mode" > "$d/A-$mode"
done
git worktree add --detach "$d/M" 775c8ed2b78f7d1dfde8da19dc7da0dbd68a0d39
(cd "$d/M" && PYTHONPATH="$PWD/src" python "$candidate/scripts/check_search_review.py" "$d/proof-default" --jobs 2)
```

F is the reviewed M4.2 commit above. A denotes the local M4.3A
implementation. Free excludes B5. Minimal excludes B5 and B7. Large
uses depth 16, 3000 states, 12000 candidates, formula size 320,
6000 nodes and 40 seconds. Compose disables exact and direct matches.
Both adds the B5 exclusion to Compose. Other settings retain defaults.

| Mode | F solved | A solved | A states | A candidates | A native nodes | A seconds |
|---|---:|---:|---:|---:|---:|---:|
| default | 92 | 410 | 9714 | 17133 | 28864 | 21.46 |
| free | 92 | 410 | 9714 | 17133 | 28864 | 21.17 |
| minimal | 92 | 410 | 9714 | 17133 | 28864 | 21.41 |
| large | 97 | 410 | 9818 | 17494 | 28781 | 21.16 |
| compose | 88 | 408 | 9868 | 17355 | 28902 | 21.60 |
| both | 88 | 408 | 9868 | 17355 | 28902 | 21.69 |

Times sum per-call elapsed seconds during concurrent local runs.
Native counts sum reachable nodes per successful document. The default
maximum was 125 nodes, 100 states and 88 candidates across individual
runs. The dependency union was B1 B2 B3 B4 B6 in every profile.
The two misses in each composition profile were the immediate B2
projections onto the original left subtree, at indices 3 and 38.
All 408 composition successes avoided an earlier copy of the goal
in their DAG. Default proofs were byte-identical at hash seeds 17 and 89.

The original 59 certificates retained their bytes. The earlier 72-case
family passed in all four modes, and the previous review's 240 generated
and 96 holdout goals passed at default settings. With B5 and B7 excluded,
tests on left folds against balanced reversals, cycles, nonadjacent
duplicates and reversed alternating subsets all succeeded for 5, 6, 8,
12, 16 and 24 atoms. At 32 only the two subset cases succeeded.
The other six reached 1200 candidates. These observations are specific
to the inputs and execution environment.
