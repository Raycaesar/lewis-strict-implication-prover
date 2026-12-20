"""Explicit modal constructions and bounded whole-proof replay."""

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from ..kernel import FrozenSpec, PostulateInstance, check_certificate, instantiate_schema
from ..syntax import Atom, EquivS, Formula, Neg, Poss, StrictImp
from .core import Core
from .feys import Feys, necessary, S4
from .session import Policy, PolicyError, Ref, Result, TargetError

S1 = "S1_B1_B7"
S2 = "S2_B1_B8"
S3 = "S3_B1_B7_A8"
PRIMARY = "S5_PRIMARY_B1_B7_C11"
ALT = "S5_ALT_B1_B7_C10_C12"

p, q = Atom("p"), Atom("q")
REDUCED = frozenset({"B1", "B2", "B3", "B4", "B6", "B7"})
FULL = REDUCED | {"B5"}
AUX = frozenset({"B1", "B2", "B3", "B6"})


@dataclass(frozen=True)
class Replay:
    result: Result
    # Source node ID -> final target node ID, including postulate replacements.
    mapping: Mapping[str, str]


class Modal(Core):
    def __init__(self, spec: FrozenSpec, system: str, basis_id: str, corpus_root: Path):
        super().__init__(spec, system, basis_id)
        self.corpus = corpus_root

    def feys(self) -> Feys:
        return Feys(self, self.corpus)

    def _at(self, name: str, basis: str, goal: Formula, deps: frozenset[str], x: Formula) -> Ref:
        return self.sa(self.template(self.corpus, name, basis, goal, deps), p=x)

    def actuality(self, x: Formula) -> Ref:
        return self._at("S1-006", S1, StrictImp(necessary(p), p), FULL - {"B5", "B6"}, x)

    def a7(self, x: Formula, *, reduced: bool = True) -> Ref:
        return self._at("S1-010" if reduced else "S1-007", S1, StrictImp(Neg(Poss(p)), Neg(p)),
                        REDUCED if reduced else FULL, x)

    def possible(self, x: Formula, *, reduced: bool = True) -> Ref:
        if not reduced:
            return self._at("S1-008", S1, StrictImp(p, Poss(p)), FULL, x)
        return self.uncontrapose(self.a7(x), reduced=self.corpus)

    def iterate(self, x: Formula) -> Ref:
        return self._at("S1-011", S1, StrictImp(Poss(p), Poss(Poss(p))), REDUCED, x)

    def monotone(self, x: Formula, y: Formula, *, dual: bool = False) -> Ref:
        if dual:
            a = self.postulate("A8", P=Neg(y), Q=Neg(x))
            cp = self.contraposition(x, y, reduced=self.corpus)
            return self.sb(cp, a, "left", reverse=True)
        a = self.postulate("A8", P=x, Q=y)
        cp = self.contraposition(Poss(x), Poss(y), reduced=self.corpus)
        return self.sb(cp, a, "right", reverse=True)

    def lift(self, h: Ref, *, dual: bool = False) -> Ref:
        f = self._arrow(h)
        return self.smp(h, self.monotone(f.left, f.right, dual=dual))

    def projection(self, x: Formula, y: Formula, *, right: bool = False) -> Ref:
        if right:
            return self.sb(self.commute(x, y), self.projection(y, x),
                           "left", "arg", reverse=True)
        if self.basis.basis_id == S2:
            return self.postulate("B8", P=x, Q=y)
        return self.lift(self.postulate("B2", P=x, Q=y))

    def bridge(self, schema: str) -> Ref:
        """Read a fresh native recovery in its destination basis."""
        if schema == "A8":
            if self.basis.basis_id != S4:
                raise PolicyError(f"no template for A8 in {self.basis.basis_id}")
            goal = instantiate_schema("A8", dict(P=p, Q=q), self.spec)
            deps = AUX | {"B4", "C10"}
            raw = (self.corpus.parent / "derived/A8.json").read_bytes()
            return self.import_bytes(raw, proof_id="M3", goal=goal,
                                     policy=Policy(deps, self.basis.schemas - deps))
        if schema == "B8":
            name, basis, deps, env = "S3-001", S3, AUX | {"A8"}, dict(P=p, Q=q)
        elif schema == "C11":
            name, basis, deps, env = "S5-002", ALT, REDUCED | {"C10", "C12"}, dict(P=p)
        elif schema in ("C10", "C12"):
            name = "S5-004" if schema == "C10" else "S5-005"
            basis, deps, env = PRIMARY, REDUCED | {"C11"}, dict(P=p)
        else:
            raise PolicyError(f"no template for {schema}")
        if self.basis.basis_id != basis:
            raise PolicyError(f"{name} requires {basis}")
        goal = instantiate_schema(schema, env, self.spec)
        return self.template(self.corpus, name, basis, goal, deps)

    def replay(self, raw: bytes, *, source_basis: str, replace: frozenset[str],
               policy: Policy = Policy()) -> Replay:
        """Replace only explicitly selected excluded primitives. No recursive bridges."""
        if type(raw) is not bytes:
            raise TypeError("expected original bytes")
        checked = check_certificate(raw, self.spec)
        c = checked.certificate
        if c.basis_id != source_basis:
            raise TargetError("unexpected replay origin")
        Policy(require=replace).validate(self.spec)
        refs: dict[str, Ref] = {}
        templates: dict[str, Ref] = {}
        for key in checked.node_order:
            node = c.nodes[key]
            j = node.justification
            if isinstance(j, PostulateInstance) and j.schema_id not in self.basis.schemas:
                schema = j.schema_id
                if schema not in replace:
                    raise PolicyError(f"missing explicit replacement for {schema} at {key}")
                if schema not in templates:
                    templates[schema] = self.bridge(schema)
                atoms = {k.lower(): v for k, v in j.schema_substitution.items()}
                ref = self.sa(templates[schema], **atoms)
            else:
                ref = self._copy(c, key, refs)
            if ref.formula != node.conclusion:
                raise TargetError(f"replay mismatch at {key}")
            refs[key] = ref
        result = self.export(refs[c.root], c.goal, policy=policy)
        return Replay(result, MappingProxyType({key: result.ids[v] for key, v in refs.items()}))

    def collapse(self, x: Formula) -> Ref:
        """C10.1 built from its two directions, including a primary S5 variant."""
        goal = StrictImp(Poss(Poss(p)), Poss(p))
        if self.basis.basis_id == PRIMARY:
            raw = (self.corpus / "s4/S4-001.json").read_bytes()
            # Check the original identity and dependency policy before replay.
            source = Core(self.spec, "S4", S4)
            source.import_bytes(raw, proof_id="S4-001", goal=goal,
                                policy=Policy(AUX | {"C10"}, frozenset({"B4", "B5", "B7"})))
            replay = self.replay(raw, source_basis=S4, replace=frozenset({"C10"}))
            forward = self.sa(self.import_bytes(replay.result.raw, goal=goal), p=x)
        else:
            forward = self._at("S4-001", S4, goal, AUX | {"C10"}, x)
        return self.equivalence(forward, self.iterate(x))

    def fold(self, x: Formula, layers: int) -> Ref:
        if type(layers) is not int or layers < 1:
            raise ValueError("layers must be a positive integer")
        if layers == 1:
            return self.reflexive(Poss(x))
        if layers == 2:
            return self.collapse(x)
        # Specialize the original pair at each depth, then rewrite the RHS.
        atom = self.collapse(p)
        base = atom if x == p else self.sa(atom, p=x)
        for _ in range(2, layers):
            x = Poss(x)
            base = self.transitive(self.sa(atom, p=x), base)
        return base

    def s5(self, schema: str, x: Formula) -> Ref:
        if self.basis.basis_id not in (PRIMARY, ALT) or schema not in ("C10", "C11", "C12"):
            raise PolicyError("expected an S5 basis and C10, C11 or C12")
        if schema in self.basis.schemas:
            return self.postulate(schema, P=x)
        if schema == "C11":
            h = self.postulate("C12", P=Poss(x))
            return self.sb(self.collapse(x), h, "right", "arg", "arg", "arg")
        if schema == "C12":
            return self.chain(self.possible(x), self.postulate("C11", P=x))
        z = necessary(p)
        eq = self._at("S5-003", PRIMARY, EquivS(z, necessary(z)), REDUCED | {"C11"}, x)
        return self.project(self.convert(eq, "DEF_EQUIV_S", "expand"))

    def c11_equivalence(self, x: Formula) -> Ref:
        return self.equivalence(self.s5("C11", x), self.actuality(Poss(x)))

    def combined(self, x: Formula) -> Ref:
        return self.transitive(self.collapse(x), self.c11_equivalence(x))


