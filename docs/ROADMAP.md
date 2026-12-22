# Roadmap

## Governing principle

Search may use sophisticated modern algorithms, but every accepted proof must compile to a native syntactic certificate licensed by the selected normalized Lewis system.

---

# M0 — Specification normalization

**M0.6 foundational specification frozen.**

### Deliverables

- [x] `spec/language.yaml`
- [x] `spec/rules.yaml`
- [x] `spec/schemas.yaml`
- [x] `spec/systems.yaml`
- [x] foundational documentation skeleton
- [x] source/provenance register for every primitive schema and operation
- [x] first direct source pass against L&L Appendix II and Chapter VI
- [x] structural consistency check between all four YAML files
- [x] source-register referential-integrity validator
- [x] exact audit of strict-equivalence definition/status
- [x] exact audit of definition expansion/contraction policy
- [x] close all M0 blockers in `audit/m0/foundational_obligations.yaml`
- [x] independent Work Max foundational audit

### Exit criterion

All calculus-level ambiguity is resolved and the specification is marked:

```text
M0 FROZEN
```

No prover code should define a competing calculus.

---

# M1 — Tiny trusted kernel

**Independently certified.** The verdict `M1 TRUSTED KERNEL CERTIFIED` covers
commit `775c8ed2b78f7d1dfde8da19dc7da0dbd68a0d39` and tree
`e9d8397c6093c638a3e5c1761a532df312719872`.
[Hosted CI run 34302821944](https://github.com/Raycaesar/lewis-strict-implication-prover/actions/runs/34302821944)
passed on the certified commit. Integration merge
`5cda607b056c103f2c347de5894e0b24fe011104` preserves that tree exactly.

### Completed deliverables

- [x] immutable formula AST
- [x] YAML spec loader
- [x] schema matching
- [x] uniform substitution checker
- [x] replacement-of-equivalents checker
- [x] adjunction checker
- [x] strict-detachment checker
- [x] proof-DAG loader
- [x] proof-DAG checker
- [x] deterministic line-by-line renderer

No automatic theorem search yet.

### Exit criterion

Hand-written certificates can be checked, and malformed variants are reliably rejected.

---

# M2 — Historical regression corpus

**Independent local tree review passed.** The M2 candidate at
`58431119e79cfa01d662397a8d1afce9981d8138` has 20 certificates and
19 distinct goal ASTs. Verify hosted CI separately by exact commit.

[M2.1](../proofs/historical/s1/) covers eight S1 goals on
`S1_B1_B7`, including A7 (S1-007). Tests exercise all six certificate kinds
and reject individual mutations of every conclusion.

[M2.2](../proofs/historical/) adds McKinsey’s reduction of B5, a second
A7 proof without primitive B5, S2 projection, B8 from A8 in S3 and the
implication form of C10.1 in S4.

[M2.3 foundations](../proofs/historical/#m23-foundations) establish the
converse of C10.1 in S1, its equivalence form in S4 and the equivalence
form of C11 on the primary S5 basis. The
[Shen reconstruction](../proofs/historical/s5/SHEN.md) recovers C11
from C10 and C12 in the alternative S5 basis. In the primary basis,
S5-003 proves the auxiliary equivalence for S5-004, which recovers C10.
S5-005 recovers C12. The [S5 table](../proofs/historical/#s5-recoveries)
records the instances at p, their sources and actual dependencies.

These certificates cover individual instances. General proof translation,
the full A-series comparison, S3 inclusion in S4, least-system analysis
and automatic search remain outside this milestone.

### Initial targets

- [x] a direct S1 theorem such as reflexive strict implication;
- [x] S1 derivation of historical A7;
- [x] a nontrivial S1 theorem requiring multiple primitive steps;
- [x] a theorem characteristically using B8 in S2;
- [x] a theorem characteristically using A8 in S3;
- [x] an S4 result using C10;
- [x] an S5 result using C11;
- [x] the C10 + C12 → C11 Shen-related bridge/proof;
- [x] negative certificate tests for each rule.

### Exit criterion

The corpus passes in primitive-only mode.

---

# M3 — Certified derived-rule library

**Independent local review completed at 1d9d456.** The [untrusted library](DERIVED.md)
constructs native DAGs and supports explicit replacement experiments.
Hosted CI remains unverified for this candidate.

Import and reconstruct useful proof patterns from Feys, Parry, McKinsey, L&L, and later literature.

Every macro must expand to a checked primitive certificate.

Targets include:

- strict transitivity patterns;
- equivalence manipulation;
- useful modal transformations in diamond notation;
- basis-bridge lemmas;
- frequently needed substitution templates.

---

# M3.1 — Feys and normalized proof replay

The [Feys reconstruction](FEYS_RECONSTRUCTION.md) supplies A8 and B8
in S4. [System bridges](SYSTEM_BRIDGES.md) documents the seven directed
edges, bounded composition and native JSON interface for M4.1.
Independent review and hosted CI for this local candidate remain open.

# M4 — Automatic proof search

M4.3B is a local candidate following the M4.2 audit. The [bounded searcher](SEARCH.md)
and [benchmark suite](SEARCH_BENCHMARKS.md) cover the following strategies.

- exact theorem lookup
- schema-directed matching
- bounded forward saturation
- goal-directed backward macro search
- bidirectional search
- local ranking of templates and middle terms
- proof caching, indexed occurrence joins and backward reactivation
- structural equivalence planning with explicit definition changes
- proof-producing ACI normalization, factor projection and disjunction dualization
- bounded best-first planning and optional DAG sharing.

Search is untrusted. Completeness, least-system
analysis and proof minimization remain open.

### Required failure message

```text
NO_PROOF_FOUND_WITHIN_CURRENT_BOUNDS
```

until a decision procedure is separately certified.

---

# M5 — System bridges and least-system analysis

M3.1 supplies checked forward replay for the following inclusion targets.

Targets:

- S1 → S2
- S2 → S3
- S3 → S4
- S4 → S5
- S5 primary basis ↔ alternative C10+C12 basis

Then support:

```text
least verified system for formula
```

without conflating theorem inclusion with primitive-basis inheritance.

---

# M6 — User interface

After kernel/search APIs stabilize:

- system selector;
- formula editor;
- proof button;
- line-by-line Hilbert output;
- concise / primitive-only toggle;
- provenance panel;
- search-bound diagnostics;
- export to plain text / Markdown / LaTeX.

---

# Later milestones

Possible later work:

- syntactic decision procedures where historically/mathematically justified;
- proof minimization;
- interactive proof construction;
- article-oriented LaTeX export;
- B9/existence extensions;
- alternative historically certified presentations;
- web playground.


---

## Historical M0 milestones

The gate statements below describe each repair at the time it was made.
M0.6 closed the remaining prerequisites for M1.

# M0.3 — Foundational certificate repair

The first Work Max audit of commit
`4931e4daa124587a789ac27b841f499295facf5e` passed the formula/system layer but
did not certify the trusted certificate boundary.

M0.3 repairs:

- [x] deterministic explicit `definition_conversion`;
- [x] exact surface-AST rule matching;
- [x] strict separation of `postulate_instance` from object-level `Sa`;
- [x] one normative occurrence-path grammar;
- [x] stable basis IDs, including separate S5 primary/alternative bases;
- [x] source/provenance qualification for Parry and L&L p. 498;
- [x] audited AST fingerprint lock;
- [x] freeze-readiness validator mode;
- [x] CI coverage for governing docs/AGENTS;
- [x] Windows metadata cleanup tooling;
- [ ] exact candidate commit uploaded and CI green;
- [ ] focused Work Max closure recheck;
- [ ] `M0 FOUNDATIONAL SPECIFICATION CERTIFIED`.

M1 remains forbidden until the final item is achieved.


# M0.4 — second closure repair

Closes closed-world certificate serialization, operational S5 bridge direction, complete Parry provenance, freeze-gate mutation coverage, repair-log vocabulary, and fingerprint metadata. Awaiting exact-SHA second closure recheck before M1.


# M0.5 — single-authority freeze repair

Remove duplicate certificate-semantics mirrors, make `canonical_certificate_contract` the sole machine-readable authority, fingerprint the entire contract, replay all nine M0.4 accepted mutations, and run one narrow P2 closure recheck. M1 remains gated.


# M0.6 — duplicate-key boundary restoration

Restored the duplicate mapping/object-key rejection invariant lost during the M0.5 single-authority migration, defined the canonical strict JSON decoding boundary, and added document-level conformance fixtures. The exact-SHA recheck certified M0.6; the specification is frozen. No formula, definition, basis, or S5 bridge changed.
