# Historical theorem corpus

The thirteen certificates are independent native proofs. Each catalogue
records a proof's declared system, basis, goal AST, actual schema and rule
dependencies, and provenance. Paths are relative to the catalogue. The system
identifies the basis used for verification. In particular, S3-001 proves
the S2 postulate B8 in S3. No least-system or schema independence result
follows from these dependency lists.

| Catalogue | Added in M2.2 | Goal | Printed source |
| --- | --- | --- | --- |
| [S1](s1/catalogue.json) | [S1-009](s1/S1-009.txt) | p ⥽ ∼∼p | McKinsey, Theorem 4, pp. 426–427 |
| [S1](s1/catalogue.json) | [S1-010](s1/S1-010.txt) | ∼◇p ⥽ ∼p | L&L 18.41, p. 163 and A7, p. 493 |
| [S2](s2/catalogue.json) | [S2-001](s2/S2-001.txt) | ◇(p ∧ q) ⥽ ◇q | L&L 19.13, p. 167 |
| [S3](s3/catalogue.json) | [S3-001](s3/S3-001.txt) | ◇(p ∧ q) ⥽ ◇p | Parry, pp. 137–138, 19.01 |
| [S4](s4/catalogue.json) | [S4-001](s4/S4-001.txt) | ◇◇p ⥽ ◇p | L&L Appendix II, C10.1, p. 497 |

See the [S1 notes](s1/README.md) for the first eight proofs and McKinsey's
reduction. Source IDs refer to the [source register](../../audit/m0/source_register.yaml).
All proofs are modern reconstructions. An attested derivation means the scan
supplies an argument or explicit proof references. The DAG structure, expanded
steps and choice to remove primitive B5 belong to this reconstruction.

## Reading the modal proofs

- **S2.** L&L 19.13 instantiates 19.01 with the variables exchanged.
  The two B1 instances give 12.15 by adjunction and definition contraction.
  One reverse replacement under the left possibility gives the goal.
- **S3.** Parry p. 137 displays 11.1–11.4, 11.6, 11.7 and 30.1/A8.
  Page 138 credits McKinsey for 11.5 and cites 11.2, 30.1 and 12.44
  for 19.01. The certificate detaches ∼◇p ⥽ ∼◇(p ∧ q) and expands
  the required instance of contraposition. This leaves the general
  A-series comparison open.
- **S4.** L&L p. 497 displays both implication and equivalence for C10.1.
  We follow argument (b) from C10 at ∼p to the implication. Lines 35–37
  remove the two doubled negations of p and then the doubled negation
  of ◇p. The reverse implication and the displayed equivalence are outside
  this certificate.

For the last two proofs the relevant printed principles are L&L 12.3
(p. 130) and 12.44 (p. 131). From ∼A ⥽ ∼B the construction exposes
∼◇(∼A ∧ ∼∼B), commutes the factors, replaces ∼∼B by B and contracts
to B ⥽ A. Only this needed transformation is expanded. Neither historical
theorem number is a certificate rule.

## Reproduction

Run from the repository root with the existing project environment active.

```bash
PYTHONPATH=src python -m scripts.build_historical_corpus
PYTHONPATH=src python -m lewis_prover verify proofs/historical/s3/S3-001.json
PYTHONPATH=src python -m pytest tests/historical
```

Use `--output DIRECTORY` with the builder to create a separate tree.
The untrusted builders check each serialized proof before exporting its
production rendering. The verifier reads only that certificate and the
frozen specification. The regression suite compares generated JSON and
text byte for byte and independently checks the exact dependency sets.
