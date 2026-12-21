# Bounded automatic proof search

M4.3B accepts theorem goals in all [six exact bases](SYSTEM_BRIDGES.md).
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
| --max-candidates | 1200 | Proposed constructions, including duplicates, rejections and structural comparisons |
| --max-formula-size | 160 | Constructor occurrences per search goal or fact |
| --max-proof-nodes | 3000 | Reachable native nodes per candidate after construction |
| --timeout | 15 | Monotonic seconds, cooperative checks between operations and after verification |

A macro counts as one plan action. Its internal formulas and temporary
steps can exceed the search-state limits. A kernel call, parsing, file I/O
or a macro can overrun the deadline. The limits are not OS isolation.
The summary separates generated and admitted candidates from expanded
states, maximum explored depth, repeated states or dominated results
(cache_hits), elapsed seconds and the accepted native DAG size.
A hard stop such as timeout or max_candidates takes precedence. When the
agenda drains, plans_exhausted is true and stop_reason reports exhaustion
or a pruning reason. Only a rejected or policy-incomplete proof of the
requested goal can set dependency_policy. A rejected subgoal is counted
separately. Even a rejected root says nothing about other possible proofs.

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
oracle or unrestricted necessitation. Middle-term selection, structural
planning and the demand set are incomplete. A longer proof or a proof
outside the available templates may be missed. See the
[benchmark and review commands](SEARCH_BENCHMARKS.md).

## Structural planning in M4.2

The [planner](../src/lewis_prover/search/structural.py) starts with two
visible trees. For a strict equivalence it runs before splitting the goal
into opposite arrows. For an implication it can also run after ordinary
arrow and local rewrite attempts. An implication can supply the context
theorem, but only a proved strict equivalence can license replacement.
No assumption of modal monotonicity is needed.

1. Skip identical subtrees. At a disagreement try a previously proved
   equivalence or a checked instance in either direction. The active
   equivalence cannot justify itself. A direct match for a larger subtree
   can save several edits. Templates retain M1 simultaneous Sa semantics.
2. Descend through matching heads, visiting arg or left then right.
   When that fails, try a definition opening that aligns the two heads.
   M1 computes the expansion. Opening the source emits an expansion
   before the inner edits. Opening the target schedules the inverse
   contraction after them. Opening both does both. Descent never tries
   the inverse contraction as a new branch.
3. A fallback tries a smaller intermediate or a conjunction rearrangement
   that increases the number of matching children. It requires a proved
   equivalence for the intermediate. This permits a change at a parent
   followed by a change inside that parent. Failed comparisons are cached
   locally by endpoints and level.
4. Start from reflexivity on the source. Replay the edits on the right
   side of the **current** theorem. Every intermediate must pass the same
   admission checks as any other fact. The M1 operations reselect a path
   at each step. A reverse edit passes the original proof and the reverse
   direction to Sb. The native document retains both parents and the
   resulting surface tree even if the diagnostic trace is truncated.

For example, to prove `(p | q) <=> (q | p)`, expand DEF_OR at right in
reflexivity, use conjunction commutativity on the negated arguments at
right.arg, then contract DEF_OR at right. For
`((p & q) strictif (p & q)) <=> ((q & p) strictif (q & p))`,
two Sb nodes share one commutativity parent. Their paths are right.left
and right.right. For `(p & q) <=> (~~p & ~~q)`, the B5-free run shares the
reduced double-negation template across substitutions for p and q.

[Forward Sb](../src/lewis_prover/search/joins.py) indexes processed
contexts by subtree with a separate path for every occurrence. It indexes
equivalences by both endpoints. Whichever parent arrives second can
trigger a demanded conclusion. A late demand also probes the reverse
index to find processed predecessors. It checks the processed parents
of directions, projections, Ad, Smp, chains and definition conversions
even when their queue entries have already drained. Only facts that can still serve
as parents under the depth limit enter these indexes. Backward calls
subscribe to requested children and relevant arrow endpoints. Each new
admission can invalidate a previous attempt. Retries coalesce by goal
and level and run after active calls unwind. Dominated candidates never
cause retries.