# This finite routing table selects proofs only. M1 checks each emitted DAG.
ROUTES = MappingProxyType({
    (S1, S2): frozenset(),
    (S2, S3): frozenset({"B8"}),
    (S3, S4): frozenset({"A8"}),
    (S4, PRIMARY): frozenset({"C10"}),
    (S4, ALT): frozenset(),
    (PRIMARY, ALT): frozenset({"C11"}),
    (ALT, PRIMARY): frozenset({"C10", "C12"}),
})


def replay_path(spec: FrozenSpec, corpus: Path, raw: bytes, path: tuple[str, ...],
                *, policy: Policy = Policy()) -> tuple[Replay, ...]:
    """Selecting an explicit simple path authorizes its listed recoveries.

    Apply policy to the final delivery. Intermediate proofs have their own bases.
    """
    if type(path) is not tuple or not 2 <= len(path) <= len(spec.bases):
        raise PolicyError("expected a bounded tuple of bases")
    if len(set(path)) != len(path):
        raise PolicyError("cyclic replay path")
    edges = tuple(zip(path, path[1:]))
    for edge in edges:
        if edge not in ROUTES:
            raise PolicyError(f"unsupported replay edge {edge}")
    runs = []
    for origin, dest in edges:
        target = Modal(spec, spec.bases[dest].system_id, dest, corpus)
        run = target.replay(raw, source_basis=origin, replace=ROUTES[origin, dest],
                            policy=policy if dest == path[-1] else Policy())
        runs.append(run)
        raw = run.result.raw
    return tuple(runs)
