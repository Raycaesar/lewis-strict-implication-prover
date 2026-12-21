"""Closed proof discovery and checked transport into a single destination."""

from collections import deque
from dataclasses import dataclass
from hashlib import sha256

from ..derived import Modal, TargetError
from ..derived.modal import ALT, PRIMARY, ROUTES, S1, S3, S4, replay_path
from ..derived.session import dependencies
from ..kernel import check_certificate, object_atom_names
from ..syntax import Atom, Formula, Neg, Poss, parse_formula


def recipes(spec, corpus):
    """Each recipe builds one atomic template in a fresh source session."""
    p, q, r = map(Atom, "pqr")

    def recipe(basis, construct):
        def make():
            s = Modal(spec, spec.bases[basis].system_id, basis, corpus)
            h = construct(s)
            return s.export(h, h.formula).raw
        return make

    return {
        "12.5": recipe(S1, lambda s: s.associate(p, q, r)),
        "12.44": recipe(S1, lambda s: s.contraposition(p, q, reduced=corpus)),
        "12.6": recipe(S1, lambda s: s.rotate(p, q, r, reduced=corpus)),
        "eliminate": recipe(S1, lambda s: s.eliminate(p)),
        "double": recipe(S1, lambda s: s.double(p, reduced=corpus)),
        "possible": recipe(S1, lambda s: s.possible(p)),
        "32.02": recipe(S1, lambda s: s.feys().strict(p, q)),
        "32.12": recipe(S1, lambda s: s.feys().exportation(p, q, r)),
        "33.11": recipe(S1, lambda s: s.feys().necessity(p)),
        "33.31": recipe(S1, lambda s: s.feys().distribution(p, q)),
        "33.4": recipe(S1, lambda s: s.feys().lemma(p, q, r)),
        "G": recipe(S1, lambda s: s.feys().g(p, q)),
        "monotone": recipe(S3, lambda s: s.monotone(p, q)),
        "dual": recipe(S3, lambda s: s.monotone(p, q, dual=True)),
        "60.43": recipe(S4, lambda s: s.feys().monotone(p, q)),
        "B8": recipe(S4, lambda s: s.feys().b8(p, q)),
        "C11-alt": recipe(ALT, lambda s: s.c11_equivalence(p)),
        "combined-alt": recipe(ALT, lambda s: s.combined(p)),
        "combined-primary": recipe(PRIMARY, lambda s: s.combined(p)),
    }


def routes(source, dest):
    """Simple licensed paths, shortest first. Longer paths can change dependencies."""
    queue = deque([(source,)])
    while queue:
        path = queue.popleft()
        if path[-1] == dest:
            yield path
            continue
        for a, b in ROUTES:
            if a == path[-1] and b not in path:
                queue.append(path + (b,))


def route(source, dest):
    return next(routes(source, dest), ())


def match(pattern, target, parameters):
    """One directional match. Bound values are opaque, even on name collisions."""
    env = {}
    pending = [(pattern, target)]
    while pending:
        a, b = pending.pop()
        if isinstance(a, Atom) and a.name in parameters:
            if env.setdefault(a.name, b) != b:
                return None
        elif type(a) is not type(b):
            return None
        elif isinstance(a, Atom):
            if a != b:
                return None
        elif isinstance(a, (Neg, Poss)):
            pending.append((a.arg, b.arg))
        else:
            pending.extend([(a.right, b.right), (a.left, b.left)])
    return env


@dataclass(frozen=True)
class Entry:
    name: str
    proof_id: str
    system: str
    basis: str
    goal: Formula
    atoms: tuple
    nodes: int
    deps: tuple
    digest: str
    path: tuple


def entries(dest, *, alternatives=False):
    from .index import ROWS

    for name, pid, system, basis, goal, atoms, nodes, deps, digest in ROWS:
        for index, path in enumerate(routes(basis, dest)):
            if index and not any(ROUTES[edge].intersection(deps)
                                 for edge in zip(path, path[1:])):
                continue
            yield Entry(name, pid, system, basis, parse_formula(goal), atoms, nodes,
                        deps, digest, path)
            if not alternatives:
                break


class Library:
    def __init__(self, session, *, alternatives=False):
        self.s = session
        self.entries = tuple(entries(session.basis.basis_id, alternatives=alternatives))
        self.make = recipes(session.spec, session.corpus)
        self.roots = {}

    def read(self, entry):
        name = entry.name
        if name in self.make:
            return self.make[name]()
        base = self.s.corpus
        if name == "A8":
            return (base.parent / "derived/A8.json").read_bytes()
        return (base / name[:2].lower() / (name + ".json")).read_bytes()

    def root(self, e):
        if e in self.roots:
            return self.roots[e]
        raw = self.read(e)
        s = self.s
        c = check_certificate(raw, s.spec).certificate
        if ((c.proof_id, c.system, c.basis_id, c.goal) != (e.proof_id, e.system, e.basis, e.goal)
                or len(c.nodes) != e.nodes or dependencies(c) != set(e.deps)
                or object_atom_names(c.goal, s.spec) != set(e.atoms)
                or sha256(raw).hexdigest() != e.digest):
            raise TargetError(f"unexpected template content: {e.name}")
        if len(e.path) > 1:
            raw = replay_path(s.spec, s.corpus, raw, e.path)[-1].result.raw
        self.roots[e] = s.import_bytes(raw, goal=e.goal)
        return self.roots[e]
