# Lewis S1–S5 Native Syntactic Prover

Native syntactic proof infrastructure for C. I. Lewis's strict-implication
systems S1–S5.

## Current status

**M0.6 foundational specification frozen.**

Work Max certified exact commit
`21117f3da827f873c3ed88b578a1681aabfca7ac` with the verdict
`M0 FOUNDATIONAL SPECIFICATION CERTIFIED`. The administrative freeze is now
recorded.

The formula/definition ASTs, normalized S1–S5 bases, and S5 bridge orientation
are unchanged.

**M1 trusted kernel independently certified.**

The independent verdict `M1 TRUSTED KERNEL CERTIFIED` applies to commit
`775c8ed2b78f7d1dfde8da19dc7da0dbd68a0d39` and Git tree
`e9d8397c6093c638a3e5c1761a532df312719872`.
[Hosted CI run 34302821944](https://github.com/Raycaesar/lewis-strict-implication-prover/actions/runs/34302821944)
passed on that commit. The independent suite passed all 1,463 tests.

The [M2 candidate](docs/ROADMAP.md#m2--historical-regression-corpus) has
20 standalone certificates for 19 distinct goal ASTs across S1–S5.
Two proofs establish A7. The [S5 recovery table](proofs/historical/#s5-recoveries)
links the C10, C11 and C12 instances to their checked proofs and primitive
dependencies. The M2 tree passed independent local review. Hosted CI for
M2 and M3 needs separate confirmation at each exact commit.

The [M3 derived library](docs/DERIVED.md) passed independent local review
at `1d9d456`. M3.1 adds [Feys reconstructions](docs/FEYS_RECONSTRUCTION.md)
and [checked replay across normalized bases](docs/SYSTEM_BRIDGES.md). Run `PYTHONPATH=src python -m lewis_prover.derived --list` for
native proof examples. The original verifier remains the acceptance boundary.

**M4.3B local search candidate, pending independent audit.**
The searcher schedules intermediate obligations and constructs conjunction and disjunction rearrangements,
removes repeated factors and proves directed factor inclusions.
Each step uses native proof operations. See [bounded proof search](docs/SEARCH.md)
and [benchmarks](docs/SEARCH_BENCHMARKS.md). From the checkout root run

```sh
export PYTHONPATH="$PWD/src"
d=$(mktemp -d)
python -m lewis_prover.search prove --system S1 --goal '(p & (q & r)) strictif r' --output "$d/run"
python -m lewis_prover verify "$d/run/proof.json"
```

## Sole certificate authority

The sole machine-readable certificate contract remains:

```text
spec/rules.yaml#canonical_certificate_contract
```

The document-decoding rule is a subtree of that same authority:

```text
spec/rules.yaml#canonical_certificate_contract.document_boundary
```

No `certificate_serialization` mirror or second executable certificate grammar
is reintroduced.

## Canonical trusted serialized form

M0.6 accepts exactly one trusted serialized certificate form at the kernel
boundary:

```text
strict UTF-8 JSON object
```

Duplicate object-member names are rejected recursively before construction of
the logical mapping. A first-wins/last-wins decoder is nonconforming.

Other import/UI formats may exist only outside the trusted boundary and must be
converted to this canonical JSON form first.

## Validation

Prefer:

```bash
bash scripts/run_m0_checks.sh
```

or, with the project virtual environment activated:

```bash
python scripts/validate_spec.py
python scripts/validate_source_register.py
python scripts/validate_spec.py --freeze
python scripts/validate_source_register.py --freeze
python -m pytest
```
