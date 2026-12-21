"""Plan local changes on a surface tree, then replay them on a proved context."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .. import kernel as k
from ..syntax import And, Atom, EquivS as E, Neg, Or, Poss, StrictImp as I, pretty_formula as show
from .plans import reductions, size

if TYPE_CHECKING:
    from .engine import Fact

DEFINITIONS = {Or: "DEF_OR", E: "DEF_EQUIV_S", I: "DEF_STRICT_IMP"}


@dataclass(frozen=True)
class Conversion:
    path: tuple
    kind: str
    direction: str


@dataclass(frozen=True)
class Replacement:
    path: tuple
    fact: "Fact"
    reverse: bool


def aligned(term, target):
    return int(term.left == target.left) + int(term.right == target.right)


def openings(a, b, spec):
    # Only open a defined head at a disagreement. Prefer aligning the two
    # constructors in one step. Never contract during descent.
    left, right = DEFINITIONS.get(type(a)), DEFINITIONS.get(type(b))
    x = k.convert_definition(a, left, "expand", (), spec) if left else a
    y = k.convert_definition(b, right, "expand", (), spec) if right else b
    if left and type(x) is type(b):
        yield x, b, left, None
    if right and type(y) is type(a):
        yield a, y, None, right
    if left and right and type(x) is type(y):
        yield x, y, left, right


class Planner:
    def __init__(self, run):
        self.run = run
        self.failed = set()

    def evidence(self, a, b, path, level, reverse_only=False):
        r = self.run
        # Prefer an existing proof in either orientation over a fresh Sa.
        choices = [(False, E(a, b)), (True, E(b, a))]
        choices.sort(key=lambda pair: not r.facts.get(pair[1]))
        for reverse, eq in choices:
            if reverse_only and not reverse:
                continue
            known = bool(r.facts.get(eq))
            facts = r.solve(eq, level, True)
            if facts:
                r.count("solved_equivalences")
                if known:
                    r.count("reused_proofs")
                return Replacement(path, facts[0], reverse)

    def overlap(self, a, b, path, level):
        # Change a containing term first when this aligns a child or
        # removes a wrapper. Every proposed intermediate needs evidence.
        for source, target, backwards in ((a, b, False), (b, a, True)):
            for mid in reductions(source):
                if mid in (source, target):
                    continue
                if size(mid) >= size(source):
                    if not isinstance(target, And) or not isinstance(mid, And):
                        continue
                    if aligned(mid, target) <= aligned(source, target):
                        continue
                x, y = (mid, source) if backwards else (source, mid)
                change = self.evidence(x, y, path, level + 1)
                if change:
                    x, y = (a, mid) if backwards else (mid, b)
                    rest = self.compare(x, y, path, level + 1)
                    if rest is not None:
                        return rest + (change,) if backwards else (change,) + rest

    def unary_path(self, a, b, path, level):
        # A single occurrence selector can traverse a whole common spine.
        # Charge each inspected segment, then try just the endpoint first.
        r = self.run
        start = len(path)
        while type(a) is type(b) and isinstance(a, (Neg, Poss)):
            r.charge("generated_candidates", "max_candidates")
            r.count("unary_segments")
            a, b, path = a.arg, b.arg, path + ("arg",)
        if len(path) > start + 1:
            return self.compare(a, b, path, level + 1)

    def branches(self, a, b, path, level):
        fields = ("arg",) if isinstance(a, (Neg, Poss)) else ("left", "right")
        parts = []
        for field in fields:
            x, y = getattr(a, field), getattr(b, field)
            child = path + (field,)
            edits = self.compare(x, y, child, level + 1)
            if edits is None:
                return None
            if edits:
                parts.append((x, y, child, edits))
        flat = tuple(edit for *_, edits in parts for edit in edits)
        if len(parts) < 2 or len(flat) < self.run.cfg.max_depth:
            return flat
        # Disjoint siblings commute as edit sequences. Prove long branches
        # separately so their depths combine by max, not by addition.
        grouped = []
        for x, y, child, edits in parts:
            if len(edits) == 1:
                grouped.extend(edits)
                continue
            local = [replace(e, path=("right",) + e.path[len(child):]) for e in edits]
            proof = self.replay(E(x, y), level + 1, local)
            if not proof:
                return flat
            self.run.count("grouped_branches")
            grouped.append(Replacement(child, proof, False))
        return tuple(sorted(grouped, key=lambda e: e.fact.depth if isinstance(e, Replacement) else 0))

    def compare(self, a, b, path, level, root=False):
        r = self.run
        if a == b:
            return ()
        key = (a, b, level)
        if key in self.failed:
            r.info["cache_hits"] += 1
            return None
        r.time_check()
        if level > r.cfg.max_depth or size(E(a, b)) > r.cfg.max_formula_size:
            r.prune("max_depth" if level > r.cfg.max_depth else "max_formula_size")
            return None
        r.charge("generated_candidates", "max_candidates")
        r.info["explored_depth"] = max(level, r.info["explored_depth"])
        r.count("structural_comparisons")
        r.event("disagreement", path=path, source=show(a), target=show(b))
        # The active equivalence itself cannot be its own premise.
        change = self.evidence(a, b, path, level + int(root), reverse_only=root)
        if change:
            return (change,)
        if type(a) is type(b) and not isinstance(a, Atom):
            if isinstance(a, (Neg, Poss)) and type(a.arg) is type(b.arg) and isinstance(a.arg, (Neg, Poss)):
                part = self.unary_path(a, b, path, level)
                if part is not None:
                    return part
            part = self.branches(a, b, path, level)
            if part is not None:
                return part
        for x, y, left, right in openings(a, b, r.s.spec):
            r.event("opening", path=path, source=left, target=right)
            part = self.compare(x, y, path, level + 1)
            if part is not None:
                prefix = (Conversion(path, left, "expand"),) if left else ()
                suffix = (Conversion(path, right, "contract"),) if right else ()
                return prefix + part + suffix
        if level < r.cfg.max_depth:
            part = self.overlap(a, b, path, level)
            if part:
                return part
        self.failed.add(key)
        return None

    def prove(self, goal, level):
        edits = self.compare(goal.left, goal.right, ("right",), level, isinstance(goal, E))
        if edits:
            self.replay(goal, level, edits)

    def replay(self, goal, level, edits):
        r = self.run
        initial = type(goal)(goal.left, goal.left)
        if not r.enter(initial, level + 1):
            return
        s = r.s
        if not r.facts[initial]:
            make = s.reflexive if isinstance(goal, E) else s.identity
            r.offer(initial, "reflexivity", lambda: make(goal.left))
        if not r.facts[initial]:
            return
        context = r.facts[initial][0]
        for edit in edits:
            r.time_check()
            before, path = context.goal, edit.path
            if isinstance(edit, Conversion):
                kind, direction = edit.kind, edit.direction
                after = k.convert_definition(before, kind, direction, path, s.spec)
                r.offer(after, "structural-definition",
                        lambda: s.convert(context.ref, kind, direction, *path), context,
                        detail=dict(path=path, definition=kind, direction=direction, before=show(before)))
            else:
                h, rev = edit.fact, edit.reverse
                new = h.goal.left if rev else h.goal.right
                after = k.replace_occurrence(before, path, new, s.spec)
                r.offer(after, "structural-Sb",
                        lambda: s.sb(h.ref, context.ref, *path, reverse=rev), h, context,
                        detail=dict(path=path, reverse=rev, before=show(before), equivalence=show(h.goal)))
            if not r.facts.get(after):
                return
            context = r.facts[after][0]
        if context.goal != goal:
            raise RuntimeError("structural replay did not reach the requested goal")
        return context
