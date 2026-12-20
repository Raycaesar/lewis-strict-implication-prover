# Native derived proofs

M3.1 extends the reviewed M3 library with [Feys proofs](FEYS_RECONSTRUCTION.md)
and [normalized system replay](SYSTEM_BRIDGES.md).
Run from the repository root with Python 3.12 and the project dependencies.

```sh
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
python -m lewis_prover.derived 12.44 '~<>q' 'p&q' --no-b5 --output "$d/cp"
python -m lewis_prover verify "$d/cp/proof.json"
cat "$d/cp/summary.json" "$d/cp/proof.txt"
```

Use a fresh child directory. Another construction is
`12.6 p q r`. Supply repeated `--require` and `--forbid` for primitive constraints,
or `--goal` for an extra surface check. Omit `--no-b5` for direct B5.

## Python

```python
from pathlib import Path
from lewis_prover.derived import Core, Policy
from lewis_prover.kernel import load_frozen_spec
from lewis_prover.syntax import Atom, And, StrictImp

s = Core(load_frozen_spec(Path.cwd()), "S1", "S1_B1_B7")
p, q = Atom("p"), Atom("q")
h = s.postulate("B1", P=p, Q=q)
k = s.postulate("B2", P=p, Q=q)
eq = s.commute(p, q)
aligned = s.sb(eq, k, "left")
proof = s.chain(h, aligned)
out = s.export(proof, StrictImp(And(p, q), p),
               policy=Policy(forbid=frozenset({"B5"})))
print(out.text, sorted(out.dependencies))
```

A Core session accepts the exact registered system and basis. It uses only B1–B7
for these constructions, so any frozen basis admitting them works. Keep the
returned Ref objects in the issuing session. Every call creates fresh steps.
Reusing a reference shares that subproof, including repeated ordered edges.
Only the requested root and its ancestors are serialized. Result.raw is checked
by M1, Result.ids maps references to final IDs, and Result.rules counts native
steps. PolicyError signals a dependency constraint or excluded primitive.
TargetError signals a delivery mismatch. M1 CertificateValidationError reports
a rejected document. Previously created references remain usable after failure.

- `postulate("B2", P=x, Q=y)` requires exact schema arguments.
  `sa(h, p=x, q=y)` applies a nonempty simultaneous object substitution once.
  Identity substitutions add a step. Reuse h directly for no substitution.
- `ad(h,k)`, `smp(antecedent,arrow)`, `sb(eq,h,*path,reverse=False)` and
  `convert(h,definition,direction,*path)` preserve surface structure.
  Paths use left, right and arg. The empty path selects the root.
- `import_bytes(raw)` checks the entire original document and requires the same
  basis. Explicit source_basis permits direct replay only if every primitive
  is admitted. Pass proof_id, goal and policy for additional checks.
  `template(corpus,name,basis,goal,expected)` requires an exact dependency set
  and reads the original file afresh. Supply Path("proofs/historical") or an
  equivalent external root. No catalogue grants admission.
- `identity(x)` chains B3 and B2. `chain(h,k,*more)` needs matching strict
  arrows, adding Ad, B6 and Smp per link. `project(pair,right=True)` adds
  B1 before B2. The left projection uses B2 alone.
- `equivalence(h,k)` contracts opposite arrows after Ad. `directions(eq)`
  expands and projects both. `reflexive(x)`, `symmetric(eq)`,
  `transitive(a,b)` and `congruence(eq,context,*path)` construct literal
  strict equivalences. Congruence changes one occurrence on the right via Sb.
- `commute(x,y)` uses B1 twice. `associate(x,y,z)` proves
  ((X ∧ Y) ∧ Z) ≡ₛ (X ∧ (Y ∧ Z)) via B4 and four explicit swaps in the converse.
  `eliminate(x)` expands identity at ∼X, swaps, then contracts.
  `double(x)` combines this with B5. Pass reduced=Path("proofs/historical")
  to double, contraposition, contrapose, uncontrapose or rotate to use
  S1-009 with a final Sa instead.
- `contraposition(x,y)` proves (X ⥽ Y) ≡ₛ (∼Y ⥽ ∼X).
  `contrapose(h)` requires a proof of X ⥽ Y. `uncontrapose(k)` takes
  ∼X ⥽ ∼Y to Y ⥽ X. `rotate(x,y,z)` proves
  ((X ∧ Y) ⥽ Z) ≡ₛ ((Y ∧ ∼Z) ⥽ ∼X). Both closed constructions
  expand only the right side of equivalence reflexivity, reassociate if
  needed, commute, introduce double negation and contract.