### Accounting and limits

Each uncached nonidentity comparison consumes one candidate, including
unsuccessful comparisons. Descending a child, trying an intermediate or
opening aligned definitions increases the comparison level. The planner
can select the endpoint of a common unary path in one descent. Each
inspected segment consumes a candidate (unary_segments). If that shortcut
fails, ordinary child comparison remains available within budget. Each distinct
seeded obligation consumes a state. Repeated visits and wakeups use the
same state budget. Every proposed native construction, including every
replayed edit, consumes a separate candidate and has depth one plus the
maximum parent depth. Formula limits apply to comparison pairs, seeded
goals and facts. Index probes and temporary variants are work within
these operations. Timeout checks are cooperative.

The summary records structural_comparisons, solved_equivalences (selected
equivalence premises, including repeated uses), reused_proofs,
reactivations, dominated_candidates, rejected_candidates and pruning
counts. sb_applications, definition_expand and definition_contract count
admitted search steps. The rules histogram instead includes all reachable
native nodes, including operations internal to macros and templates.
The historical proof ID M4.1 is retained for byte compatibility.

The planner takes the first workable local decomposition and prefers
facts satisfying more required dependencies, then small proofs. It does
not enumerate all combinations or backtrack over every edit ordering.
When a flat sequence of sibling edits would exceed depth, the planner
can prove the branches separately and apply the resulting equivalences
in order of increasing proof depth (grouped_branches). Each local proof
uses the same replay and admission checks. This heuristic can still miss
other useful groupings.
Openings that do not align heads, arbitrary intermediates and undemanded
forward conclusions may be missed. Repeated occurrences can still cause
many index probes. No bound implies completeness or minimality.

### Additional audit coverage

For an arrow with an implication as consequent, the searcher can try a
proved context ending in the contrapositive and a separate equivalence
between the consequent and that contrapositive. Reverse Sb at right
then yields the goal. In S3 the context can be A8. In S4 it needs a
checked recovery. A bare implication cannot justify this replacement.

CLI delivery reserves a new directory and opens each file exclusively.
On ordinary write errors it rolls back the files it created and removes
the directory if empty. Abrupt process termination and concurrent changes
to the directory are outside this cleanup guarantee.

When a policy requires particular dependencies, template discovery also
considers longer simple replay paths with a relevant replacement edge.
For example, an S4 proof using C10 can travel through primary S5 before
entering alternative S5. The second replay replaces C11 and can introduce
C12 alongside C10. Only the final reachable dependencies satisfy a policy.
Each attempted replay is subject to the ordinary candidate checks.

When both endpoints contain repeated identical conjunction children and
at least one has several such layers, the planner can first prove the
equivalence of their innermost terms. It builds each expansion separately
from checked idempotence instances, joining layers by right-side Sb, then
rewrites the two endpoints one at a time. This works even for unequal
numbers of copies. It requires exact surface equality at each duplicated
pair. No contraction of a conjunction is implicit.

## Factor reasoning in M4.3A

The [algebraic planner](../src/lewis_prover/search/algebraic.py) works
inside backward search. Direct schemas and templates, forward joins and
the existing basis and policy checks keep their roles. For short products
the searcher tries structural equivalence or ordinary arrow chains first.
For more than four homogeneous factors on either side, or an arrow into
a disjunction, it tries factor reasoning first. Structural descent can
also request an admitted algebraic equivalence for a disagreement inside
a context. Every successful construction enters the normal fact queue.
There is no recursive call from normalization back into search.

### Proposals and evidence

A homogeneous tree contributes one occurrence per leaf. Any different
constructor ends descent. The planner counts exact surface factors and
proposes a right-associated product of the distinct factors in sorted
surface-print order. A projection instead puts the requested factors
first in order of first occurrence, then sorts the remaining factors.
These choices make both endpoints agree on an intermediate tree.
Comparing supports selects a plan. Only replay supplies evidence.

