"""Bounded native proof search. Run from the checkout root."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys

from ..derived import Policy
from .api import BOUNDED, ERROR, INVALID, PROVED, SearchConfig, prove

CODES = {PROVED: 0, BOUNDED: 1, INVALID: 2, ERROR: 3}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def arguments():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("command", choices=["prove"])
    parser.add_argument("--system", required=True, help="S1 through S5")
    parser.add_argument("--basis", help="exact ID, defaults to primary for S5")
    parser.add_argument("--goal", required=True, help="quoted surface formula")
    parser.add_argument("--output", type=Path, required=True, help="fresh directory")
    parser.add_argument("--require", action="append", default=[])
    parser.add_argument("--forbid", action="append", default=[])
    parser.add_argument("--no-b5", action="store_true")
    parser.add_argument("--no-exact", action="store_true", help="disable exact retrieval")
    parser.add_argument("--no-direct", action="store_true", help="skip whole-goal matches")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--no-global", action="store_true")
    modes.add_argument("--global-only", action="store_true")
    parser.add_argument("--improve", action="store_true")
    for key, value in vars(SearchConfig()).items():
        if type(value) is not bool:
            parser.add_argument("--" + key.replace("_", "-"), type=type(value),
                                default=value, help=f"default {value}")
    return parser.parse_args()


def destination(path):
    if path.is_symlink() or path.exists():
        raise ValueError("output already exists")
    path = path.resolve()
    if not path.parent.is_dir():
        raise ValueError("missing parent directory")
    for root in path.parents:
        if (root / ".git").exists() or root == Path.cwd():
            if path.relative_to(root).parts[0] in {
                "spec", "audit", "Strict_Implication", "proofs", "src", ".git", ".github",
                "tests", "scripts",
            }:
                raise ValueError("protected output directory")
    return path


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True) + "\n").encode()


def main():
    try:
        args = arguments()
        out = destination(args.output)
        policy = Policy(frozenset(args.require), frozenset(args.forbid) |
                        ({"B5"} if args.no_b5 else set()))
        config = SearchConfig(global_search=not args.no_global, global_only=args.global_only,
                              improve=args.improve, exact=not args.no_exact, direct=not args.no_direct,
                              **{k: v for k, v in vars(args).items()
                                 if k.startswith("max_") or k == "timeout"})
        result = prove(args.goal, args.system, args.basis, policy=policy, config=config)
        summary = result.summary
        if result.result in (PROVED, BOUNDED):
            files = {"search_trace.json": encode(dict(events=result.trace, summary=summary))}
            if result.proof:
                files["proof.json"] = result.proof.raw
                files["proof.txt"] = (result.proof.text + "\n").encode()
            files["summary.json"] = encode(summary)
            # Reserve the directory exclusively. Roll back only files
            # created here, including a partially written final summary.
            with ExitStack() as rollback:
                out.mkdir()
                rollback.callback(out.rmdir)
                for name, data in files.items():
                    path = out / name
                    with path.open("xb") as stream:
                        rollback.callback(path.unlink, missing_ok=True)
                        stream.write(data)
                rollback.pop_all()
    except (ValueError, FileExistsError) as exc:
        summary = dict(result=INVALID, stop_reason=str(exc))
    except Exception as exc:
        summary = dict(result=ERROR, stop_reason=f"{type(exc).__name__}: {exc}")
    sys.stdout.buffer.write(encode(summary))
    return CODES[summary["result"]]


if __name__ == "__main__":
    sys.exit(main())