See Lewis and Langford, *Symbolic Logic*, printed pp. 127–132 (12.1, 12.15,
12.3, 12.44 and the selected parts of 12.5 and 12.6), and McKinsey (1934),
Theorem 4, printed pp. 426–427. These are modern constructions of the
statements. No priority, minimality or independence claim follows.

## Modal examples

```sh
set -eu
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
echo "$d"
python -m lewis_prover.derived --list
python -m lewis_prover.derived 12.44 '~<>q' 'p&q' --no-b5 --output "$d/cp"
python -m lewis_prover.derived monotone 'p | q' '~p' --output "$d/s3"
python -m lewis_prover.derived fold 'p <=> <>q' --layers 6 --output "$d/s4"
for b in S5_PRIMARY_B1_B7_C11 S5_ALT_B1_B7_C10_C12
do
  python -m lewis_prover.derived combined '(p strictif q) | (q <=> <>p)' --basis "$b" --no-b5 --output "$d/$b"
done
for f in "$d"/*/proof.json
do
  python -m lewis_prover verify "$f"
  cat "$(dirname "$f")/summary.json"
done
```

The first listed basis is the CLI default. The session API takes the exact
basis explicitly. A missing file, excluded schema, wrong goal or policy
failure stops generation before the output directory is created.

```python
from pathlib import Path
from lewis_prover.derived import Modal, Policy
from lewis_prover.derived.modal import ALT, PRIMARY, S3
from lewis_prover.kernel import load_frozen_spec
from lewis_prover.syntax import Atom, And, Poss, StrictImp

spec = load_frozen_spec(Path.cwd())
corpus = Path("proofs/historical")
s = Modal(spec, "S3", S3, corpus)
p, q = Atom("p"), Atom("q")
h = s.postulate("B2", P=p, Q=q)
proof = s.export(s.lift(h), StrictImp(Poss(And(p, q)), Poss(p)))
dual = s.lift(h, dual=True)
target = Modal(spec, "S5", ALT, corpus)
original = (corpus / "s5/S5-001.json").read_bytes()
run = target.replay(original, source_basis=PRIMARY, replace=frozenset({"C11"}),
                    policy=Policy(forbid=frozenset({"B5", "C11"})))
print(run.mapping, run.result.dependencies)
```

## Construction and source guide

In this table N(X) abbreviates ∼◇∼X in prose. P and T denote the primary
and alternative S5 bases. R denotes B1, B2, B3, B4, B6, B7 and D denotes
B1, B2, B3, B6. Counts and dependencies describe these constructions only.
For the first three rows use the reduced option. The direct option for
12.44 and 12.6 adds B5. All closed entries take arbitrary object formulas.
The examples use the names printed by `--list`.

| Example | Target | Basis and route | Reachable primitives | Printed source |
|---|---|---|---|---|
| 12.5 p q r | ((X∧Y)∧Z) ≡ₛ (X∧(Y∧Z)) | S1, B4 both ways with swaps | B1 B4 | 132 |
| 12.44 p q | (X ⥽ Y) ≡ₛ (∼Y ⥽ ∼X) | S1, rotate factors in expansion | D | 131 |
| 12.6 p q r | ((X∧Y) ⥽ Z) ≡ₛ ((Y∧∼Z) ⥽ ∼X) | S1, 12.5 then rotation | D B4 | 132 |
| actuality p | N(X) ⥽ X | S1-006 + Sa | B1 B2 B3 B4 B7 | 163, 18.42 |
| a7 p | ∼◇X ⥽ ∼X | S1-007 or S1-010 + Sa | R B5 or R | 163, 493 |
| possible p | X ⥽ ◇X | S1-008 + Sa or reverse 12.44 on reduced A7 | R B5 or R | 163, 18.4 |
| iterate p | ◇X ⥽ ◇◇X | S1-011 + Sa | R | 163, 497 |
| projection p q | ◇(X∧Y) ⥽ ◇Y | S2 B8 or S3 lift of B2, then swap via Sb | B1 B8 or D A8 | 167, 19.13 and Parry 138 |
| monotone p q | (X ⥽ Y) ⥽ (◇X ⥽ ◇Y) | S3, reverse 12.44 on A8 consequent | D A8 | 131, 493 and Parry 137–138 |
| dual p q | (X ⥽ Y) ⥽ (N(X) ⥽ N(Y)) | S3, reverse 12.44 on A8 antecedent | D A8 | modern composition |
| fold p --layers 4 | ◇ᵏX ≡ₛ ◇X | S4, S4-001 and S1-011, Ad and contraction, then Sa and right Sb | R C10 for k ≥ 2 | 497, C10.1 and modern iteration |
| C10 p | N(X) ⥽ N(N(X)) | P expands S5-003 and projects left, T primitive | R C11 or C10 | 497–498 (12) |
| C11 p | ◇X ⥽ N(◇X) | P primitive, T replaces ◇◇X in C12(◇X) using collapse | C11 or R C10 C12 | 497–498 (14) |
| C12 p | X ⥽ N(◇X) | P chains reduced possible with C11, T primitive | R C11 or C12 | 497–498 (13) |
| c11-equiv p | ◇X ≡ₛ N(◇X) | both, add actuality at ◇X | B1 B2 B3 B4 B7 C11 or R C10 C12 | 163, 497 |
| combined p | ◇◇X ≡ₛ N(◇X) | both, collapse then C11 equivalence | R C11 or R C10 C12 | modern composition |

