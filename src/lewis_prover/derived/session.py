"""Untrusted construction. Only final serialized bytes cross the M1 boundary."""

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from .. import kernel as k
from ..render import render_proof
from ..syntax import And, EquivS, Formula, StrictImp


class TargetError(ValueError):
    """A valid proof does not meet the requested identity or goal."""


class PolicyError(ValueError):
    """A dependency or primitive admission constraint failed."""


@dataclass(frozen=True, slots=True, eq=False)
class Ref:
    formula: Formula


@dataclass(frozen=True)
class Result:
    raw: bytes
    checked: k.CheckedCertificate
    dependencies: frozenset[str]
    rules: Mapping[str, int]
    ids: Mapping[Ref, str]

    @property
    def text(self) -> str:
        return render_proof(self.checked)


@dataclass(frozen=True)
class Policy:
    require: frozenset[str] = frozenset()
    forbid: frozenset[str] = frozenset()

    def validate(self, spec: k.FrozenSpec) -> None:
        known = k.validate_frozen_spec(spec).schemas["schemas"]
        for name in self.require | self.forbid:
            if type(name) is not str or name not in known:
                raise PolicyError(f"unknown schema ID {name!r}")
        overlap = self.require & self.forbid
        if overlap:
            raise PolicyError(f"both required and forbidden: {sorted(overlap)}")

    def check(self, actual: frozenset[str], spec: k.FrozenSpec | None = None) -> None:
        if spec is None:
            spec = k.load_frozen_spec(Path(__file__).resolve().parents[3])
        self.validate(spec)
        Policy(require=actual).validate(spec)
        missing, banned = self.require - actual, self.forbid & actual
        if missing or banned:
            raise PolicyError(f"missing {sorted(missing)}, forbidden {sorted(banned)}")


def dependencies(cert: k.ProofCertificate) -> frozenset[str]:
    """For whole checked certificates M1 guarantees root reachability."""
    return frozenset(j.schema_id for node in cert.nodes.values()
                     if isinstance(j := node.justification, k.PostulateInstance))


def _asts(values: Mapping[str, Formula]) -> dict:
    return {key: value.to_ast() for key, value in values.items()}


