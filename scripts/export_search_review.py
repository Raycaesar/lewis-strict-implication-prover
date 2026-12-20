"""Generate a fresh representative suite for an independent M1 checkout."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy

from lewis_prover.derived import Policy
from lewis_prover.derived.modal import PRIMARY, ALT
from lewis_prover.kernel import check_certificate
from lewis_prover.search import PROVED, SearchConfig, SearchEngine
from lewis_prover.syntax import parse_formula
from scripts.search_cases import COMBINATIONS, ORDINARY


def cases(engine):
    for file in sorted(engine.corpus.glob("s*/S*.json")):
        c = check_certificate(file.read_bytes(), engine.spec).certificate
        yield file.stem, c.basis_id, c.goal, {}
    for name, policy in (("A7-reduced", Policy(forbid={"B5"})),
                         ("A7-required", Policy(require={"B5"}))):
        yield name, "S1", "~<>p strictif ~p", dict(policy=policy)
    reduced = Policy(forbid={"B5"})
    for name, b, goal in runpy.run_path("tests/search/cases.py")["TEMPLATES"]:
        yield "template-" + name, b, goal, dict(policy=reduced)
    for name, b, goal in ORDINARY + COMBINATIONS:
        yield "full-" + name, b, goal, dict(policy=reduced)
    for name, b, goal in COMBINATIONS:
        yield "compose-" + name, b, goal, dict(policy=reduced,
                                               config=SearchConfig(exact=False, direct=False))


def export(directory):
    engine = SearchEngine()
    directory.mkdir()
    rows = []
    for name, b, goal, options in cases(engine):
        basis = {"PRIMARY": PRIMARY, "ALT": ALT}.get(b, b if "_" in b else None)
        system = engine.spec.bases[basis].system_id if basis else b
        goal = parse_formula(goal) if isinstance(goal, str) else goal
        result = engine.prove(goal, system, basis, **options)
        if result.result != PROVED:
            raise RuntimeError(result.summary)
        raw = result.proof.raw
        with (directory / (name + ".json")).open("xb") as out:
            out.write(raw)
        rows.append(dict(case=name, ast=goal.to_ast(), sha256=sha256(raw).hexdigest(),
                         **result.summary))
    (directory / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    export(parser.parse_args().directory)
