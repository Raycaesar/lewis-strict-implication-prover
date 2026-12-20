# Historical regression tests

[The corpus](../../proofs/historical/) contains 20 proofs of 19 distinct goal ASTs in S1–S5.
`test_corpus.py` checks independently specified goals, exact bases and
schema sets, catalogue data, production rendering, regeneration and CLI
acceptance. Each node is mutated separately, including roots with synchronized
goals. Rejections must identify the expected defect.

Two further checks separate kernel acceptance from corpus requirements.
For every ID a valid proof of a different goal must fail the identity check.
For S1-009 through S1-011, S3-001, S4-001, S4-002 and S5-002 through
S5-005, replacing McKinsey's derivation by a legal B5 instance and pruning unused steps must pass M1 and fail the
dependency check. For S5-001 we adjoin B5 and project the same goal
using B2 and Smp. M1 accepts this proof and the corpus rejects its extra
dependency. Separate tests reject C11 on the alternative basis and C10
or C12 on the primary basis.

For S5-002, the same single-node C11 instance passes on the primary
basis and fails on the alternative basis. The expanded proof fails on
the primary basis. Tests also reject either implication in place of
C10.1 equivalence, reversed replacement, shifted paths and forged
dependency lists.

For S5-004 and S5-005, the single-node C10 and C12 instances pass on
the alternative basis. Their expanded proofs check on the primary basis.
Every S5 certificate fails after switching only its basis or declaring
a mixed basis. S5-003 checks the individual replacements in item (12).

## Every positive test should have adversarial variants

Examples:

- wrong substitution map;
- non-uniform substitution;
- wrong schema label;
- use of B8 in S1;
- use of A8 in S2;
- malformed strict-detachment antecedent;
- replacement at the wrong path;
- replacement without an `equiv_s` premise;
- cyclic proof-DAG dependency.

A trusted checker is only useful if these are rejected.
