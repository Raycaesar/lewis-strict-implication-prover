"""Incremental surface occurrence join for forward replacement."""

from collections import defaultdict

from .. import kernel as k
from ..syntax import EquivS, pretty_formula as show
from .plans import occurrences


class Rewrites:
    def __init__(self):
        self.contexts = defaultdict(list)
        self.rules = defaultdict(list)
        self.processed = defaultdict(list)

    def demand(self, run, goal):
        # Both parents may already have left the queue. Look up the
        # predecessor at each target occurrence without storing variants.
        for path, node in occurrences(goal):
            for eq, rev in self.rules.get(node, ()):
                run.time_check()
                old = eq.goal.left if rev else eq.goal.right
                before = k.replace_occurrence(goal, path, old, run.s.spec)
                for context in self.processed.get(before, ()):
                    self.emit(run, goal, eq, not rev, context, path)

    def index(self, run, fact):
        a = fact.goal
        self.processed[a].append(fact)
        if isinstance(a, EquivS) and a.left != a.right:
            for rev, old in ((False, a.left), (True, a.right)):
                self.rules[old].append((fact, rev))
                for context, path in self.contexts[old]:
                    self.join(run, fact, rev, context, path)
        for path, node in occurrences(a):
            self.contexts[node].append((fact, path))
            for eq, rev in self.rules[node]:
                self.join(run, eq, rev, fact, path)

    def join(self, run, eq, rev, context, path):
        run.time_check()
        new = eq.goal.left if rev else eq.goal.right
        result = k.replace_occurrence(context.goal, path, new, run.s.spec)
        if result in run.wanted:
            self.emit(run, result, eq, rev, context, path)

    @staticmethod
    def emit(run, result, eq, rev, context, path):
        run.offer(result, "forward-Sb",
                  lambda: run.s.sb(eq.ref, context.ref, *path, reverse=rev), eq, context,
                  detail=dict(path=path, reverse=rev, before=show(context.goal)))
