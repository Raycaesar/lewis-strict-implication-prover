from pathlib import Path
import subprocess
import sys

import pytest

from lewis_prover.derived.__main__ import SIGNATURES, build
from lewis_prover.derived.modal import Modal
from lewis_prover.syntax import parse_formula


@pytest.mark.parametrize("name", SIGNATURES)
def test_entry(spec, name):
    count, bases = SIGNATURES[name]
    for basis in bases:
        s = Modal(spec, basis[:2], basis, Path("proofs/historical"))
        terms = list(map(parse_formula, ["p | ~q", "p", "<>q"][:count]))
        proof, goal = build(s, name, terms, True, 4)
        assert "B5" not in s.export(proof, goal).dependencies


@pytest.mark.parametrize("args", [
    ["unknown"], ["12.44", "p"], ["12.44", "p", "("],
    ["fold", "p", "--basis", "S1_B1_B7"], ["fold", "p", "--layers", "0"],
    ["a7", "p", "--goal", "p"], ["a7", "p", "--forbid", "B5"],
    ["possible", "p", "--require", "C12"], ["iterate", "p", "--layers", "2"],
])
def test_invalid(tmp_path, args):
    out = tmp_path / "failed"
    result = subprocess.run([sys.executable, "-m", "lewis_prover.derived", *args,
                             "--output", out], capture_output=True)
    assert result.returncode and b"error:" in result.stderr
    assert not out.exists()
