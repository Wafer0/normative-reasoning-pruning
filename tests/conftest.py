import pytest

from src.flatten import flatten_hierarchy
from src.generation import build_sample
from src.hierarchy import FIXTURES, Hierarchy, load_hierarchy
from src.opinion import load_cases


@pytest.fixture(scope="session")
def h():
    return load_hierarchy(FIXTURES / "figure3.json")


@pytest.fixture(scope="session")
def flat_h(h):
    return flatten_hierarchy(h)


@pytest.fixture(scope="session")
def cases(h):
    return {
        **load_cases(FIXTURES / "observation1_part1.json", h),
        **load_cases(FIXTURES / "observation1_part2.json", h),
    }


@pytest.fixture(scope="session")
def earlier_h():
    """The 12 links of an earlier Figure 3 transcription."""
    links = [
        ("f1", "p"), ("f2", "p"), ("f3", "p_prime"), ("f4", "r"), ("f5", "r_prime"), ("f6", "r_prime"),
        ("p", "q"), ("p_prime", "q_prime"), ("q", "pi"), ("r", "pi"), ("q_prime", "delta"), ("r_prime", "delta"),
    ]
    return Hierarchy(links, [("p", "p_prime"), ("q", "q_prime"), ("r", "r_prime"), ("pi", "delta")])


@pytest.fixture(scope="session")
def sample():
    return build_sample()
