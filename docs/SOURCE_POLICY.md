# Source Policy

## 1. Canonical authority

For the S1–S5 core, the canonical historical authority is:

**C. I. Lewis and C. H. Langford, _Symbolic Logic_, 1st edition, The Century Company, 1932.**

The working scan is the second edition (Dover, 1959). Its copyright page identifies it as an unabridged, corrected republication of the 1932 first edition with a new appendix by Lewis.

The relevant material includes Chapter VI and Appendix II.

## 2. Secondary sources

Secondary sources may be used for reconstruction, cross-checking, proof discovery, historical notes, alternative bases, and derived rules.

Priority working sources include:

- Robert Feys, _Modal Logics_;
- W. T. Parry (1939);
- J. C. C. McKinsey;
- Hughes/Cresswell material on strict implication;
- Lewis (1918), for historical comparison;
- later historical and technical literature where needed.

These sources do **not** override the normalized L&L specification without an explicit foundational revision.

## 3. Historical notation versus prover notation

The prover follows L&L in logical content, not in every typographical convention.

Important normalization decisions:

- L&L historical `=` for logical/strict equivalence is not used as the object-language symbol;
- the prover uses `equiv_s` / `\equiv_s`;
- strict implication retains the fishhook;
- `Box` is not part of the M0 object language;
- schema/metalevel equality remains distinct from all object-language connectives.

A source transcription must therefore record both:

```text
historical_form
```

and:

```text
normalized_ast
```

where necessary.

## 4. Provenance requirement

Every primitive schema must eventually record enough provenance to support human rechecking:

- work;
- edition/year;
- chapter/appendix;
- printed page;
- historical label;
- optional scan filename;
- optional transcription note.

Every imported derived theorem should additionally record:

- source theorem/rule number if available;
- claimed source system;
- normalized target formula;
- checked native proof certificate.

## 5. Source hierarchy under disagreement

If sources disagree:

1. do not silently choose;
2. record the disagreement;
3. prefer L&L 1932 for the canonical historical definition of S1–S5;
4. determine whether the disagreement is merely notation, a different equivalent basis, a later strengthening, or an actual mathematical conflict;
5. update the normalized specification only through an explicit foundational change.

## 6. No authority by citation alone

A theorem is not trusted by the kernel because a book or article states it.

Secondary literature may seed a theorem library only after a certificate has been checked against the target normalized basis.

## 7. Reference files

The `Strict_Implication/` directory is a research/reference corpus.

It is not executable specification.

No implementation should parse a PDF at runtime to determine what the calculus is. The executable source of truth is `spec/*.yaml`, after audit.


## 8. Project rule labels

`Sa`, `Sb`, `Ad`, and `Smp` are stable project/editorial labels used by this
repository and the associated manuscript. They must not be described as
literal symbolic labels printed by Lewis & Langford.

Canonical L&L provenance is:

- `Sa`: Substitution (b), p. 125;
- `Sb`: Substitution (a), p. 125;
- `Ad`: Adjunction, p. 126;
- `Smp`: Inference, p. 126.


## 9. M0.3 source clarifications

### Parry 1939 and S3

Parry 1939 pp. 137–138 supplies direct syntactic support for the normalized S3
presentation, but the source record must be exact: Parry's displayed reduced
postulate list does not literally contain all of 11.1–11.7 as primitives.
11.5 is omitted because McKinsey had shown it derivable.

The project therefore describes Parry as supporting the normalized
`B1–B7 + A8` presentation, not as literally printing that exact unreduced list.

### C10/C11/C12

L&L p. 498 states items (12)–(14) under that paragraph's explicit
A1–A8/B1–B9 background. The source register preserves this qualification.

L&L p. 501 is the canonical direct source for the two B1–B7-based S5
presentations:

- B1–B7 + C11;
- B1–B7 + C10 + C12.

The future bridge library must still provide checked native certificates.


## 10. Current Parry wording invariant

Every active M0.6 Parry S3 provenance field must state the reduced list 11.1-11.4, 11.6, 11.7, 30.1/A8 and the McKinsey derivation of 11.5. Shorthand claiming that Parry literally takes all 11.1-11.7 as primitive postulates is forbidden.


## 11. Single certificate-source authority (introduced in M0.5, retained in M0.6)

Certificate acceptance semantics are not historical-source claims. For machine implementation, the sole active certificate-semantics authority is `spec/rules.yaml#canonical_certificate_contract`. Human certificate prose is explicitly nonnormative rendering and may not override that object.


## 12. M0.6 certificate document boundary

The single machine-readable certificate authority remains `spec/rules.yaml#canonical_certificate_contract`. M0.6 restores the previously accepted serialization invariant that duplicate certificate mapping/object keys are rejected before logical mapping construction. The canonical trusted serialized format is strict UTF-8 JSON object input; other frontend formats are outside the M0 kernel boundary.
