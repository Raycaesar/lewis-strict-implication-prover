# Historical regression tests

[The corpus](../../proofs/historical/) contains thirteen proofs in S1–S4.
`test_corpus.py` checks independently specified goals, exact bases and
schema sets, catalogue data, production rendering, regeneration and CLI
acceptance. Each node is mutated separately, including roots with synchronized
goals. Rejections must identify the expected defect.

Two further checks separate kernel acceptance from corpus requirements.
For every ID a valid proof of a different goal must fail the identity check.
For S1-009, S1-010, S3-001 and S4-001, replacing McKinsey's derivation by
a legal B5 instance and pruning unused steps must pass M1 and fail the
dependency check.

## Remaining queue

### S5

- theorem/proof using C11;
- C10/C12/C11 bridge regression associated with the Shen material.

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