class Session:
    def __init__(self, spec: k.FrozenSpec, system: str, basis_id: str):
        self._basis = k.validate_basis(system, basis_id, spec)
        self._spec = spec
        self._steps: dict[Ref, tuple[tuple[Ref, ...], dict]] = {}

    @property
    def spec(self) -> k.FrozenSpec:
        return self._spec

    @property
    def basis(self) -> k.FrozenBasis:
        return self._basis

    def formula(self, ref: Ref) -> Formula:
        if type(ref) is not Ref or ref not in self._steps:
            raise ValueError("expected a proof reference from this session")
        return ref.formula

    def _add(self, result: Formula, kind: str, *parents: Ref, **fields) -> Ref:
        ref = Ref(result)
        self._steps[ref] = parents, dict(kind=kind, **fields)
        return ref

    def postulate(self, schema: str, **values: Formula) -> Ref:
        if schema not in self.basis.schemas:
            raise PolicyError(f"{schema} excluded by {self.basis.basis_id}")
        result = k.instantiate_schema(schema, values, self.spec)
        return self._add(result, "postulate_instance", schema_id=schema,
                         schema_substitution=_asts(values))

    def ad(self, a: Ref, b: Ref) -> Ref:
        return self._add(And(self.formula(a), self.formula(b)), "Ad", a, b)

    def smp(self, a: Ref, b: Ref) -> Ref:
        x, arrow = self.formula(a), self.formula(b)
        if not isinstance(arrow, StrictImp) or arrow.left != x:
            raise ValueError("expected exact antecedent and strict implication")
        return self._add(arrow.right, "Smp", a, b)

    def sa(self, source: Ref, /, **values: Formula) -> Ref:
        result = k.substitute_atoms(self.formula(source), values, self.spec)
        return self._add(result, "Sa", source, atom_substitution=_asts(values))

    def sb(self, eq: Ref, target: Ref, *path: str, reverse: bool = False) -> Ref:
        e, t = self.formula(eq), self.formula(target)
        if not isinstance(e, EquivS):
            raise ValueError("expected surface strict equivalence")
        old, new = (e.right, e.left) if reverse else (e.left, e.right)
        if k.resolve_occurrence(t, path, self.spec) != old:
            raise ValueError("source mismatch at selected occurrence")
        return self._add(k.replace_occurrence(t, path, new, self.spec), "Sb", eq, target,
                         direction="right_to_left" if reverse else "left_to_right",
                         occurrence_path=path)

    def convert(self, source: Ref, definition: str, direction: str, *path: str) -> Ref:
        result = k.convert_definition(self.formula(source), definition, direction, path, self.spec)
        return self._add(result, "definition_conversion", source, definition_id=definition,
                         direction=direction, occurrence_path=path)

    def _copy(self, cert: k.ProofCertificate, key: str, refs: dict[str, Ref]) -> Ref:
        j = cert.nodes[key].justification
        if isinstance(j, k.PostulateInstance):
            return self.postulate(j.schema_id, **j.schema_substitution)
        parents = [refs[p] for p in j.parents]
        if isinstance(j, k.Sa):
            return self.sa(parents[0], **j.atom_substitution)
        if isinstance(j, k.Sb):
            return self.sb(*parents, *j.occurrence_path, reverse=j.direction == "right_to_left")
        if isinstance(j, k.DefinitionConversion):
            return self.convert(parents[0], j.definition_id, j.direction, *j.occurrence_path)
        if isinstance(j, k.Ad):
            return self.ad(*parents)
        if isinstance(j, k.Smp):
            return self.smp(*parents)
        raise ValueError("unknown justification")

    def import_bytes(self, raw: bytes, *, source_basis: str | None = None,
                     proof_id: str | None = None, goal: Formula | None = None,
                     policy: Policy = Policy()) -> Ref:
        """Explicit source_basis permits direct replay of shared primitives."""
        if type(raw) is not bytes:
            raise TypeError("expected original bytes")
        checked = k.check_certificate(raw, self.spec)
        c = checked.certificate
        expected = self.basis.basis_id if source_basis is None else source_basis
        if (c.basis_id != expected or (goal is not None and goal != c.goal)
                or (proof_id is not None and proof_id != c.proof_id)):
            raise TargetError("unexpected source basis, goal or proof ID")
        actual = dependencies(c)
        policy.check(actual, self.spec)
        if actual - set(self.basis.schemas):
            raise PolicyError(f"excluded primitives {sorted(actual - set(self.basis.schemas))}")
        refs = {}
        for key in checked.node_order:
            refs[key] = self._copy(c, key, refs)
            if refs[key].formula != c.nodes[key].conclusion:
                raise TargetError(f"replay mismatch at {key}")
        root = refs[c.root]
        if expected != self.basis.basis_id:
            self.export(root, c.goal)
        return root

    def export(self, root: Ref, goal: Formula, *, proof_id: str = "M3",
               policy: Policy = Policy()) -> Result:
        if self.formula(root) != goal:
            raise TargetError("unexpected surface goal")
        # Ordered iterative DFS postorder. References can only point backwards.
        ids, nodes = {}, {}
        stack = [(root, False)]
        while stack:
            ref, ready = stack.pop()
            if ref in ids:
                continue
            parents, reason = self._steps[ref]
            if not ready:
                stack.append((ref, True))
                stack.extend((p, False) for p in reversed(parents))
                continue
            key = ids[ref] = f"n{len(ids) + 1:06}"
            justification = reason.copy()
            if parents:
                justification["parents"] = [ids[p] for p in parents]
            nodes[key] = dict(conclusion=ref.formula.to_ast(), justification=justification)
        identity = self.basis.system_id, self.basis.basis_id
        doc = dict(system=identity[0], basis_id=identity[1], proof_id=proof_id,
                   nodes=nodes, root=ids[root], goal=goal.to_ast())
        raw = (json.dumps(doc, sort_keys=True, ensure_ascii=False) + "\n").encode()
        checked = k.check_certificate(raw, self.spec)
        c = checked.certificate
        if (c.system, c.basis_id) != identity or c.goal != goal or c.proof_id != proof_id:
            raise TargetError("serialized target mismatch")
        actual = dependencies(c)
        policy.check(actual, self.spec)
        counts = Counter(n.justification.kind for n in c.nodes.values())
        return Result(raw, checked, actual, MappingProxyType(counts), MappingProxyType(ids))
