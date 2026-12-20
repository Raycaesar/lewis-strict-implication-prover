# Historical theorem corpus

The 20 independent native certificates have 19 distinct goal ASTs.
S1-007 and S1-010 both prove A7. S1 has 11 certificates, S2 and S3
have one each, S4 has two and S5 has five. Local validation passed.
Independent acceptance and hosted CI for this candidate are pending.

Each catalogue
records a proof's declared system, basis, goal AST, actual schema and rule
dependencies, and provenance. Paths are relative to the catalogue. Each proof
selects one basis, including in S5 where two are available. In particular, S3-001 proves
the S2 postulate B8 in S3. No least-system or schema independence result
follows from these dependency lists.

| Catalogue | Added in M2.2 | Goal | Printed source |
| --- | --- | --- | --- |
| [S1](s1/catalogue.json) | [S1-009](s1/S1-009.txt) | p ⥽ ∼∼p | McKinsey, Theorem 4, pp. 426–427 |
| [S1](s1/catalogue.json) | [S1-010](s1/S1-010.txt) | ∼◇p ⥽ ∼p | L&L 18.41, p. 163 and A7, p. 493 |
| [S2](s2/catalogue.json) | [S2-001](s2/S2-001.txt) | ◇(p ∧ q) ⥽ ◇q | L&L 19.13, p. 167 |
| [S3](s3/catalogue.json) | [S3-001](s3/S3-001.txt) | ◇(p ∧ q) ⥽ ◇p | Parry, pp. 137–138, 19.01 |
| [S4](s4/catalogue.json) | [S4-001](s4/S4-001.txt) | ◇◇p ⥽ ◇p | L&L Appendix II, C10.1, p. 497 |

### M2.3 foundations

| Catalogue | Proof | Goal | Printed source |
| --- | --- | --- | --- |
| [S1](s1/catalogue.json) | [S1-011](s1/S1-011.txt) | ◇p ⥽ ◇◇p | L&L 18.4 at ◇p, pp. 163, 497 |
| [S4](s4/catalogue.json) | [S4-002](s4/S4-002.txt) | ◇◇p ≡ₛ ◇p | L&L C10.1, p. 497 |
| [S5](s5/catalogue.json) | [S5-001](s5/S5-001.txt) | ◇p ≡ₛ ∼◇∼◇p | L&L C11, pp. 163, 497, 501 |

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

For S3-001 and S4-001 the relevant printed principles are L&L 12.3
(p. 130) and 12.44 (p. 131). From ∼A ⥽ ∼B the construction exposes
∼◇(∼A ∧ ∼∼B), commutes the factors, replaces ∼∼B by B and contracts
to B ⥽ A. Only this needed transformation is expanded. Neither historical
theorem number is a certificate rule.

### Equivalence forms

On p. 497 L&L identify the converse of C10.1 as an instance of 18.4.
S1-011 proves it in S1 alone. S4-002 expands both S4-001 and S1-011
in the S4 basis on p. 501, sharing the McKinsey steps. Lines 68–69
adjoin the implications in that order and contract DEF_EQUIV_S.

Page 501 lists two presentations of S5. S5-001 uses only the primary
B1–B7 plus C11 presentation. Page 497 gives both forms of C11 and
indicates how to recover the second. The forward direction is C11.
For the converse, substitute ◇p for p in 18.42 (p. 163), reconstructed
as in S1-006. Lines 28–29 adjoin the directions and contract DEF_EQUIV_S.
This proof uses neither C10 nor C12 and establishes no bridge between bases.

### Shen’s direction

[S5-002](s5/S5-002.txt) proves ◇p ⥽ ∼◇∼◇p from C10 and C12 in the
alternative S5 basis. The [historical comparison](s5/SHEN.md) maps
Appendix II, p. 498 (14) to the expanded proof and explains the credit
on p. 492, footnote 1.

## S5 recoveries

Lewis and Langford, Appendix II, p. 497 gives C10, C11 and C12.
The paragraph introducing (12)–(14) on p. 498 assumes A1–A8 or B1–B9.
Page 501 lists both S5 presentations over B1–B7. The [catalogue](s5/catalogue.json)
records each recovery separately. “From” names the basis that admits the
primitive. “Into” names the basis that checks the expanded proof at p.

| Instance | Argument on p. 498 | From | Into | Certificate | Primitive dependencies |
| --- | --- | --- | --- | --- | --- |
| C10 | (12) | `S5_ALT_B1_B7_C10_C12` | `S5_PRIMARY_B1_B7_C11` | [S5-004](s5/S5-004.json) | B1, B2, B3, B4, B6, B7, C11 |
| C11 | (14) | `S5_PRIMARY_B1_B7_C11` | `S5_ALT_B1_B7_C10_C12` | [S5-002](s5/S5-002.json) | B1, B2, B3, B4, B6, B7, C10, C12 |
| C12 | (13) | `S5_ALT_B1_B7_C10_C12` | `S5_PRIMARY_B1_B7_C11` | [S5-005](s5/S5-005.json) | B1, B2, B3, B4, B6, B7, C11 |

**Item (12).** The auxiliary [S5-003](s5/S5-003.json) proves
∼◇∼p ≡ₛ ∼◇∼∼◇∼p on `S5_PRIMARY_B1_B7_C11` using B1, B2, B3, B4,
B6, B7 and C11. Write Z for ∼◇∼p here. [Lines 55–59](s5/S5-003.txt)
derive Z ≡ₛ Z, apply the equivalence form of C11 at ∼p and eliminate
double negation using McKinsey’s proof. This gives Z ≡ₛ ◇Z.
Lines 60–62 apply C11 in equivalence form at Z and replace ◇Z twice,
once on each side. [S5-004](s5/S5-004.txt) expands the resulting
equivalence and uses B2 and Smp to obtain ∼◇∼p ⥽ ∼◇∼∼◇∼p.

**Item (13).** [S5-005](s5/S5-005.txt) derives 18.4 without primitive
B5. Lines 55–59 combine p ⥽ ◇p and C11 by Ad, B6 and Smp to obtain
p ⥽ ∼◇∼◇p. Each certificate contains all its own premises. These
instances do not implement a general proof translator.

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
