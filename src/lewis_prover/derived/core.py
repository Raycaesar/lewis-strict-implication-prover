"""Closed S1 constructions and operations on established proofs."""

from pathlib import Path

from ..syntax import And, Atom, EquivS, Formula, Neg, StrictImp
from .session import Policy, Ref, Session, TargetError

STRICT = "DEF_STRICT_IMP"
EQUIV = "DEF_EQUIV_S"
INSIDE = ("right", "arg", "arg")


class Core(Session):
    def template(self, corpus: Path, name: str, basis: str, goal: Formula,
                 expected: frozenset[str]) -> Ref:
        """Require an exact historical identity, surface goal and primitive set."""
        if not (len(name) == 6 and name[:2] in {"S1", "S2", "S3", "S4", "S5"}
                and name[2] == "-" and name[3:].isdigit()):
            raise TargetError("invalid historical identifier")
        raw = (corpus / name[:2].lower() / (name + ".json")).read_bytes()
        allowed = frozenset(self.basis.schemas)
        return self.import_bytes(raw, source_basis=basis, proof_id=name, goal=goal,
                                 policy=Policy(expected, allowed - expected))

    def _arrow(self, ref: Ref) -> StrictImp:
        f = self.formula(ref)
        if not isinstance(f, StrictImp):
            raise ValueError("expected surface strict implication")
        return f

    def chain(self, first: Ref, second: Ref, *rest: Ref) -> Ref:
        for step in (second, *rest):
            a, b = self._arrow(first), self._arrow(step)
            if a.right != b.left:
                raise ValueError("strict chain middle mismatch")
            rule = self.postulate("B6", P=a.left, Q=a.right, R=b.right)
            first = self.smp(self.ad(first, step), rule)
        return first

    def identity(self, x: Formula) -> Ref:
        return self.chain(self.postulate("B3", P=x), self.postulate("B2", P=x, Q=x))

    def project(self, pair: Ref, *, right: bool = False) -> Ref:
        f = self.formula(pair)
        if not isinstance(f, And):
            raise ValueError("expected conjunction")
        x, y = f.left, f.right
        if right:
            pair = self.smp(pair, self.postulate("B1", P=x, Q=y))
            x, y = y, x
        return self.smp(pair, self.postulate("B2", P=x, Q=y))

    def equivalence(self, forward: Ref, backward: Ref) -> Ref:
        return self.convert(self.ad(forward, backward), EQUIV, "contract")

    def directions(self, eq: Ref) -> tuple[Ref, Ref]:
        pair = self.convert(eq, EQUIV, "expand")
        return self.project(pair), self.project(pair, right=True)

    def reflexive(self, x: Formula) -> Ref:
        h = self.identity(x)
        return self.equivalence(h, h)

    def symmetric(self, eq: Ref) -> Ref:
        f, b = self.directions(eq)
        return self.equivalence(b, f)

    def transitive(self, first: Ref, second: Ref) -> Ref:
        a, b = self.formula(first), self.formula(second)
        if not isinstance(a, EquivS) or not isinstance(b, EquivS):
            raise ValueError("expected two strict equivalences")
        return self.sb(second, first, "right")

    def congruence(self, eq: Ref, context: Formula, *path: str) -> Ref:
        return self.sb(eq, self.reflexive(context), "right", *path)

    def commute(self, x: Formula, y: Formula) -> Ref:
        return self.equivalence(self.postulate("B1", P=x, Q=y),
                                self.postulate("B1", P=y, Q=x))

    def associate(self, x: Formula, y: Formula, z: Formula) -> Ref:
        forward = self.postulate("B4", P=x, Q=y, R=z)
        back = self.postulate("B4", P=z, Q=y, R=x)
        back = self.sb(self.commute(z, y), back, "left", "left")
        back = self.sb(self.commute(And(y, z), x), back, "left")
        back = self.sb(self.commute(y, x), back, "right", "right")
        back = self.sb(self.commute(z, And(x, y)), back, "right")
        return self.equivalence(forward, back)

    def eliminate(self, x: Formula) -> Ref:
        h = self.convert(self.identity(Neg(x)), STRICT, "expand")
        h = self.sb(self.commute(Neg(x), Neg(Neg(x))), h, "arg", "arg")
        return self.convert(h, STRICT, "contract")

    def double(self, x: Formula, *, reduced: Path | None = None) -> Ref:
        """Pass the historical corpus root as reduced to avoid primitive B5."""
        if reduced is None:
            intro = self.postulate("B5", P=x)
        else:
            p = Atom("p")
            proof = self.template(reduced, "S1-009", "S1_B1_B7", StrictImp(p, Neg(Neg(p))),
                                  frozenset({"B1", "B2", "B3", "B6"}))
            intro = self.sa(proof, p=x)
        return self.equivalence(intro, self.eliminate(x))

    def _rotate(self, x: Formula, y: Formula, z: Formula | None, reduced: Path | None) -> Ref:
        # Under negated possibility expose X on the left, then move it to
        # the right and turn it into the negation of the new consequent.
        u = StrictImp(x, y) if z is None else StrictImp(And(x, y), z)
        h = self.convert(self.reflexive(u), STRICT, "expand", "right")
        if z is not None:
            h = self.sb(self.associate(x, y, Neg(z)), h, *INSIDE)
        tail = Neg(y) if z is None else And(y, Neg(z))
        h = self.sb(self.commute(x, tail), h, *INSIDE)
        h = self.sb(self.double(x, reduced=reduced), h, *INSIDE, "right")
        return self.convert(h, STRICT, "contract", "right")

    def contraposition(self, x: Formula, y: Formula, *, reduced: Path | None = None) -> Ref:
        """12.44, without a proof of X strictly implying Y."""
        return self._rotate(x, y, None, reduced)

    def rotate(self, x: Formula, y: Formula, z: Formula, *, reduced: Path | None = None) -> Ref:
        """One direction of the 12.6 permutation, as a strict equivalence."""
        return self._rotate(x, y, z, reduced)

    def contrapose(self, proof: Ref, *, reduced: Path | None = None) -> Ref:
        f = self._arrow(proof)
        return self.sb(self.contraposition(f.left, f.right, reduced=reduced), proof)

    def uncontrapose(self, proof: Ref, *, reduced: Path | None = None) -> Ref:
        f = self._arrow(proof)
        if not isinstance(f.left, Neg) or not isinstance(f.right, Neg):
            raise ValueError("expected two surface negations")
        eq = self.contraposition(f.right.arg, f.left.arg, reduced=reduced)
        return self.sb(eq, proof, reverse=True)
