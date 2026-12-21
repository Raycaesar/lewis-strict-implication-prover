"""One problem, one basis, one session. All facts carry native proof references."""

from collections import defaultdict, deque
from dataclasses import dataclass
from time import monotonic

from .. import kernel as k
from ..derived import Ref
from ..derived.modal import ALT, PRIMARY, S4
from ..errors import SchemaMatchError
from ..syntax import And, EquivS as E, Neg, Or, Poss, StrictImp as I, pretty_formula as show
from .algebraic import Algebra, factors
from .global_planner import Agenda
from .joins import Rewrites
from .library import Library, match
from .plans import conversions, middles, occurrences, reductions, size, unbox
from .structural import Planner


class Stop(Exception):
    pass


class Solved(Exception):
    pass


@dataclass(frozen=True)
class Fact:
    ref: Ref
    deps: frozenset
    nodes: int
    depth: int
    method: str
    plan: tuple

    @property
    def goal(self):
        return self.ref.formula


class Run:
    def __init__(self, session, goal, config, policy, info, trace, start):
        self.s, self.goal, self.cfg, self.policy = session, goal, config, policy
        self.info, self.trace = info, trace
        info.update(structural_comparisons=0, solved_equivalences=0, reused_proofs=0,
                    sb_applications=0, definition_expand=0, definition_contract=0,
                    reactivations=0, dominated_candidates=0, rejected_candidates=0,
                    pruned_dependency_policy=0)
        self.deadline = start + config.timeout
        self.reason = "plans_exhausted"
        self.facts = defaultdict(list)
        self.outgoing, self.incoming = defaultdict(list), defaultdict(list)
        self.active, self.seeded, self.visited = set(), set(), set()
        self.queue = deque()
        self.rewrites = Rewrites()
        self.projections = defaultdict(list)
        self.stack = []
        self.watch = defaultdict(dict)
        self.endpoints = defaultdict(dict)
        self.dirty = {}
        # Only an admitted fact can invalidate an attempted obligation.
        # Coalesce multiple updates until the current recursion unwinds.
        self.revisions = defaultdict(int)
        self.wanted = set()
        self.demand = defaultdict(dict)
        self.time_check()
        self.agenda = None
        self.algebra = Algebra(self)
        self.library = Library(session, alternatives=bool(policy.require))

    def count(self, key):
        self.info[key] = self.info.get(key, 0) + 1

    def prune(self, reason):
        self.count("pruned_" + reason)
        if reason != "dependency_policy" and self.reason != "dependency_policy":
            self.reason = reason

    def wake(self, fact):
        g = fact.goal
        waiting = dict(self.watch[g])
        if isinstance(g, I):
            waiting.update(self.endpoints["left", g.left])
            waiting.update(self.endpoints["right", g.right])
        for task in waiting:
            self.revisions[task] += 1
            self.dirty[task] = None

    def time_check(self):
        if monotonic() >= self.deadline:
            raise Stop("timeout")

    def event(self, action, **details):
        if len(self.trace) < 300:
            self.trace.append(dict(action=action, **details))

    def charge(self, counter, limit):
        self.time_check()
        if self.info[counter] >= getattr(self.cfg, limit):
            raise Stop(limit)
        self.info[counter] += 1

    def reachable(self, root):
        # Inspect only this session's untrusted construction graph for pruning.
        # Final costs and dependencies are independently recomputed from M1.
        seen, todo, deps = set(), [root], set()
        while todo:
            h = todo.pop()
            if h in seen:
                continue
            seen.add(h)
            parents, reason = self.s._steps[h]
            if reason["kind"] == "postulate_instance":
                deps.add(reason["schema_id"])
            todo.extend(parents)
        return len(seen), frozenset(deps)

    def offer(self, goal, method, make, *parents, detail="", macro_depth=1):
        self.charge("generated_candidates", "max_candidates")
        depth = max(macro_depth, 1 + max((p.depth for p in parents), default=0))
        if depth > self.cfg.max_depth or size(goal) > self.cfg.max_formula_size:
            reason = "max_depth" if depth > self.cfg.max_depth else "max_formula_size"
            self.prune(reason)
            self.count("rejected_candidates")
            self.event("rejected", method=method, reason=reason, detail=detail)
            return
        ref = make()
        self.time_check()
        if self.s.formula(ref) != goal:
            raise RuntimeError(f"wrong conclusion from {method}")
        if self.agenda and not self.cfg.direct:
            # A suspended child must not smuggle in the excluded root.
            seen, todo = set(), [ref]
            while todo:
                node = todo.pop()
                if node in seen:
                    continue
                if node is not ref and node.formula == self.goal:
                    self.count("excluded_root_uses")
                    return
                seen.add(node)
                todo.extend(self.s._steps[node][0])
        nodes, deps = self.reachable(ref)
        if nodes > self.cfg.max_proof_nodes or deps & self.policy.forbid:
            reason = "max_proof_nodes" if nodes > self.cfg.max_proof_nodes else "dependency_policy"
            self.prune(reason)
            if goal == self.goal:
                self.reason = reason
            self.count("rejected_candidates")
            self.event("rejected", method=method, reason=reason, detail=detail)
            return
        bucket = self.facts[goal]
        if any(f.deps == deps and f.nodes <= nodes and f.depth <= depth for f in bucket):
            self.info["cache_hits"] += 1
            self.count("dominated_candidates")
            return
        step = dict(method=method, goal=show(goal), detail=detail)
        # Keep explanations bounded even on highly shared DAGs.
        plan = tuple(item for p in parents for item in p.plan)[-99:] + (step,)
        fact = Fact(ref, deps, nodes, depth, method, plan)
        bucket.append(fact)
        bucket.sort(key=lambda f: (len(self.policy.require - f.deps), f.nodes, len(f.deps)))
        self.info["admitted_candidates"] += 1
        self.info["explored_depth"] = max(depth, self.info["explored_depth"])
        self.event("admitted", **step, score=[nodes, len(deps)], dependencies=sorted(deps))
        if isinstance(goal, I):
            self.outgoing[goal.left].append(fact)
            self.incoming[goal.right].append(fact)
        self.queue.append(fact)
        if self.cfg.backward:
            self.wake(fact)
        if method == "rewrite" or method.endswith("-Sb"):
            self.count("sb_applications")
        if method in ("definition", "forward-definition", "structural-definition"):
            self.count("definition_" + detail["direction"])
        if goal == self.goal:
            if self.policy.require <= deps:
                raise Solved(fact)
            self.reason = "dependency_policy"
            self.count("pruned_dependency_policy")
            self.event("missing", schemas=sorted(self.policy.require - deps))

        # Do not spend the last candidate on propagating a solved root.
        if self.agenda:
            self.agenda.notify(fact)

    def seed(self, goal):
        """Direct facts include restricted Sa instances used by both directions."""
        if goal in self.seeded:
            self.info["cache_hits"] += 1
            return
        self.seeded.add(goal)
        if not self.cfg.direct and goal == self.goal:
            return
        s = self.s
        options = []
        for e in self.library.entries:
            exact = e.goal == goal
            if exact and self.cfg.exact:
                env = {}
            elif self.cfg.matching:
                env = match(e.goal, goal, e.atoms)
                if env is None:
                    continue
            else:
                continue
            options.append((bool(env), len(e.path), e.nodes, e.name, e, env))
        if self.cfg.matching:
            for name in sorted(s.basis.schemas):
                try:
                    values = k.match_schema(name, goal, s.spec)
                except SchemaMatchError:
                    continue
                self.offer(goal, "schema", lambda: s.postulate(name, **values), detail=name)
        if goal != self.goal and self.facts[goal] and not self.policy.require:
            return
        for _, _, _, _, e, env in sorted(options, key=lambda option: option[:4]):
            def build():
                h = self.library.root(e)
                return s.sa(h, **env) if env else h

            self.offer(goal, "template" if env else "exact", build,
                       detail=dict(name=e.name, path=e.path, digest=e.digest))
            if goal != self.goal and self.facts[goal] and not self.policy.require:
                break

    def enter(self, goal, level):
        self.time_check()
        if level > self.cfg.max_depth or size(goal) > self.cfg.max_formula_size:
            self.prune("max_depth" if level > self.cfg.max_depth else "max_formula_size")
            return False
        if goal in self.active:
            self.event("cycle", goal=show(goal))
            return False
        self.wanted.add(goal)
        self.demand[type(goal)][goal] = None
        if goal not in self.seeded:
            self.charge("expanded_states", "max_states")
            self.info["explored_depth"] = max(level, self.info["explored_depth"])
            self.seed(goal)
            if self.cfg.forward:
                self.late_demand(goal)
        else:
            self.info["cache_hits"] += 1
        return True

    def solve(self, goal, level=1, shallow=False):
        entered = self.enter(goal, level)
        if self.stack and level <= self.cfg.max_depth:
            self.watch[goal][self.stack[-1]] = None
        if not entered:
            return ()
        if shallow or not self.cfg.backward or (self.facts[goal] and not self.policy.require):
            return tuple(self.facts[goal])
        task = (goal, level)
        key = (task, len(self.facts[goal]), self.revisions[task])
        if key in self.visited:
            return tuple(self.facts[goal])
        self.visited.add(key)
        self.active.add(goal)
        self.dirty.pop(task, None)
        self.stack.append(task)
        try:
            self.backward(goal, level)
        finally:
            self.stack.pop()
            self.active.remove(goal)
        return tuple(self.facts[goal])

    def join(self, a, b, method):
        x, y, z = a.goal.left, a.goal.right, b.goal.right
        self.offer(I(x, z), method, lambda: self.s.chain(a.ref, b.ref), a, b, detail=show(y))

    def backward(self, g, level):
        s = self.s
        if isinstance(g, (I, E)) and g.left == g.right:
            self.offer(g, "reflexivity", lambda: (s.identity if isinstance(g, I)
                                                 else s.reflexive)(g.left))
        if level >= self.cfg.max_depth:
            self.prune("max_depth")
            return
        if (isinstance(g, E) and isinstance(g.right, Poss)
                and s.basis.basis_id in (S4, PRIMARY, ALT) and (self.cfg.direct or g != self.goal)):
            cursor, layers = g.left, 0
            while isinstance(cursor, Poss):
                layers += 1
                cursor = cursor.arg
                if cursor == g.right.arg and layers > 1:
                    self.offer(g, "iteration", lambda: s.fold(cursor, layers), detail=layers)
                    if self.facts[g] and not self.policy.require:
                        return
        if isinstance(g, I) or (isinstance(g, E) and g.left != g.right):
            # Keep short structural comparisons and ordinary projection
            # chains first. Avoid branching over long products or duals.
            wide = any(sum(1 for _ in factors(t, type(t))) > 4
                       for t in (g.left, g.right) if isinstance(t, (And, Or)))
            early = wide or (isinstance(g, I) and isinstance(g.right, Or))
            local = Planner(self).prove if isinstance(g, E) else self.arrows
            if early:
                self.algebra.try_goal(g)
            if not self.facts[g] or self.policy.require:
                local(g, level)
            if not early and (not self.facts[g] or self.policy.require):
                self.algebra.try_goal(g)
            if self.facts[g] and not self.policy.require:
                return
        if isinstance(g, (And, E)):
            a, b = g.left, g.right
            if isinstance(g, E):
                a, b = I(a, b), I(b, a)
            for h in self.solve(a, level + 1):
                for j in self.solve(b, level + 1):
                    if isinstance(g, E):
                        self.offer(g, "equivalence", lambda: s.equivalence(h.ref, j.ref), h, j)
                    else:
                        self.offer(g, "adjunction", lambda: s.ad(h.ref, j.ref), h, j)
        if not self.facts[g] or self.policy.require:
            self.rewrite(g, level)
        if isinstance(g, I) and g.left != g.right and (not self.facts[g] or self.policy.require):
            Planner(self).prove(g, level)

    def arrows(self, g, level):
        s = self.s
        x, z = g.left, g.right
        if isinstance(x, And) and z == x.right:
            swapped = And(x.right, x.left)
            for h in self.solve(I(x, swapped), level + 1, True):
                for j in self.solve(I(swapped, z), level + 1, True):
                    self.join(h, j, "right-projection")
            if self.facts[g] and not self.policy.require:
                return
        for eq, right in ((E(x, z), False), (E(z, x), True)):
            for f in self.solve(eq, level + 1, True):
                self.offer(g, "direction", lambda: s.directions(f.ref)[right], f)
        # Backward obligations consume already established outgoing/incoming edges.
        self.endpoints["left", x][self.stack[-1]] = None
        self.endpoints["right", z][self.stack[-1]] = None
        existing = [f.goal.right for f in self.outgoing[x]]
        existing += [f.goal.left for f in self.incoming[z]]
        candidates = dict.fromkeys([*existing, *middles(x, z)])
        target_parts = {part for _, part in occurrences(z)}
        for y in sorted(candidates, key=lambda t: (
                -bool(self.facts.get(I(x, t))) - bool(self.facts.get(I(t, z))),
                not (isinstance(x, Poss) and x.arg == t),
                -sum(part in target_parts for _, part in occurrences(t)), size(t))):
            if y in (x, z):
                continue
            left, right = I(x, y), I(y, z)
            self.event("middle", formula=show(y), goal=show(g))
            a = self.solve(left, level + 1, True)
            b = self.solve(right, level + 1, True)
            if not a and isinstance(x, And) and y == x.right:
                a = self.solve(left, level + 1)
            if not (a or b):
                continue
            if not b:
                b = self.solve(right, level + 1)
            if not a:
                a = self.solve(left, level + 1)
            for h in a:
                for j in b:
                    self.join(h, j, "transitivity")
            if self.facts[g] and not self.policy.require:
                return
        # Try contraposition inside an arrow. The context must itself
        # be provable in the selected basis (e.g. A8 or its replay).
        if isinstance(z, I) and isinstance(x, I):
            opposite = I(Neg(z.right), Neg(z.left))
            for context in self.solve(I(x, opposite), level + 1, True):
                for law in self.solve(E(z, opposite), level + 1, True):
                    self.offer(g, "contraposition-Sb",
                               lambda: s.sb(law.ref, context.ref, "right", reverse=True),
                               law, context, detail=dict(path=("right",), reverse=True,
                                                         before=show(context.goal)))
        # A lifted arrow requires a theorem proving this particular lifting.
        pair = None
        if isinstance(x, Poss) and isinstance(z, Poss):
            pair = x.arg, z.arg
        elif unbox(x) is not None and unbox(z) is not None:
            pair = unbox(x), unbox(z)
        if pair:
            premise = I(*pair)
            for law in self.solve(I(premise, g), level + 1, True):
                for fact in self.solve(premise, level + 1):
                    self.offer(g, "lift", lambda: s.smp(fact.ref, law.ref), fact, law)

    def rewrite(self, g, level):
        s = self.s
        for path, node in occurrences(g):
            for other in reductions(node):
                if node == other:
                    continue
                before = k.replace_occurrence(g, path, other, s.spec)
                for reverse in (False, True):
                    eq = E(node, other) if reverse else E(other, node)
                    for h in self.solve(eq, level + 1, True):
                        for t in self.solve(before, level + 1, True):
                            self.offer(g, "rewrite", lambda: s.sb(h.ref, t.ref, *path, reverse=reverse),
                                       h, t, detail=dict(path=path, reverse=reverse, before=show(before)))
        for before, kind, direction, path in conversions(g, s.spec):
            for h in self.solve(before, level + 1, True):
                self.offer(g, "definition", lambda: s.convert(h.ref, kind, direction, *path),
                           h, detail=dict(path=path, direction=direction, definition=kind))

    def search(self):
        try:
            if not self.enter(self.goal, 1):
                return None
            if self.cfg.global_only:
                if isinstance(self.goal, (I, E)) and self.goal.left == self.goal.right:
                    make = self.s.identity if isinstance(self.goal, I) else self.s.reflexive
                    self.offer(self.goal, "reflexivity", lambda: make(self.goal.left))
                if isinstance(self.goal, (I, E)):
                    self.algebra.try_goal(self.goal)
                Agenda(self).search()
                self.info["plans_exhausted"] = True
                return None
            if self.cfg.max_depth > 1 and self.cfg.forward:
                self.forward()
            if self.cfg.backward:
                self.solve(self.goal)
            while True:
                if self.cfg.forward:
                    self.saturate()
                if not self.dirty:
                    break
                task = next(iter(self.dirty))
                del self.dirty[task]
                self.count("reactivations")
                self.solve(*task)
            if self.cfg.global_search and self.cfg.backward:
                Agenda(self).search()
            self.time_check()
            self.info["plans_exhausted"] = True
            self.event("exhausted", reason=self.reason)
        except Solved as solved:
            return solved.args[0]

    def forward(self):
        """Seed a finite agenda from subformulas and one layer of useful edges."""
        g = self.goal
        for _, sub in occurrences(g):
            if sub != g and isinstance(sub, (I, E, And)):
                self.enter(sub, 2)
        if isinstance(g, I):
            for mid in dict.fromkeys(middles(g.left, g.right)):
                if mid not in (g.left, g.right):
                    self.enter(I(g.left, mid), 2)
                    self.enter(I(mid, g.right), 2)
            if isinstance(g.left, Poss) and isinstance(g.right, Poss):
                demand = I(g.left.arg, g.right.arg)
                # Queue detachment only when the premise already has a proof.
                self.enter(demand, 2)
                if self.facts[demand] and not self.facts[g]:
                    self.enter(I(demand, g), 2)
            for eq in (E(g.left, g.right), E(g.right, g.left)):
                self.enter(eq, 2)
        self.saturate()
        # A second wave tries small local changes to the target. Both the
        # changed theorem and the rewrite evidence must be established facts.
        for before, _, _, path in conversions(g, self.s.spec):
            if not path:
                self.enter(before, 2)
        for path, node in occurrences(g):
            for other in reductions(node):
                if size(other) >= size(node):
                    continue
                before = k.replace_occurrence(g, path, other, self.s.spec)
                self.enter(before, 2)
                if self.facts.get(before):
                    self.enter(E(other, node), 2)
                    self.enter(E(node, other), 2)
        self.saturate()

    def late_demand(self, goal):
        """Join parents already drained before the first demand for goal.

        Queued parents will see the demand in saturate. Probe only matching
        endpoints and exact predecessors among the processed facts here.
        """
        done = self.rewrites.processed
        if not done:
            return
        s = self.s
        if isinstance(goal, I):
            for reverse, eq in enumerate((E(goal.left, goal.right), E(goal.right, goal.left))):
                for h in done.get(eq, ()):
                    self.offer(goal, "forward-direction", lambda: s.directions(h.ref)[reverse], h)
            for a in self.outgoing.get(goal.left, ()):
                if a in done.get(a.goal, ()):
                    for b in done.get(I(a.goal.right, goal.right), ()):
                        self.join(a, b, "forward-chain")
        if isinstance(goal, And):
            for a in done.get(goal.left, ()):
                for b in done.get(goal.right, ()):
                    self.offer(goal, "forward-Ad", lambda: s.ad(a.ref, b.ref), a, b)
        for arrow in self.incoming.get(goal, ()):
            if arrow in done.get(arrow.goal, ()):
                for a in done.get(arrow.goal.left, ()):
                    self.offer(goal, "forward-Smp", lambda: s.smp(a.ref, arrow.ref), a, arrow)
        for h, right in self.projections.get(goal, ()):
            self.offer(goal, "forward-project", lambda: s.project(h.ref, right=right), h)
        for before, kind, direction, path in conversions(goal, s.spec):
            self.time_check()
            for h in done.get(before, ()):
                self.offer(goal, "forward-definition",
                           lambda: s.convert(h.ref, kind, direction, *path), h,
                           detail=dict(path=path, direction=direction, definition=kind))
        self.rewrites.demand(self, goal)

    def saturate(self):
        """Only join indexed facts that land in the current demand set."""
        s = self.s
        while self.queue:
            self.time_check()
            f = self.queue.popleft()
            a = f.goal
            if f.depth >= self.cfg.max_depth:
                continue
            if isinstance(a, I):
                for h in tuple(self.facts.get(a.left, ())):
                    if a.right in self.wanted:
                        self.offer(a.right, "forward-Smp", lambda: s.smp(h.ref, f.ref), h, f)
                for h in tuple(self.incoming[a.left]):
                    if I(h.goal.left, a.right) in self.wanted:
                        self.join(h, f, "forward-chain")
                for h in tuple(self.outgoing[a.right]):
                    if I(a.left, h.goal.right) in self.wanted:
                        self.join(f, h, "forward-chain")
            for h in tuple(self.outgoing[a]):
                if h.goal.right in self.wanted:
                    self.offer(h.goal.right, "forward-Smp", lambda: s.smp(f.ref, h.ref), f, h)
            if isinstance(a, And):
                for right, part in enumerate((a.left, a.right)):
                    self.projections[part].append((f, bool(right)))
                    if part in self.wanted:
                        self.offer(part, "forward-project", lambda: s.project(f.ref, right=bool(right)), f)
            if isinstance(a, E):
                for i, arrow in enumerate((I(a.left, a.right), I(a.right, a.left))):
                    if arrow in self.wanted:
                        self.offer(arrow, "forward-direction", lambda: s.directions(f.ref)[i], f)
            for goal in self.demand[And]:
                if goal.left == a:
                    for h in tuple(self.facts.get(goal.right, ())):
                        self.offer(goal, "forward-Ad", lambda: s.ad(f.ref, h.ref), f, h)
                elif goal.right == a:
                    for h in tuple(self.facts.get(goal.left, ())):
                        self.offer(goal, "forward-Ad", lambda: s.ad(h.ref, f.ref), h, f)
            for result, kind, inverse, path in conversions(a, s.spec):
                if result in self.wanted:
                    direction = "contract" if inverse == "expand" else "expand"
                    self.offer(result, "forward-definition",
                               lambda: s.convert(f.ref, kind, direction, *path), f,
                               detail=dict(path=path, direction=direction, definition=kind))
            self.rewrites.index(self, f)
