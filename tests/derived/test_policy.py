import subprocess
import sys

import pytest

from lewis_prover.derived import Policy, PolicyError


@pytest.mark.parametrize("require,forbid,error", [
    ([], ["b5"], "unknown"), ([], ["B50"], "unknown"), (["B9"], [], "unknown"),
    (["B5"], ["B5"], "both"), (["A8"], [], "missing"), ([], ["B5"], "forbidden"),
    (["B5"], ["A8"], None),
])
def test_policy(s, tmp_path, require, forbid, error):
    policy = Policy(frozenset(require), frozenset(forbid))
    actual = frozenset({"B5"})
    out = tmp_path / "delivery"
    args = [sys.executable, "-m", "lewis_prover.derived", "a7", "p", "--output", out]
    for flag, names in [("--require", require), ("--forbid", forbid)]:
        for name in names:
            args.extend([flag, name])
    proc = subprocess.run(args, capture_output=True, text=True)
    if error:
        assert proc.returncode and error in proc.stderr and not out.exists()
        with pytest.raises(PolicyError, match=error):
            policy.check(actual)
        with pytest.raises(PolicyError, match=error):
            policy.check(actual, s.spec)
    else:
        policy.check(actual)
        assert proc.returncode == 0
        s.import_bytes((out / "proof.json").read_bytes(), policy=policy)


@pytest.mark.parametrize("args", [
    ["--list", "--forbid", "b5"], ["a7", "p", "--forb", "B5"],
    ["a7", "p", "--no-b5", "--require", "B5"],
])
def test_invalid_options(tmp_path, args):
    out = tmp_path / "invalid"
    proc = subprocess.run([sys.executable, "-m", "lewis_prover.derived", *args,
                           "--output", out], capture_output=True)
    assert proc.returncode and not out.exists()
