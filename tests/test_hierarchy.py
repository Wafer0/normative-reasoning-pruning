from graphlib import TopologicalSorter

import pytest

from src.hierarchy import Hierarchy, HierarchyError

P, Q, R, ISSUE = ("p", "p_prime"), ("q", "q_prime"), ("r", "r_prime"), ("pi", "delta")
X1 = {"f1", "f3", "f4", "f5"}

FIGURE_2 = Hierarchy(
    [
        ("f6", "f102"), ("f122", "f102"), ("f1", "f122'"), ("f15", "f106'"), ("f16", "f108"),
        ("f106", "f105"), ("f108", "f105"), ("f102", "f101"), ("f105", "f101'"),
    ],
    [(f"f{n}", f"f{n}'") for n in (101, 102, 105, 106, 108, 122)],
)


def test_figure3_structure(h):
    assert h.base == {"f1", "f2", "f3", "f4", "f5", "f6"}
    assert set(h.concerns) == {P, Q, R, ISSUE}
    assert h.issue == ISSUE
    assert not h.is_standard


def test_figure3_direct_favoring(h):
    assert h.direct("q_prime") == {"p_prime", "f3"}
    assert h.direct("pi") == {"q"}
    assert h.direct("delta") == {"r_prime"}
    assert h.bearing(ISSUE) == {"q", "r_prime"}


def test_figure3_degrees(h):
    assert [h.degree(f) for f in ("f1", "p", "p_prime", "r", "r_prime", "q", "q_prime", "pi", "delta")] == [
        0, 1, 1, 1, 1, 2, 2, 3, 3,
    ]


def test_concerns_raised_by_x1_p4(h):
    assert h.concerns_raised(X1) == {P, Q, R}
    assert h.concerns_of_degree(1) == {P, R}
    assert h.concerns_raised(X1, 1) == {P, R}


def test_earlier_links_contradict_concerns_p4(earlier_h):
    assert earlier_h.concerns_raised(X1) == {P, R}


def test_favor_on_figure2_p3():
    assert FIGURE_2.favor("f101") == {"f102", "f105'", "f122", "f106'", "f108'", "f6", "f15"}
    assert FIGURE_2.favor("f101'") == {"f102'", "f105", "f122'", "f106", "f108", "f1", "f16"}
    assert FIGURE_2.direct("f101") == {"f102"}
    assert FIGURE_2.bearing(("f101", "f101'")) == {"f102", "f105"}


def test_figure2_counts_p3():
    assert FIGURE_2.base == {"f6", "f1", "f15", "f16"}
    assert FIGURE_2.issue == ("f101", "f101'")
    assert len(FIGURE_2.concerns) == 6


def test_favor_on_figure3_uses_clause_3(h):
    assert h.favor("pi") == {"q", "p", "f1", "f2", "r", "f4"}
    assert h.favor("delta") == {"r_prime", "f5", "f6", "q_prime", "p_prime", "f3"}


def test_directed_cycle_rejected():
    with pytest.raises(HierarchyError, match="Def 1"):
        Hierarchy([("a", "s"), ("s", "t"), ("t", "s"), ("t", "pi")], [("s", "s2"), ("t", "t2"), ISSUE])


def test_generalized_cycle_rejected():
    links = [("a", "s"), ("s", "t"), ("t2", "s2"), ("t", "pi")]
    graph = {}
    for tail, head in links:
        graph.setdefault(head, set()).add(tail)
    assert list(TopologicalSorter(graph).static_order())  # an ordinary cycle check would pass this
    with pytest.raises(HierarchyError, match="Def 1"):
        Hierarchy(links, [("s", "s2"), ("t", "t2"), ISSUE])


def test_link_between_contraries_is_a_cycle():
    with pytest.raises(HierarchyError, match="Def 1"):
        Hierarchy([("a", "s"), ("s", "s2"), ("s", "pi")], [("s", "s2"), ISSUE])


@pytest.mark.parametrize(
    "links, contraries",
    [
        ([("a", "pi"), ("a", "delta")], [ISSUE]),  # directly
        ([("a", "s"), ("s", "pi"), ("a", "delta")], [("s", "s2"), ISSUE]),  # through clause 2
        ([("a", "s2"), ("s", "pi"), ("a", "pi")], [("s", "s2"), ISSUE]),  # only through clause 3
    ],
)
def test_non_uniform_rejected(links, contraries):
    with pytest.raises(HierarchyError, match="Def 3"):
        Hierarchy(links, contraries)


def test_abstract_factor_needs_a_contrary():
    with pytest.raises(HierarchyError, match="need contraries"):
        Hierarchy([("a", "s"), ("s", "pi")], [ISSUE])


def test_base_level_factor_cannot_have_a_contrary():
    with pytest.raises(HierarchyError, match="cannot have contraries"):
        Hierarchy([("a", "pi")], [ISSUE, ("a", "a2")])


def test_factor_in_two_contrary_pairs_rejected():
    with pytest.raises(HierarchyError, match="bad contrary pair"):
        Hierarchy([("a", "s"), ("s", "pi")], [("s", "s2"), ("s2", "s3"), ISSUE])


def test_two_top_level_concerns_rejected():
    with pytest.raises(HierarchyError, match="single-issue"):
        Hierarchy([("a", "pi"), ("b", "s")], [ISSUE, ("s", "s2")])
