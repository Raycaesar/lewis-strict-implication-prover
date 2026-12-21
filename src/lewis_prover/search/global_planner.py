"""Bounded AND/OR search. Only Run.offer can turn a plan into a fact."""

from collections import defaultdict, deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import islice, product

from .. import kernel as k
from ..syntax import And, EquivS as E, Formula, Neg, Or, Poss, StrictImp as I, pretty_formula as show
from .algebraic import factors
from .plans import conversions, middles, occurrences, reductions, size, unbox


@dataclass(frozen=True)
class Plan:
    goal: Formula
    rule: str
    needs: tuple
    args: tuple
    level: int


def fold(op, terms):
    *prefix, tree = terms
    for t in reversed(prefix):
        tree = op(t, tree)
    return tree


def products(x, y):
    """Goal-related representatives, projections and aligned residuals."""
    for op in (And, Or):
        if not isinstance(x, op) and not isinstance(y, op):
            continue
        a, b = (set(factors(t, op)) for t in (x, y))
        for subset in (a & b, a, b):
            if subset:
                yield fold(op, sorted(subset, key=show))
        if a > b:
            yield op(y, fold(op, sorted(a - b, key=show)))
        if b > a:
            yield op(x, fold(op, sorted(b - a, key=show)))
        if isinstance(y, op):
            yield op(y.right, y.left)


