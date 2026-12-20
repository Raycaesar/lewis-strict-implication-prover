from pathlib import Path

import pytest

from lewis_prover.derived import Core
from lewis_prover.kernel import load_frozen_spec


@pytest.fixture(scope="session")
def spec():
    return load_frozen_spec(Path(__file__).resolve().parents[2])


@pytest.fixture
def s(spec):
    return Core(spec, "S1", "S1_B1_B7")
