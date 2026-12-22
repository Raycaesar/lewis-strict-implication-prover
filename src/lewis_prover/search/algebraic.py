"""Untrusted ACI proposals and their replay in the current native session."""

from collections import Counter
from dataclasses import dataclass

from ..syntax import And, EquivS as E, Formula, Neg, Or, StrictImp as I, pretty_formula as show


def factors(term, op):
    todo = [term]
    while todo:
        t = todo.pop()
        if isinstance(t, op):
            todo.extend((t.right, t.left))
        else:
            yield t


def product(items):
    *prefix, result = items
    for x in reversed(prefix):
        result = And(x, result)
    return result


@dataclass(frozen=True)
class Edit:
    path: tuple
    law: str
    args: tuple[Formula, ...] = ()
    reverse: bool = False


def extract(tree, wanted, path, emit):
    """Expose one occurrence on the left. Return the residual product."""
    siblings = []
    while tree != wanted:
        if wanted in factors(tree.left, And):
            siblings.append(tree.right)
            tree = tree.left
        else:
            emit(Edit(path, "swap", (tree.left, tree.right)))
            siblings.append(tree.left)
            tree = tree.right
        path += ("left",)
    rest = siblings.pop()
    path = path[:-1]
    while siblings:
        path = path[:-1]
        other = siblings.pop()
        emit(Edit(path, "associate", (wanted, rest, other)))
        rest = And(rest, other)
    return rest


def normalize(tree, order, emit):
    """Plan a right comb in the given order with one copy per factor."""
    if len(order) == 1:
        # Every internal node becomes x & x after its children contract.
        # Avoid repeatedly extracting the same leaf from a long spine.
        todo = [(tree, (), False)]
        while todo:
            t, pos, ready = todo.pop()
            if ready:
                emit(Edit(pos, "duplicate", order, True))
            elif isinstance(t, And):
                todo.extend(((t, pos, True), (t.right, pos + ("right",), False),
                             (t.left, pos + ("left",), False)))
        return
    counts = Counter(factors(tree, And))
    path = ()
    for x in order:
        for _ in range(counts[x] - 1):
            tail = extract(tree, x, path, emit)
            if tail == x:
                tree = x
            else:
                rest = extract(tail, x, path + ("right",), emit)
                emit(Edit(path, "associate", (x, x, rest), True))
                tree = And(x, rest)
            emit(Edit(path + (() if tree == x else ("left",)), "duplicate", (x,), True))
        if tree != x:
            tree = extract(tree, x, path, emit)
            path += ("right",)


def dual(term, emit):
    """Plan X -> ~D(X) bottom up. Leave opaque children untouched."""
    if not isinstance(term, Or):
        emit(Edit((), "double", (term,)))
        return Neg(term)
    todo = [(term, (), False)]
    values = []
    while todo:
        t, path, ready = todo.pop()
        if not isinstance(t, Or):
            values.append(Neg(t))
        elif not ready:
            todo.extend(((t, path, True), (t.right, path + ("right",), False),
                         (t.left, path + ("left",), False)))
        else:
            right, left = values.pop(), values.pop()
            emit(Edit(path, "DEF_OR"))
            for field, child, value in (("left", t.left, left), ("right", t.right, right)):
                if isinstance(child, Or):
                    emit(Edit(path + ("arg", field), "double", (value,), True))
            values.append(And(left, right))
    return values[0]