To expose a factor, follow an occurrence from the root. Swap siblings
when the occurrence lies on the right. On the way back, rotate
`((x & y) & z)` to `(x & (y & z))` to keep the factor on the left.
Extract two copies to remove a duplicate, rotate in reverse to group
them if necessary, and contract by the equivalence made from B3 and B2
with Ad and DEF_EQUIV_S. Each contraction reduces the number of leaves.
Each completed factor leaves a strictly smaller tail. The traversal uses
explicit stacks. It can generate quadratically many edits and rescan
subtrees for membership, without enumerating permutations.

Replay the source path and then the inverse target path. Identical final
edits cancel. A first forward root law can start the proof directly.
Otherwise use reflexivity for a conjunction equivalence. For an arrow
with equal supports, rewrite the consequent of identity. For a proper
subset, take B2 from the desired product paired with the residual
product, and rewrite its antecedent. Every exchange, rotation and
duplicate change uses a proved equivalence at one exact occurrence.
For example, the planner cannot use an arrow as the law in Sb.

For disjunction, set D(t) to `~t` at opaque leaves and replace each
disjunction branch by conjunction of the two child images. The plan
changes X to `~D(X)`. A singleton needs double negation. At a branch,
transform disjunctive children first, expand DEF_OR, then remove the
resulting double negations on those children by reverse Sb. Reverse the
edits to return to surface syntax. In an equivalence, perform conjunction
rearrangement under the outer negation. In an arrow from Y to X, first
prove the arrow from D(X) to D(Y). Specialize the existing contraposition
construction to that proved arrow. Expand DEF_STRICT_IMP, commute the
conjunction at arg.arg, insert double negation at arg.arg.right and
contract. This gives the arrow from `~D(Y)` to `~D(X)`. Undo the endpoint
plans separately. No modal lifting principle enters this construction.

### Worked S1 examples

- For `((r & p) & q) <=> (p & (q & r))`, swap inside the left pair,
  rotate, then swap the tail. The representative is `p & (q & r)`.
- For `((p & q) & p) <=> (p & q)`, expose p twice, group the two
  copies and use reverse idempotence at the left child.
- For `((p & q) & r) strictif (p & r)`, start with B2 on `p & r`
  and q. Rotate the antecedent, exchange r and q, then rotate back.
  The two rotations share a checked 12.5 template.
- For `p strictif (p | q)`, contrapose B2 on `~p` and `~q`, eliminate
  double negation on the left and contract DEF_OR on the right.
- For `((p | q) | r) <=> (p | (q | r))`, the two dual products are
  `((~p & ~q) & ~r)` and `(~p & (~q & ~r))`. One rotation under
  negation connects them.
- In `((<>~p & q) & (r strictif p)) strictif ((r strictif p) & <>~p)`,
  the implication and the modal formula each count as one factor.
- For `p <=> (p | p)`, start with the B5-free double-negation proof
  using S1-009 and elimination. Expand the inner `~p` by idempotence,
  then contract DEF_OR. This takes 49 reachable nodes.

### Resource interpretation

Each support comparison (factor_analyses), accepted proposal
(algebraic_plans), planned edit (algebraic_edits), uncached law
(algebraic_laws), replayed edit (algebraic_steps), contraposition and
final offer consumes a candidate. The width heuristic, factor scans,
sorting and path selection are local work bounded by input size.
Conjunction macros reserve depth two for local laws and their application.
Dual macros reserve three for endpoint conversion as well. Ordinary
parents add depth as before. Macro edits are charged individually even
when the whole construction is a single search fact. Search states and
formula bounds apply to public obligations and admitted facts. Internal
law instances and converted formulas can be larger. Final admission
checks the reachable DAG against the node limit and forbidden schemas.

