# Historical regression tests

[The first S1 corpus](../../proofs/historical/s1/) contains eight modern
reconstructions. `test_s1.py` checks independent targets, exact basis,
catalogue data, primitive dependencies, rendering, regeneration and the
production CLI. Each node is mutated separately. A mutated root also gets
a matching goal so inference checking must catch the defect. Targeted attacks
assert the failing node and rejection category.

## Remaining queue

### S2

- theorem whose proof genuinely requires the B8 extension relative to the selected proof route.

### S3

- theorem/proof using A8.

### S4

- theorem/proof using C10.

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