Use `s.a7(x, reduced=False)` and `s.possible(x, reduced=False)` for the direct
versions. Python defaults to reduced for those two and both S3 lifts.
`s.projection(x,y)` selects the first projection, with right=True for the
second. `s.monotone(x,y,dual=True)` selects the second S3 law.
`s.fold(x,k)` rejects nonpositive or noninteger counts. One layer uses
reflexivity (B2 B3 B6). Each further collapse needs a checked proof of
both directions. In P, `collapse` replays S4-001 replacing C10 by S5-004.
Use `s.s5("C10",x)` and similarly for C11 and C12, or call
`s.c11_equivalence(x)` and `s.combined(x)`. For a historical comparison
use `s.sa(s.bridge("C10"), p=x)` in P, likewise C12 in P and C11 in T.

Page numbers refer to the printed 1959 Dover corrected second edition
of Lewis and Langford (1932 first edition, frozen ID LL1932). Printed
131–132 correspond to scan pages 138–139. Appendix II p. 498 assumes
A1–A8 or B1–B9 in that paragraph. Page 501 lists the two S5 presentations
over B1–B7. The p. 492 footnote 1 credits Y. T. Shen only for the proof
of (14) on p. 498. See [Shen comparison](../proofs/historical/s5/SHEN.md).
Parry (1939), pp. 137–138, gives the reduced list including 30.1 and
cites 11.2, 30.1 and 12.44 for 19.01. McKinsey supplies 11.5.
Feys 51.12 on printed p. 81 matches A8. Compare 50.01 on p. 79
and 60.43 on p. 93 for the positive strict form.

## Why the two S5 bases prove the same formulas

For each object formula X, append Sa with p mapped to X to S5-002
in T to recover C11(X). In P use S5-004 and S5-005 in exactly the
same way for C10(X) and C12(X). These closed proofs use only primitives
of their destination. Their internal substitutions remain unchanged.

Induct in topological order over a finite native proof DAG. Keep each
common postulate instance. For each exclusive instance insert its
destination proof with fresh IDs, recording the replacement root.
Every other step has the same ordered parent conclusions, including
repeated edges. Thus Sa has the same domain, Sb the same equivalence
and selected occurrence, conversions the same redex and Ad and Smp
the same operands. Copying each justification with mapped parents
preserves its surface conclusion. All inserted proofs are closed and
use earlier vertices internally. No reverse expansion or cycle is
needed. The translated root proves the same formula. Applying the
argument in both directions proves equality of the two theorem sets.

This is a mathematical argument. The finite regression exercises all
five S5 files in both directions. The replay API only uses explicitly
permitted replacements with fixed destination templates (also B8 via
S3-001 and C10 for S4 proofs into P). It rechecks input bytes on every
call and shares template roots within a single replay. Missing bridges
signal a tool limitation. M3.1 adds the S4 proof of A8 and bounded
paths. The full A-series comparison, least-system inference, automated
search and formal verification of this metatheorem remain open.
