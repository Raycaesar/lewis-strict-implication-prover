# Native S1 regression corpus

Each JSON proof stands alone. Its matching text file shows the checked DAG
in parent-before-child order. The [catalogue](catalogue.json) lists paths
relative to this directory, normalized goals, actual dependencies and
statement provenance. S1 is the first system in the requested S1–S5 range.
The schema lists describe these particular proofs and make no independence
or shortest-proof claims.

| Proof | Goal | Printed statement or source |
| --- | --- | --- |
| [S1-001](S1-001.txt) | p ⥽ p | 12.1, pp. 127–128 |
| [S1-002](S1-002.txt) | p ≡ₛ (p ∧ p) | 12.7, p. 132 |
| [S1-003](S1-003.txt) | (p ∧ q) ≡ₛ (q ∧ p) | 12.15, pp. 128–129 |
| [S1-004](S1-004.txt) | p ≡ₛ ∼∼p | 12.3, p. 130 |
| [S1-005](S1-005.txt) | ((p ∧ q) ∧ p) ≡ₛ (q ∧ p) | Project auxiliary lemma, exact historical attribution pending |
| [S1-006](S1-006.txt) | ∼◇∼p ⥽ p | 18.42, p. 163 |
| [S1-007](S1-007.txt) | ∼◇p ⥽ ∼p | 18.41, p. 163 and Appendix II A7, p. 493 |
| [S1-008](S1-008.txt) | p ⥽ ◇p | 18.4, p. 163 |
| [S1-009](S1-009.txt) | p ⥽ ∼∼p | 11.5, p. 125. Reduction by McKinsey, Theorem 4, pp. 426–427 |
| [S1-010](S1-010.txt) | ∼◇p ⥽ ∼p | Same statement as S1-007, alternative reconstruction |
| [S1-011](S1-011.txt) | ◇p ⥽ ◇◇p | 18.4 at ◇p, p. 163 and C10.1 converse, p. 497 |

## McKinsey and the two A7 proofs

McKinsey (1934), *A Reduction in Number of the Postulates for C. I. Lewis’
System of Strict Implication*, p. 425, gives the definitions and operations.
Page 426 derives Theorems 1–3 and begins Theorem 4, completed on p. 427.
In S1-009 the respective conclusions occur at lines 11, 4, 15 and 28.
The renderer orders independent branches by their use in the DAG.

Theorem 3 at ∼∼p and at p gives ∼∼∼∼p ⥽ p via 11.6. Commuting
the factors in its expansion yields ∼p ⥽ ∼∼∼p. Theorem 3 at ∼p
supplies the converse. Replace ∼p in expanded reflexivity and contract
to get 11.5. S1-010 uses this entire derivation in place of S1-007's B5
instance. This combination is a project reconstruction. Both certificates
declare the full S1 basis.

S1-011 uses S1-010 to recover 18.4 without the primitive B5 in S1-008.
Expand A7 to ∼◇(∼◇p ∧ ∼∼p), commute the factors, then use the strict
equivalence built from McKinsey’s Theorems 4 and 3 to replace ∼∼p by p.
Contract to p ⥽ ◇p and substitute ◇p for p. This direction of C10.1
is already a theorem of S1.

## Historical evidence

Source IDs follow the [M0 register](../../../audit/m0/source_register.yaml).
Printed references were checked in the local scans of *Symbolic Logic*
(LL1932, Dover reprint) and Parry, *Modalities in the Survey System of
Strict Implication* (PARRY1939). The table gives normalized statements.
Historical juxtaposition denotes conjunction and the historical equivalence
sign is rendered as ≡ₛ. In the text files ∧ associates left and ⥽ associates
right. Sa, Sb, Ad and Smp are project labels.

All certificates are modern native reconstructions. The argument for 12.1
on pp. 127–128 uses 11.2, 11.3 and 11.6, adjunction and inference. The
printed proof of 12.3 uses 11.5 and 12.25. Our proof obtains the reverse
implication directly by commuting factors inside expanded reflexivity.
The printed modal derivations on p. 163 go from 18.4 via 12.44 to 18.41,
then to 18.42. Our construction reverses that order.

Parry p. 137 gives B1–7 and A1–7 as presentations of S1. Page 138
attributes 12.1–18.92 to 11.1–11.7 and identifies 18.41 in the recovery
of the emended Survey postulates. This supports the attribution of A7.
S1-007 supplies the native proof for the frozen register's historical
S1_DERIVES_A7 obligation. The rest of the A-series comparison remains open.

## Construction and verification

The untrusted [builder](../../../scripts/build_s1_corpus.py) assembles a
fixed list of inferences using M1 transformations. It shares identical
formulas and emits each goal's transitive dependencies afresh. M1 checks
the serialized bytes before rendering. Neither the catalogue nor the other
proofs supply premises to the verifier.

S1-005 is also suggested by L&L 12.5 and 12.7 (p. 132). Reordering
and regrouping the three factors puts the two copies of p together,
where idempotence applies. The exact statement remains unattributed.

For S1-005 the reverse implication starts from B4 at p, p, q. Replacing
the doubled factor on the left and commuting each side gives the desired
direction. In S1-006 put X for ∼p and Y for (∼p ⥽ p). Expanding B7 gives
∼◇((X ∧ Y) ∧ X). S1-005 permits replacement under ∼◇, giving ∼◇(Y ∧ X).
Contract to Y ⥽ p, expand Y and remove the doubled X by idempotence.
Substitution and double-negation replacement now yield A7. Expanding A7,
swapping factors and removing double negation gives the expansion of S1-008.

Run from the repository root with the project environment active.

```bash
PYTHONPATH=src python -m lewis_prover verify proofs/historical/s1/S1-007.json
PYTHONPATH=src python scripts/build_s1_corpus.py
PYTHONPATH=src python -m pytest tests/historical
```

Use `--output DIRECTORY` to regenerate elsewhere. Tests compare every
generated byte with the committed files.
