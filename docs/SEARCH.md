# Bounded automatic proof search

M4.1 accepts theorem goals in all [six exact bases](SYSTEM_BRIDGES.md).
It uses the surface parser and returns standalone certificates checked by
the unchanged M1 kernel. Use a checkout with the project dependencies.

## Command line

```sh
set -eu
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
echo "$d"
python -m lewis_prover.search prove --system S1 --goal '(p & (q & r)) strictif r' --output "$d/s1"
python -m lewis_prover.search prove --system S2 --goal '<>((p & q) & r) strictif <>q' --output "$d/s2"
python -m lewis_prover.search prove --system S3 --goal '(p strictif q) strictif (<>p strictif <>q)' --output "$d/s3"
python -m lewis_prover.search prove --system S4 --goal '<><><>p <=> <>p' --output "$d/s4"
python -m lewis_prover.search prove --system S5 --basis S5_ALT_B1_B7_C10_C12 --goal '<>p strictif ~<>~<>p' --no-b5 --output "$d/alt"
python -m lewis_prover.search prove --system S5 --goal '<><>((p & q) & r) strictif ~<>~<>p' --require C11 --output "$d/primary"
for f in "$d"/*/proof.json
do
    python -m lewis_prover verify "$f"
done
```

Use a fresh directory under an existing parent outside protected source,
proof and audit trees. S5 defaults to S5_PRIMARY_B1_B7_C11. Repeat
--require and --forbid with case-sensitive frozen IDs. --no-b5 forbids B5.
Required schemas must occur in the reachable destination DAG. A known
excluded schema can be forbidden. Overlap is invalid.

Standard output is a JSON summary. Success writes proof.json, official
proof.txt, summary.json and search_trace.json. A bounded miss writes just
the last two. The trace retains the first 300 events and the winning plan
retains up to 100 steps. Neither participates in proof checking.

| Exit | Result | Meaning |
|---|---|---|
| 0 | PROVED | Native bytes rechecked, requested target and policy satisfied |
| 1 | NO_PROOF_FOUND_WITHIN_CURRENT_BOUNDS | No acceptable proof returned in this run |
| 2 | INVALID_INPUT | Fix arguments, syntax, basis, policy or destination |
| 3 | INTERNAL_ERROR | Construction, source integrity, delivery or verification failure |

A miss supplies no evidence of nonderivability, independence, separation
or the least system. Interrupts during search are bounded misses.

## Python

```python
from lewis_prover.derived import Policy
from lewis_prover.search import SearchEngine, SearchConfig, PROVED, prove
from lewis_prover.syntax import parse_formula

engine = SearchEngine()
result = engine.prove(parse_formula("~<>p strictif ~p"), "S1",
                      policy=Policy(forbid=frozenset({"B5"})))
if result.result == PROVED:
    print(result.summary, len(result.proof.raw))
other = prove("(a & (b & c)) strictif c", "S1",
              config=SearchConfig(exact=False, direct=False))
print(other.result)
```

The optional third positional argument is the exact basis ID. An engine
can take a FrozenSpec and a historical corpus path with its sibling derived
directory. Each call starts a fresh session.

## Limits

| CLI | Default | Scope |
|---|---:|---|
| --max-depth | 8 | Obligation level and composition depth, starting at one for leaves |
| --max-states | 300 | Distinct surface obligations opened for seeding |
| --max-candidates | 1200 | Concrete proposed constructions including duplicates and rejected attempts |
| --max-formula-size | 160 | Constructor occurrences per search goal or fact |
| --max-proof-nodes | 3000 | Reachable native nodes per candidate after construction |
| --timeout | 15 | Monotonic seconds, cooperative checks between operations and after verification |

A macro counts as one plan action. Its internal formulas and temporary
steps can exceed the search-state limits. A kernel call, parsing, file I/O
or a macro can overrun the deadline. The limits are not OS isolation.
The summary separates generated and admitted candidates from expanded
states, maximum explored depth, repeated states or dominated results
(cache_hits), elapsed seconds and the accepted native DAG size.
stop_reason records a hard stop or the last relevant pruning reason.

## How plans become proofs

1. The [generated inventory](../src/lewis_prover/search/index.py) identifies
   20 historical files, the S4 A8 recovery and 19 generated closed proofs.
   Each entry records source identity, surface goal, atoms, dependencies,
   size and digest. Paths are computed by finite traversal of the M3.1
   route table. Regenerate with `python -m scripts.build_search_index`
   and compare stdout with the checked-in inventory. Every selected proof
   passes strict byte checking and metadata comparison before use.
2. Cheap admitted schema matches use M1 match_schema and Session.postulate
   (which invokes instantiate_schema). Exact hits precede general instances
   among templates. Prefer short paths and small source proofs. Transport
   the full proof through each declared basis with replay_path. A structural
   match binds only declared object atoms and appends one simultaneous Sa.
   --no-exact still permits identity Sa. --no-direct skips all root matches
   and the root fold shortcut while keeping subgoal templates available.
3. Seed finite forward obligations from subterms and projected, collapsed or
   lifted endpoints. Queue established facts, indexed by constructor and
   both arrow endpoints. Join only for demanded results by Smp, B6 chains,
   Ad, projections, directions, single-position Sb and definition changes.
   The second wave tries root conversions and size-reducing proposals.
4. Backward search decomposes conjunctions and equivalences, tries reflexivity,
   projection and known equivalence directions, and ranks middle terms by
   established edges, modal reduction, shared subterms and size. A forward
   edge can leave just one missing backward obligation. Chains use B6, Ad
   and Smp. Modal lifting needs a proof of the lifting implication.
   Iteration uses the existing checked S4 or S5 fold. Rewrites require
   both exact premises. The trace gives the source formula, equivalence
   step, path, direction and output. The native DAG records every Sb and
   explicit conversion. The last forward pass can use backward results.
5. Active obligations block cycles. Attempted states distinguish level and
   available alternatives. Cache scope fixes system, basis, policy and limits.
   Checked source roots use full entry identity. A fact can dominate another
   only with equal dependencies and no greater depth or size. Different
   dependencies remain available. The search can stop on a feasible proof
   without enumerating every alternative. Temporary graph accounting is
   untrusted. Export traverses only ancestors and rechecks M1, then a separate
   check compares root, goal, basis, system, rule histogram, IDs and actual
   dependencies with the requested policy.

There is no general deduction theorem, contextual arrow lifting, semantic
oracle or unrestricted necessitation. Middle-term selection, shallow
rewriting and the demand set are incomplete. A longer proof or a proof
outside the available templates may be missed. See the
[benchmark and review commands](SEARCH_BENCHMARKS.md).
