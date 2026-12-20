# AGENTS.md

## Current milestone

The M0.6 foundational specification is frozen. The M1 trusted kernel is
independently certified at commit `775c8ed2b78f7d1dfde8da19dc7da0dbd68a0d39`.
See [the roadmap](docs/ROADMAP.md#m1--tiny-trusted-kernel) for the certified tree
and hosted CI run. The M2 tree passed independent local review.
M3 at 1d9d456 passed independent local review. M3.1 adds native S4 recovery
and bounded replay. See docs/SYSTEM_BRIDGES.md for the M4.1 handoff. M4.1 adds bounded automatic search in
src/lewis_prover/search. Preserve the one-way dependency on M1, verify
native bytes, and report bounded failures exactly as documented in
docs/SEARCH.md. Independent review remains open. Check hosted CI separately
for each exact commit. Keep derived construction outside the kernel.
Preserve the frozen M0 logical and certificate contract.

## Machine-readable authorities

Formula/system authorities:

```text
spec/language.yaml
spec/schemas.yaml
spec/systems.yaml
```

Certificate authority:

```text
spec/rules.yaml#canonical_certificate_contract
```

This is the **sole machine-readable certificate-semantics authority**.

Do not implement semantics from any removed legacy registry or from explanatory
prose.

## Human documentation

`docs/PROOF_CERTIFICATE_SPEC.md` and certificate sections of other Markdown
files are nonnormative renderings. If they conflict with the canonical YAML,
follow the YAML for implementation and report the documentation defect.

## Forbidden duplicate semantic registries

Do not reintroduce active top-level keys:

```text
primitive_rules
kernel_certificate_kinds
occurrence_path_grammar
proof_node_grammar
dag_invariants
certificate_serialization
trusted_kernel_invariant
```

`lewis_operations` is provenance metadata only and must contain no executable
semantics beyond a `contract_kind` link.

## Logical invariants

Do not change the audited B1–B8, A8, C10–C12 or 11.01–11.03 ASTs without a new
foundational source audit.

Do not add Box, B9, unrestricted necessitation, object-language `=`, semantic
proof steps, mixed-basis S5 checking, or implicit definition conversion.

## Contract change control

The entire canonical certificate contract is fingerprinted. A deliberate
contract+fingerprint change is a foundational change requiring focused
independent re-audit.


## Canonical serialized certificate boundary

M0.6 admits exactly `utf8_json_rfc8259_object` at the trusted certificate-document boundary. Every JSON object must have unique member names. Duplicate names are rejected recursively before mapping construction. A permissive first-wins/last-wins decoder is nonconforming.

The authoritative strict-profile details—including UTF-8/BOM handling, decoded-value types, and Unicode-string policy—are only those in `canonical_certificate_contract.document_boundary`.

Do not infer certificate parser behavior from the specification YAML loader. Implement the `canonical_certificate_contract.document_boundary` exactly.
