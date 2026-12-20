"""Independent compound goals, with no construction hints supplied to search."""

from lewis_prover.syntax import And, Atom, EquivS as E, Neg, Or, Poss, StrictImp as I


def n(x):
    return Neg(Poss(Neg(x)))


def m(x, y):
    return Neg(And(x, Neg(y)))


p, q, r = map(Atom, "pqr")
x, y, z = And(p, q), Or(q, Neg(p)), Poss(I(r, p))
a = I(x, y)
TEMPLATES = [
    ("12.5", "S1", E(And(And(x, y), z), And(x, And(y, z)))),
    ("12.44", "S1", E(a, I(Neg(y), Neg(x)))),
    ("12.6", "S1", E(I(And(x, y), z), I(And(y, Neg(z)), Neg(x)))),
    ("32.02", "S1", E(a, n(m(x, y)))),
    ("32.12", "S1", E(I(And(x, y), z), I(x, m(y, z)))),
    ("33.31", "S1", I(And(a, n(x)), n(y))),
    ("33.4", "S1", I(And(I(And(x, y), z), n(x)), I(y, z))),
    ("A7", "S1", I(Neg(Poss(x)), Neg(x))),
    ("B8", "S3", I(Poss(And(x, y)), Poss(x))),
    ("A8", "S4", I(a, I(Neg(Poss(y)), Neg(Poss(x))))),
    ("18.4", "S1", I(x, Poss(x))),
    ("18.42", "S1", I(n(x), x)),
    ("C10", "PRIMARY", I(n(x), n(n(x)))),
    ("C11", "ALT", I(Poss(x), n(Poss(x)))),
    ("C12", "PRIMARY", I(x, n(Poss(x)))),
    ("C10.1", "S4", E(Poss(Poss(x)), Poss(x))),
    ("C11 equivalence", "ALT", E(Poss(x), n(Poss(x)))),
    ("monotone", "S3", I(a, I(Poss(x), Poss(y)))),
    ("dual", "S3", I(a, I(n(x), n(y)))),
]