class Algebra:
    def __init__(self, run):
        self.r = run
        self.s = run.s
        self.laws = {}
        self.attempted = set()

    def charge(self, key):
        self.r.charge("generated_candidates", "max_candidates")
        self.r.count(key)

    def propose(self, fn, *args):
        edits = []

        def emit(edit):
            self.charge("algebraic_edits")
            edits.append(edit)

        return fn(*args, emit), edits

    def law(self, name, args, *, single=False):
        key = name, args
        if key in self.laws:
            self.r.count("algebraic_reuses")
            return self.laws[key]
        self.charge("algebraic_laws")
        s = self.s
        if name == "swap":
            h = s.commute(*args)
        elif name == "duplicate":
            x, = args
            h = s.equivalence(s.postulate("B3", P=x), s.postulate("B2", P=x, Q=x))
        elif name == "associate" and single:
            h = s.associate(*args)
        elif name == "double" and (single or "B5" in self.r.policy.require):
            reduced = None if "B5" in self.r.policy.require else s.corpus
            h = s.double(*args, reduced=reduced)
        else:
            # Share a checked atomic proof across all simultaneous Sa instances.
            template = {"associate": "12.5", "double": "double"}[name]
            entry = next(e for e in self.r.library.entries if e.name == template)
            h = s.sa(self.r.library.root(entry), **dict(zip(entry.atoms, args, strict=True)))
        self.laws[key] = h
        return h

    def replay(self, h, prefix, edits, inverse=False, *, single_rotation=False):
        for edit in reversed(edits) if inverse else edits:
            self.charge("algebraic_steps")
            path = prefix + edit.path
            rev = edit.reverse != inverse
            self.r.event("algebraic", law=edit.law, path=path, reverse=rev)
            if edit.law == "DEF_OR":
                h = self.s.convert(h, edit.law, "contract" if rev else "expand", *path)
            else:
                single = single_rotation and edit.law == "associate"
                law = self.law(edit.law, edit.args, single=single)
                h = self.s.sb(law, h, *path, reverse=rev)
        return h

    def rearrange(self, h, path, source, target, order):
        if source == target:
            return h
        _, a = self.propose(normalize, source, order)
        _, b = self.propose(normalize, target, order)
        # Identical terminal edits cancel on the common representative.
        while a and b and a[-1] == b[-1]:
            a.pop()
            b.pop()
        single = sum(edit.law == "associate" for edit in a + b) == 1
        # A forward root law can itself start an equivalence proof.
        if h is None:
            if a and not a[0].path and not a[0].reverse:
                first = a.pop(0)
                h = self.law(first.law, first.args, single=single)
            else:
                h = self.s.reflexive(source)
        h = self.replay(h, path, a, single_rotation=single)
        return self.replay(h, path, b, True, single_rotation=single)

    def construct(self, g, op, order, extra):
        s = self.s
        x, y = g.left, g.right
        if op is Or:
            x, left = self.propose(dual, x)
            y, right = self.propose(dual, y)
        if isinstance(g, E):
            if op is Or:
                if isinstance(g.left, Or):
                    h = self.replay(s.reflexive(g.left), ("right",), left)
                else:
                    h = self.law("double", (g.left,), single=len(right) == 1)
                h = self.rearrange(h, ("right", "arg"), x, y, order)
                return self.replay(h, ("right",), right, True)
            return self.rearrange(None, ("right",), x, y, order)

        if op is Or:
            x, y = y, x
        if extra:
            tail = product(extra)
            h = s.postulate("B2", P=y, Q=tail)
            h = self.rearrange(h, ("left",), And(y, tail), x, order)
        else:
            h = self.rearrange(s.identity(x), ("right",), x, y, order)
        if op is Or:
            self.charge("algebraic_contrapositions")
            # Specialize Core._rotate directly on the proved arrow.
            # This shares the double-negation law with endpoint replay.
            h = s.convert(h, "DEF_STRICT_IMP", "expand")
            h = s.sb(self.law("swap", (x, Neg(y))), h, "arg", "arg")
            h = s.sb(self.law("double", (x,)), h, "arg", "arg", "right")
            h = s.convert(h, "DEF_STRICT_IMP", "contract")
            h = self.replay(h, ("left",), left, True)
            h = self.replay(h, ("right",), right, True)
        return h

    def try_goal(self, g):
        r = self.r
        if g in self.attempted or g.left == g.right:
            return
        self.attempted.add(g)
        for op in And, Or:
            x, y = (g.right, g.left) if op is Or and isinstance(g, I) else (g.left, g.right)
            if not isinstance(x, op) and not (isinstance(g, E) and isinstance(y, op)):
                continue
            self.charge("factor_analyses")
            a, b = Counter(factors(x, op)), Counter(factors(y, op))
            if not b.keys() <= a.keys() or (isinstance(g, E) and a.keys() != b.keys()):
                r.event("factor-mismatch", operator=op.__name__, goal=show(g))
                continue
            self.charge("algebraic_plans")
            wrap = Neg if op is Or else lambda t: t
            extra = tuple(map(wrap, sorted(a.keys() - b.keys(), key=show)))
            # For projection, keep the selected prefix in target order.
            selected = b if isinstance(g, I) else sorted(b, key=show)
            order = tuple(map(wrap, selected)) + extra
            # Never rediscover an excluded whole-goal B2 instance.
            if extra and op is And:
                premise = I(And(y, product(extra)), y)
                if premise == g or (not r.cfg.direct and premise == r.goal):
                    r.event("skip-direct-projection", goal=show(g))
                    continue
            detail = dict(operator=op.__name__, representative=show(product(order)),
                          available=[(show(t), n) for t, n in a.items()],
                          selected=[(show(t), n) for t, n in b.items()],
                          removed=list(map(show, extra)), dual=op is Or)
            r.event("factor-plan", **detail)
            r.offer(g, "aci-" + op.__name__, lambda: self.construct(g, op, order, extra),
                    detail=detail, macro_depth=3 if op is Or else 2)
