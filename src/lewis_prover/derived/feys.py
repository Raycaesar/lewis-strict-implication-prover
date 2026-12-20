"""Feys reconstructions. Each builder shares closed roots within one construction."""

from pathlib import Path

from ..syntax import And, Atom, Formula, Neg, Poss, StrictImp
from .core import Core, INSIDE, STRICT
from .session import PolicyError, Ref

p, q, r = map(Atom, "pqr")
S4 = "S4_B1_B7_C10"


def necessary(x: Formula) -> Neg:
    return Neg(Poss(Neg(x)))


def material(x: Formula, y: Formula) -> Neg:
    return Neg(And(x, Neg(y)))


class Feys:
    """Use a Core session for all references, including supplied premises."""

    def __init__(self, session: Core, corpus: Path):
        self.s = session
        self.corpus = corpus
        self._roots: dict[str, Ref] = {}

    def _at(self, build, *args: Formula) -> Ref:
        name = build.__name__
        if name not in self._roots:
            self._roots[name] = build()
        root = self._roots[name]
        if args == (p, q, r)[:len(args)]:
            return root
        return self.s.sa(root, **dict(zip("pqr", args)))

    def _associate(self):
        return self.s.associate(p, q, r)

    def _rotation(self):
        return self.s.rotate(p, q, r, reduced=self.corpus)

    def _cp(self):
        return self.s.contraposition(p, q, reduced=self.corpus)

    def _double(self):
        return self.s.double(p, reduced=self.corpus)

    def compose(self, h: Ref, k: Ref) -> Ref:
        """32.311. Compose P -> Q with Q & S -> R under a shared conjunct."""
        s = self.s
        a, b = s.formula(h), s.formula(k)
        if (not isinstance(a, StrictImp) or not isinstance(b, StrictImp)
                or not isinstance(b.left, And) or a.right != b.left.left):
            raise ValueError("expected P -> Q and (Q & S) -> R")
        x, y, z, w = a.left, a.right, b.left.right, b.right
        rotated = s.sb(self._at(self._rotation, y, z, w), k)
        contra = s.sb(self._at(self._cp, x, y), h)
        return s.sb(self._at(self._rotation, x, z, w), s.chain(rotated, contra), reverse=True)

    def _duplicate(self, x):
        s = self.s
        return s.equivalence(s.postulate("B3", P=x), s.postulate("B2", P=x, Q=x))

    def necessity(self, x: Formula) -> Ref:
        """33.11."""
        h = self.s.congruence(self._duplicate(Neg(x)), necessary(x), "arg", "arg")
        return self.s.convert(h, STRICT, "contract", "right")

    def _distribution(self):
        s = self.s
        a, n = StrictImp(p, q), necessary(p)
        first = s.postulate("B6", P=Neg(q), Q=Neg(p), R=p)
        second = s.postulate("B6", P=Neg(q), Q=p, R=q)
        h = self.compose(first, second)
        h = s.sb(self._at(self._cp, p, q), h, "left", "left", "left", reverse=True)
        eq = self.necessity(p)
        h = s.sb(eq, h, "left", "left", "right", reverse=True)
        h = s.sb(s.sa(eq, p=q), h, "right", reverse=True)
        h = s.sb(self._at(self._associate, a, n, a), h, "left")
        h = s.sb(s.commute(n, a), h, "left", "right")
        h = s.sb(self._at(self._associate, a, a, n), h, "left", reverse=True)
        return s.sb(self._duplicate(a), h, "left", "left", reverse=True)

    def distribution(self, x: Formula, y: Formula) -> Ref:
        """33.31."""
        return self._at(self._distribution, x, y)

    def _g(self):
        s = self.s
        h = self.distribution(Neg(q), Neg(p))
        h = s.sb(self._at(self._cp, p, q), h, "left", "left", reverse=True)
        h = s.sb(self._at(self._double, q), h, "left", "right", "arg", "arg", reverse=True)
        return s.sb(self._at(self._double, p), h, *INSIDE, reverse=True)

    def g(self, x: Formula, y: Formula) -> Ref:
        return self._at(self._g, x, y)

    def exportation(self, x: Formula, y: Formula, z: Formula) -> Ref:
        """32.12."""
        s = self.s
        h = s.convert(s.reflexive(StrictImp(And(x, y), z)), STRICT, "expand", "right")
        h = s.sb(self._at(self._associate, x, y, Neg(z)), h, *INSIDE)
        h = s.sb(self._at(self._double, And(y, Neg(z))), h, *INSIDE, "right")
        return s.convert(h, STRICT, "contract", "right")

    def _strict(self):
        s = self.s
        h = s.convert(s.reflexive(StrictImp(p, q)), STRICT, "expand", "right")
        return s.sb(self._at(self._double, And(p, Neg(q))), h, *INSIDE)

    def strict(self, x: Formula, y: Formula) -> Ref:
        """32.02."""
        return self._at(self._strict, x, y)

    def _lemma(self):
        h = self.distribution(p, material(q, r))
        h = self.s.sb(self.exportation(p, q, r), h, "left", "left", reverse=True)
        return self.s.sb(self.strict(q, r), h, "right", reverse=True)

    def lemma(self, x: Formula, y: Formula, z: Formula) -> Ref:
        """33.4 (L)."""
        return self._at(self._lemma, x, y, z)

    def persistence(self, t: StrictImp) -> Ref:
        if self.s.basis.basis_id != S4:
            raise PolicyError(f"persistence requires {S4}")
        if not isinstance(t, StrictImp):
            raise ValueError("expected a strict implication")
        eq = self.strict(t.left, t.right)
        h = self.s.postulate("C10", P=material(t.left, t.right))
        h = self.s.sb(eq, h, "left", reverse=True)
        return self.s.sb(eq, h, "right", "arg", "arg", "arg", reverse=True)

    def _a8(self):
        s = self.s
        a, v, w = StrictImp(p, q), Neg(Poss(q)), Neg(Poss(p))
        g = self.g(p, q)
        first = self.lemma(a, v, w)
        second = self.lemma(g.formula, necessary(a), StrictImp(v, w))
        ng = s.smp(g, self.persistence(g.formula))
        return s.chain(self.persistence(a), s.smp(s.ad(first, ng), second))

    def a8(self, x: Formula, y: Formula) -> Ref:
        return self._at(self._a8, x, y)

    def _monotone(self):
        h = self.a8(p, q)
        return self.s.sb(self._at(self._cp, Poss(p), Poss(q)), h, "right", reverse=True)

    def monotone(self, x: Formula, y: Formula) -> Ref:
        """60.43 in S4."""
        return self._at(self._monotone, x, y)

    def b8(self, x: Formula, y: Formula) -> Ref:
        return self.s.smp(self.s.postulate("B2", P=x, Q=y), self.monotone(And(x, y), x))
