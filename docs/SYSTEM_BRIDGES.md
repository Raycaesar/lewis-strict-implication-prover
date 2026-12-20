# Native proof replay for M4.1

Use a checkout with the project dependencies and run from its root.
The local M3.1 candidate starts at M3 commit
`1d9d456d32b72501198391fdea44fb4907d7e6dc`.
See [Feys](FEYS_RECONSTRUCTION.md) for notation, sources and the derivation.

## Generate and check complete certificates

```sh
set -eu
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
echo "$d"
python -m lewis_prover.derived --list
for name in 32.02 33.31 G A8 60.43 B8
do
    python -m lewis_prover.derived "$name" p q --no-b5 --output "$d/$name"
done
python -m lewis_prover.derived 33.11 p --output "$d/33.11"
python -m lewis_prover.derived 32.12 p q r --output "$d/32.12"
python -m lewis_prover.derived 33.4 p q r --output "$d/33.4"
python -m lewis_prover.derived A8 'q & p' 'p strictif q' --require C10 --forbid A8 --output "$d/instance"
cmp "$d/A8/proof.json" proofs/derived/A8.json
for f in "$d"/*/proof.json
do
    python -m lewis_prover verify "$f"
done
```

Each directory contains the full native proof.json, a proof.txt rendering
and summary.json. Policy names are case-sensitive frozen schema IDs.
An excluded schema can be forbidden. A required one must occur in the
reachable checked proof. Overlap is an error, including with --no-b5.

Call `f = s.feys()` on a Modal session. Keep f for local sharing.
The following counts use the displayed atomic arguments on fresh builders.
D denotes B1 B2 B3 B6, F adds B4 to D and K adds C10 to F.

| CLI | Builder | Basis | Nodes | Actual dependencies |
|---|---|---|---:|---|
| 32.02 | f.strict(p,q) | S1 | 53 | D |
| 32.12 | f.exportation(p,q,r) | S1 | 80 | F |
| 33.11 | f.necessity(p) | S1 | 13 | B2 B3 B6 |
| 33.31 | f.distribution(p,q) | S1 | 207 | F |
| G | f.g(p,q) | S1 | 255 | F |
| 33.4 | f.lemma(p,q,r) | S1 | 277 | F |
| Python only | f.persistence(StrictImp(p,q)) | S4 | 56 | D C10 |
| A8 | f.a8(p,q) | S4 | 297 | K |
| 60.43 | f.monotone(p,q) | S4 | 299 | K |
| B8 | f.b8(p,q) | S4 | 302 | K |

For 32.311 use `f.compose(h,k)` with two same-session proof references.
The result size includes their ancestors. For the original S3 primitive
route use `s.monotone(x,y)` on S3. Direct S4 construction uses S1-009
in the historical corpus. Replay reads the checked-in A8.json next to
that corpus under ../derived, verifying its basis, proof ID, goal and
dependencies on each replay. The file can be reproduced by the CLI above.

## Explicit routes

| Constant | Exact basis | Additional primitive over S1 |
|---|---|---|
| S1 | S1_B1_B7 | none |
| S2 | S2_B1_B8 | B8 |
| S3 | S3_B1_B7_A8 | A8 |
| S4 | S4_B1_B7_C10 | C10 |
| PRIMARY | S5_PRIMARY_B1_B7_C11 | C11 |
| ALT | S5_ALT_B1_B7_C10_C12 | C10 C12 |

| From | To | Authorized recovery |
|---|---|---|
| S1 | S2 | shared primitives only |
| S2 | S3 | B8 via S3-001 |
| S3 | S4 | A8 via proofs/derived/A8.json |
| S4 | PRIMARY | C10 via S5-004 |
| S4 | ALT | shared primitives only |
| PRIMARY | ALT | C11 via S5-002 |
| ALT | PRIMARY | C10 via S5-004 and C12 via S5-005 |

`replay_path` accepts a tuple of distinct bases joined by these edges,
including (S1,S2,S3,S4,PRIMARY) and (S2,S3,S4,ALT). Selecting a path
authorizes the indicated replacements. A round trip takes two separate
calls. Every step produces checked bytes and a source ID to destination
ID mapping. Policy constrains the final delivery. To impose separate
intermediate constraints, call Modal.replay once per edge.

```python
from pathlib import Path
from tempfile import mkdtemp
from lewis_prover.derived import Modal, Policy
from lewis_prover.derived.modal import S2, S3, S4, PRIMARY, ALT, replay_path
from lewis_prover.kernel import instantiate_schema, load_frozen_spec
from lewis_prover.syntax import Atom

spec = load_frozen_spec()
corpus = Path("proofs/historical")
out = Path(mkdtemp())
print(out)
s = Modal(spec, "S4", S4, corpus)
p, q = Atom("p"), Atom("q")
goal = instantiate_schema("A8", dict(P=p, Q=q), spec)
proof = s.export(s.feys().a8(p, q), goal)
(out / "A8.json").write_bytes(proof.raw)
policy = Policy(forbid=frozenset({"A8", "B8", "B5"}))
direct = s.replay((corpus / "s3/S3-001.json").read_bytes(),
                  source_basis=S3, replace=frozenset({"A8"}), policy=policy)
print(direct.mapping, direct.result.dependencies)
raw = (corpus / "s2/S2-001.json").read_bytes()
for dest in (PRIMARY, ALT):
    for i, step in enumerate(replay_path(spec, corpus, raw, (S2, S3, S4, dest),
                                         policy=policy)):
        (out / f"{dest}-{i}.json").write_bytes(step.result.raw)
        print(step.result.checked.certificate.goal, sorted(step.result.dependencies))
```

## Why the translation works

At a source A8 leaf, the closed S4 proof has just p and q in its
conclusion. Append one simultaneous Sa mapping them to the original
schema arguments. Even a swap or a replacement containing p and q works
because Sa does not substitute recursively into replacement values.
The same reasoning applies to the other recoveries.

Induct over a topological order. Every shared postulate retains its
substitution. Every excluded postulate has the exact destination root
above. Given unchanged ordered parent conclusions, Sa has the same
domain, Sb the same directed equivalence and occurrence, Ad and Smp the
same operands, and definition conversion the same redex. Repeated edges
remain repeated. Thus each node and in particular the root keeps its
surface formula. Shared closed templates are acyclic ancestors, scoped
to one replay. This establishes theorem inclusion for normalized S3 into
S4 and similarly for each edge. Compose the inclusions along a path.
The two S5 directions give equality of theorem sets.

For S3-001 the node counts are 39 → 336 → 401 (PRIMARY) or 336 (ALT).
For S3 monotone and dual each gives 60 → 357 → 422 or 357.
For S2-001 the counts are 6 → 45 → 342 → 407 or 342.
In these runs S3 uses D plus A8, S4 and ALT use K, and PRIMARY uses
F plus B7 and C11. S1-009 keeps D and 28 nodes throughout.

These checks establish positive derivations. Independence, strictness
of inclusion and least-system decisions require separate negative
evidence. Replay failure supplies no such evidence. M1 verifies individual
documents. The general induction is a mathematical argument.
