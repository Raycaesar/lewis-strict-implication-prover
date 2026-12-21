"""Optional bounded improvement. Keep the separately verified incumbent."""

from .api import verify
from .engine import Solved, Stop
from .global_planner import Agenda


def share(run, result):
    """Rebuild in verified order. Alias equal conclusions with equal dependencies."""
    c = result.checked.certificate
    refs, deps, known = {}, {}, {}
    for key in result.checked.node_order:
        run.charge("generated_candidates", "max_candidates")
        node = c.nodes[key]
        j = node.justification
        if j.kind == "postulate_instance":
            used = frozenset([j.schema_id])
        else:
            used = frozenset().union(*(deps[p] for p in j.parents))
        deps[key] = used
        identity = node.conclusion, used
        if identity in known:
            refs[key] = known[identity]
            run.count("merged_references")
        else:
            refs[key] = known[identity] = run.s._copy(c, key, refs)
    return refs[c.root]


def improve(run, incumbent):
    info = run.info
    info["original_nodes"] = len(incumbent.ids)
    info["improvements"] = []

    def consider(ref, source, plan):
        nonlocal incumbent
        nodes, deps = run.reachable(ref)
        if nodes >= len(incumbent.ids) or not run.policy.require <= deps:
            return
        out = run.s.export(ref, run.goal, proof_id="M4.1", policy=run.policy)
        verify(out, run.goal, run.s, run.policy)
        run.time_check()
        incumbent = out
        info["improvements"].append(source)
        info.update(strategy=source, primitive_node_count=len(out.ids),
                    primitive_dependencies=sorted(out.dependencies), rules=dict(out.rules),
                    root=out.checked.certificate.root, plan=plan)

    try:
        consider(share(run, incumbent), "native-sharing", info["plan"])
        if run.cfg.global_search and run.cfg.backward:
            try:
                Agenda(run).search(limit=24)
            except Solved as solved:
                fact = solved.args[0]
                consider(fact.ref, fact.method, fact.plan)
        info["improvement_stop"] = "finished"
    except Stop as exc:
        info["improvement_stop"] = str(exc)
    return incumbent