Trace events record proposed supports and counts, residuals, the common
product, edit paths, directions and rejected plans. The summary reports
the winning route, native histogram and dependencies. Repeated local laws
share session references (algebraic_reuses). A single rotation uses the
derived constructor. Multiple rotations can share one checked template
through simultaneous Sa. Double-negation instances normally use the
reduced proof, with a B5 route when required. Disabling direct matching
also excludes using the root projection as the B2 seed of a subplan.

The planner is sufficient for many homogeneous goals. It does not search
all groupings, solve arbitrary equivalence between opaque factors, infer
distributivity or decide failures. Local strategy order can affect proof
size and which alternatives fit the remaining budget.

## Global proof planning in M4.3B

The [agenda](../src/lewis_prover/search/global_planner.py) runs by
default after the local backward and forward queues drain. Both phases
share a session and the same counters. A hard resource stop can prevent
the agenda from starting. A one-node schema success still returns
immediately. No mode changes the frozen native proof language.

| Python option | CLI | Effect |
|---|---|---|
| global_search=False | --no-global | Keep the local strategies |
| global_only=True | --global-only | Start with the agenda after seeding and root identity or factor attempts |
| improve=True | --improve | Verify a first proof, then try to reduce its reachable cost |

Use one scheduling option at a time. In Python global_only takes
precedence for discovery. Disabling backward search disables the default
fallback. For exact and matching ablations see SEARCH_BENCHMARKS.md.
The existing exact and direct flags continue to control seeding.
In particular, subgoals can use templates even with direct disabled.

An obligation has alternative plans. Each plan specifies all required
premises. The queue orders plans lexicographically by missing premise
count, then by five times obligation level plus a rule weight, capped
parent cost divided by ten, total premise size divided by eight, and
twice the uncovered required schema count. Integer divisions round down.
Parent cost uses the first fact per solved premise and caps the sum at
80. Weights are 1 for conversion, 3 for chaining, 9 for contraposition
and 2 otherwise. This ranks opportunities heuristically. Admission
counts the actual reachable union of ancestors. A serial number breaks
ties and every eighth removal takes the oldest pending plan.

The search proposes intermediate terms from endpoints, projections,
modal layers, incoming and outgoing edges, equivalence neighbors,
sorted factor products, intersections and residuals. It considers
conversions, shrinking edits, a double-negation expansion at a possible
actuality premise, and direction, contextual, detachment and chain
plans. For example, to prove `~(q | p) strictif ~((p | q) & r)`,
prove `((p | q) & r) strictif (q | p)` through `p | q` and use checked
contraposition. For `~<>p strictif ~p`, actuality at ~p gives
`~<>~~p strictif ~p`. Reverse Sb uses double negation at left.arg.arg.
The historical possibility proof depends on A7, so the agenda avoids
using contraposition of that proof as an alternative A7 discovery.

Each distinct plan costs a candidate. Expanding missing premises uses
the normal state budget, and each construction goes through the normal
offer checks. Only the first 16 conversion variants are considered per
expansion. A goal expands again only at a shallower level. A plan
subscribes to each premise and wakes when new facts arrive. Each tuple
of actual proof references fires once per plan. Self and root premise
edges are excluded. Cycles lacking evidence cannot fire. New facts can
suggest further middle terms. Dependency alternatives share the same
basis and policy for the duration of a call. The trace records proposals,
selections, expansions and admissions. Summary counters distinguish
middle proposals, queue removals, suspensions and unresolved plans.

[Optional improvement](../src/lewis_prover/search/improve.py) replays
the verified DAG in dependency order. A node can reuse an earlier
reference with the same surface conclusion and primitive dependency set.
Each visit consumes one candidate. Up to 24 further agenda removals
can seek a competing composition when global and backward search are
enabled. Only a strictly smaller reachable proof that passes export and
verification replaces the incumbent. Resource exhaustion here retains
a verified proof. The plan for native sharing describes the original
construction. The delivered rule counts and size describe the new DAG.
This procedure can miss cheaper alternatives and does not certify
optimality.
