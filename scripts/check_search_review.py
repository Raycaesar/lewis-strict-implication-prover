"""Run from the certified M1 checkout using only M1 and the standard library."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from lewis_prover import kernel as k
from lewis_prover.errors import CertificateValidationError
from lewis_prover.syntax import Atom


def verify(job):
    directory, row, mutate = job
    spec = k.load_frozen_spec()
    name = row["case"]
    raw = (directory / (name + ".json")).read_bytes()
    c = k.check_certificate(raw, spec).certificate
    rules = Counter(node.justification.kind for node in c.nodes.values())
    deps = sorted({j.schema_id for node in c.nodes.values()
                   if isinstance(j := node.justification, k.PostulateInstance)})
    if (sha256(raw).hexdigest() != row["sha256"] or row["ast"] != c.goal.to_ast()
            or row["system"] != c.system or row["basis_id"] != c.basis_id
            or row["root"] != c.root or row["rules"] != rules
            or row["primitive_dependencies"] != deps or row["primitive_node_count"] != len(c.nodes)):
        raise RuntimeError(f"manifest mismatch in {name}")
    rejected = 0
    if mutate:
        # Parse for mutation only after the original bytes pass the strict boundary.
        doc = json.loads(raw)
        for key, node in doc["nodes"].items():
            before = node["conclusion"]
            node["conclusion"] = Atom("mutated_conclusion").to_ast()
            if before == node["conclusion"]:
                raise RuntimeError("mutation had no effect")
            try:
                k.check_certificate(json.dumps(doc).encode(), spec)
            except CertificateValidationError:
                rejected += 1
            else:
                raise RuntimeError(f"mutation accepted in {name} at {key}")
            node["conclusion"] = before
    return name, len(c.nodes), rejected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mutate", action="store_true")
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if not Path(k.__file__).resolve().is_relative_to(Path.cwd() / "src"):
        raise RuntimeError("kernel did not come from this checkout")
    rows = json.loads((args.directory / "manifest.json").read_bytes())
    with ProcessPoolExecutor(args.jobs) as pool:
        for result in pool.map(verify, [(args.directory, row, args.mutate) for row in rows]):
            print(*result, flush=True)
