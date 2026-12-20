import pytest

from lewis_prover.search import SearchEngine


@pytest.fixture(scope="session")
def engine():
    return SearchEngine()
