# Native derived proofs

M3 core is in development. Modal families and bridge replay are pending.
Run from the repository root with Python 3.12 and the project dependencies.

```sh
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
python -m lewis_prover.derived 12.44 '~<>q' 'p&q' --no-b5 --output "$d/cp"
python -m lewis_prover verify "$d/cp/proof.json"
cat "$d/cp/summary.json" "$d/cp/proof.txt"
```

Use a fresh child directory. The other construction is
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
