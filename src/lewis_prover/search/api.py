"""Search boundary. Only a rechecked native document can leave as PROVED."""

from collections import Counter
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from time import monotonic

from .. import kernel as k
from ..derived import Modal, Policy, Result
from ..derived.modal import PRIMARY
from ..derived.session import dependencies
from ..syntax import Formula, parse_formula, pretty_formula

PROVED = "PROVED"
BOUNDED = "NO_PROOF_FOUND_WITHIN_CURRENT_BOUNDS"
INVALID = "INVALID_INPUT"
ERROR = "INTERNAL_ERROR"


@dataclass(frozen=True)
class SearchConfig:
    max_depth: int = 8
    max_states: int = 300
    max_candidates: int = 1200
    max_formula_size: int = 160
    max_proof_nodes: int = 3000
    timeout: float = 15.0
    exact: bool = True
    matching: bool = True
    backward: bool = True
    forward: bool = True
    direct: bool = True
    global_search: bool = True
    global_only: bool = False
    improve: bool = False

    def validate(self):
        for key, value in vars(self).items():
            if key.startswith("max_"):
                if type(value) is not int or value < 0:
                    raise ValueError(f"expected nonnegative integer for {key}")
            elif key == "timeout":
                if type(value) not in (float, int) or not isfinite(value) or value < 0:
                    raise ValueError("expected finite nonnegative timeout")
            elif type(value) is not bool:
                raise ValueError(f"expected boolean for {key}")


@dataclass
class SearchResult:
    result: str
    summary: dict
    trace: list
    proof: Result | None = None


def verify(out, goal, session, policy):
    spec = session.spec
    c = k.check_certificate(out.raw, spec).certificate
    deps = dependencies(c)
    policy.check(deps, spec)
    if ((c.system, c.basis_id) != (session.basis.system_id, session.basis.basis_id)
            or c.goal != goal or c.nodes[c.root].conclusion != goal
            or deps != out.dependencies or len(c.nodes) != len(out.ids)
            or set(c.nodes) != set(out.ids.values())
            or Counter(n.justification.kind for n in c.nodes.values()) != out.rules):
        raise RuntimeError("native delivery mismatch")


class SearchEngine:
    def __init__(self, spec=None, corpus=None):
        self.spec = k.load_frozen_spec() if spec is None else k.validate_frozen_spec(spec)
        self.corpus = Path(corpus) if corpus is not None else self.spec.repository_root / "proofs/historical"

    def prove(self, goal: str | Formula, system: str, basis=None, *,
              config=SearchConfig(), policy=Policy()) -> SearchResult:
        from .engine import Run, Stop

        start = monotonic()
        info = dict(goal=str(goal) if isinstance(goal, str) else None, system=system,
                    basis_id=basis, strategy=None, generated_candidates=0,
                    admitted_candidates=0, expanded_states=0, explored_depth=0, cache_hits=0,
                    primitive_node_count=0, primitive_dependencies=[], rules={})
        trace = []

        def finish(status, reason, proof=None):
            info.update(result=status, stop_reason=reason, elapsed_time=monotonic() - start)
            return SearchResult(status, info, trace, proof)

        try:
            config.validate()
            policy.validate(self.spec)
            if basis is None:
                choices = [b for b, v in self.spec.bases.items() if v.system_id == system]
                if not choices:
                    raise ValueError("unknown system")
                basis = PRIMARY if system == "S5" else choices[0]
            session = Modal(self.spec, system, basis, self.corpus)
            info["basis_id"] = basis
            if isinstance(goal, str):
                goal = parse_formula(goal)
            if not isinstance(goal, Formula):
                raise ValueError("expected a formula")
            info["goal"] = pretty_formula(goal)
            k.object_atom_names(goal, self.spec)
        except (ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError) as exc:
            return finish(INVALID, str(exc))

        try:
            run = Run(session, goal, config, policy, info, trace, start)
            fact = run.search()
            if fact is None:
                return finish(BOUNDED, run.reason)
            out = session.export(fact.ref, goal, proof_id="M4.1", policy=policy)
            verify(out, goal, session, policy)
            if len(out.ids) != fact.nodes or out.dependencies != fact.deps:
                raise RuntimeError("search accounting mismatch")
            run.time_check()
            info.update(primitive_node_count=len(out.ids), primitive_dependencies=sorted(out.dependencies),
                        strategy=fact.method, rules=dict(out.rules), plan=fact.plan,
                        root=out.checked.certificate.root)
            if config.improve and len(out.ids) > 1:
                from .improve import improve
                out = improve(run, out)
            return finish(PROVED, "verified", out)
        except Stop as exc:
            return finish(BOUNDED, str(exc))
        except KeyboardInterrupt:
            return finish(BOUNDED, "interrupted")
        except Exception as exc:
            return finish(ERROR, f"{type(exc).__name__}: {exc}")


def prove(goal, system, basis=None, **options):
    return SearchEngine().prove(goal, system, basis, **options)