class Agenda:
    """A scored queue with a FIFO turn every eighth live removal."""

    def __init__(self, run):
        self.r = run
        self.heap, self.fifo = [], deque()
        self.pending, self.known, self.fired = {}, set(), set()
        self.expanded = {}
        self.wait = defaultdict(list)
        self.sources, self.targets = defaultdict(list), defaultdict(list)
        self.serial = self.pops = 0

    def schedule(self, p):
        facts = [self.r.facts.get(g) for g in p.needs]
        missing = sum(not fs for fs in facts)
        cost = sum(fs[0].nodes for fs in facts if fs)
        required = set(self.r.policy.require)
        for fs in facts:
            if fs:
                required.difference_update(fs[0].deps)
        # Cheap heuristic only. Parent sizes may double count shared evidence.
        weight = {"convert": 1, "Sb": 2, "chain": 3, "contra": 9}.get(p.rule, 2)
        score = (missing, p.level * 5 + weight + min(cost, 80) // 10
                 + sum(size(t) for t in p.needs) // 8 + 2 * len(required))
        if p not in self.pending:
            self.serial += 1
            self.fifo.append((self.serial, p))
        ticket = self.pending.get(p, (None, self.serial))[1]
        if self.pending.get(p) != (score, ticket):
            self.pending[p] = score, ticket
            heappush(self.heap, (score, ticket, p))

    def propose(self, goal, level, rule, needs, *args):
        p = Plan(goal, rule, needs, args, level)
        if p in self.known:
            return
        self.known.add(p)
        r = self.r
        r.charge("generated_candidates", "max_candidates")
        if goal in needs or r.goal in needs:
            r.count("global_cycles")
            return
        if any(size(n) > r.cfg.max_formula_size for n in needs):
            r.prune("max_formula_size")
            return
        for n in needs:
            self.wait[n].append(p)
        self.schedule(p)
        if rule == "chain":
            r.count("middle_proposals")
        r.count("global_plans")
        r.event("proposal", rule=rule, goal=show(goal), needs=list(map(show, needs)),
                priority=self.pending[p][0])

    def chain(self, g, level, mid):
        if mid in (g.left, g.right):
            return
        self.propose(g, level, "chain", (I(g.left, mid), I(mid, g.right)), mid)

    def notify(self, fact):
        g = fact.goal
        for plan in self.wait.get(g, ()):
            self.schedule(plan)
        if isinstance(g, I) and isinstance(g.left, Neg) and isinstance(g.right, Neg):
            inverse = I(g.right.arg, g.left.arg)
            if inverse in self.expanded and self.expanded[inverse] < self.r.cfg.max_depth:
                self.propose(inverse, self.expanded[inverse], "uncontra", (g,))
        if isinstance(g, (I, E)):
            for a, b in [(g.left, g.right)] + ([(g.right, g.left)] if isinstance(g, E) else []):
                for goal, level in self.sources.get(a, ()):
                    self.chain(goal, level, b)
                for goal, level in self.targets.get(b, ()):
                    self.chain(goal, level, a)

    def arrows(self, g, level):
        x, y = g.left, g.right
        self.sources[x].append((g, level))
        self.targets[y].append((g, level))
        if isinstance(x, Neg) and isinstance(y, Neg):
            # The historical possibility introduction is itself obtained
            # from A7. Avoid reversing that derivation as a discovery.
            if x.arg != Poss(y.arg):
                self.propose(g, level, "contra", (I(y.arg, x.arg),))
        opposite = I(Neg(y), Neg(x))
        if self.r.facts.get(opposite):
            self.propose(g, level, "uncontra", (opposite,))
        for a, b in ((x.arg, y.arg) if isinstance(x, Poss) and isinstance(y, Poss)
                     else (None, None), (unbox(x), unbox(y))):
            if a is not None and b is not None:
                self.propose(g, level, "Smp", (I(a, b), I(I(a, b), g)))
        for reverse in (False, True):
            self.propose(g, level, "direction", (E(y, x) if reverse else E(x, y),), reverse)
        for mid in self.intermediates(x, y):
            self.chain(g, level, mid)

    def intermediates(self, x, y):
        r = self.r
        yield from middles(x, y)
        if isinstance(y, Or):
            yield y.left
            yield y.right
        if isinstance(y, Poss):
            yield y.arg
        if isinstance(x, Poss) and isinstance(y, Poss):
            if isinstance(x.arg, And):
                yield Poss(x.arg.right)
            if isinstance(y.arg, Poss):
                yield y.arg
        yield from products(x, y)
        for f in r.outgoing.get(x, ()):
            yield f.goal.right
        for f in r.incoming.get(y, ()):
            yield f.goal.left
        for eq in r.facts:
            if isinstance(eq, E) and r.facts[eq]:
                if eq.left in (x, y):
                    yield eq.right
                if eq.right in (x, y):
                    yield eq.left
        if isinstance(x, And) or isinstance(y, Or):
            left = dict.fromkeys(t for _, t in occurrences(x))
            right = dict.fromkeys(t for _, t in occurrences(y))
            yield from islice(sorted(left.keys() & right.keys(), key=show), 3)
            yield from islice(left, 1, 5)
            yield from islice(right, 1, 5)

    def expand(self, g, level):
        r = self.r
        if self.expanded.get(g, level + 1) <= level:
            return
        self.expanded[g] = level
        r.count("global_expansions")
        r.event("global-expand", goal=show(g), level=level)
        if level >= r.cfg.max_depth:
            r.prune("max_depth")
            return
        if isinstance(g, I):
            self.arrows(g, level)
        if isinstance(g, E):
            self.propose(g, level, "equivalence", (I(g.left, g.right), I(g.right, g.left)))
            x, y = g.left, g.right
            if type(x) is type(y) and isinstance(x, (And, Or, E, I, Neg, Poss)):
                fields = ("arg",) if isinstance(x, (Neg, Poss)) else ("left", "right")
                changes = tuple(f for f in fields if getattr(x, f) != getattr(y, f))
                if changes:
                    needs = tuple(E(getattr(x, f), getattr(y, f)) for f in changes)
                    self.propose(g, level, "context", needs, *changes)
        if isinstance(g, And):
            self.propose(g, level, "Ad", (g.left, g.right))
        # Prefer contractions to avoid oscillating between surface forms.
        for old, kind, inverse, path in islice(conversions(g, r.s.spec), 16):
            if inverse == "expand" or (not path and isinstance(g, Or)):
                self.propose(g, level, "convert", (old,), kind, inverse, path)
        for path, t in occurrences(g):
            r.time_check()
            if not path:
                continue
            for simple in reductions(t):
                if size(simple) >= size(t):
                    continue
                old = k.replace_occurrence(g, path, simple, r.s.spec)
                self.propose(g, level, "Sb", (E(simple, t), old), path)
            # A negated possibility can be an actuality premise after
            # introducing a double negation at its argument.
            if isinstance(t, Poss) and isinstance(g, I) and path == ("left", "arg"):
                double = Neg(Neg(t.arg))
                pos = path + ("arg",)
                old = k.replace_occurrence(g, pos, double, r.s.spec)
                self.propose(g, level, "reverse-Sb", (E(t.arg, double), old), pos)

    def execute(self, p, parents):
        r, s = self.r, self.r.s
        refs = [f.ref for f in parents]

        def build():
            match p.rule:
                case "chain":
                    return s.chain(*refs)
                case "Smp":
                    return s.smp(*refs)
                case "Ad":
                    return s.ad(*refs)
                case "equivalence":
                    return s.equivalence(*refs)
                case "direction":
                    return s.directions(*refs)[p.args[0]]
                case "convert":
                    name, direction, path = p.args
                    return s.convert(*refs, name, direction, *path)
                case "context":
                    h = s.reflexive(p.goal.left)
                    for ref, field in zip(refs, p.args, strict=True):
                        r.charge("generated_candidates", "max_candidates")
                        h = s.sb(ref, h, "right", field)
                    return h
                case "uncontra":
                    return s.uncontrapose(*refs, reduced=s.corpus)
                case "contra":
                    return s.contrapose(*refs, reduced=s.corpus)
                case "Sb" | "reverse-Sb":
                    return s.sb(*refs, *p.args[0], reverse=p.rule == "reverse-Sb")
                case _:
                    raise RuntimeError("unknown plan")

        detail = dict(premises=list(map(show, p.needs)))
        if p.rule == "chain":
            detail["middle"] = show(p.args[0])
        r.offer(p.goal, "global-" + p.rule, build, *parents, detail=detail)

    def pop(self):
        self.pops += 1
        if self.pops % 8 == 0:
            while self.fifo:
                ticket, p = self.fifo.popleft()
                if p in self.pending and self.pending[p][1] == ticket:
                    del self.pending[p]
                    return p
        while self.heap:
            score, ticket, p = heappop(self.heap)
            if self.pending.get(p) == (score, ticket):
                del self.pending[p]
                return p

    def search(self, limit=None):
        r = self.r
        r.agenda = self
        try:
            self.expand(r.goal, 1)
            while self.pending and (limit is None or self.pops < limit):
                r.time_check()
                p = self.pop()
                r.count("global_pops")
                r.event("select", rule=p.rule, goal=show(p.goal), fifo=self.pops % 8 == 0)
                for n in p.needs:
                    if not r.facts.get(n) and r.enter(n, p.level + 1):
                        if isinstance(n, (I, E)) and not r.facts[n]:
                            if n.left == n.right:
                                make = r.s.identity if isinstance(n, I) else r.s.reflexive
                                r.offer(n, "reflexivity", lambda: make(n.left))
                            else:
                                r.algebra.try_goal(n)
                if all(r.facts.get(n) for n in p.needs):
                    for parents in product(*(tuple(r.facts[n]) for n in p.needs)):
                        key = p, tuple(f.ref for f in parents)
                        if key not in self.fired:
                            self.fired.add(key)
                            self.execute(p, parents)
                else:
                    r.count("global_suspensions")
                    for n in p.needs:
                        if not r.facts.get(n):
                            self.expand(n, p.level + 1)
        finally:
            r.info["global_pending"] = len(self.pending)
            r.info["global_unresolved"] = sum(any(not r.facts.get(n) for n in p.needs)
                                               for p in self.known)
            r.agenda = None
