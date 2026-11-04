from itertools import chain, combinations

import pytest

from src.consistency import check_consistency, consistent, exhaustive_conflicts, opposed, permitted
from src.flatten import flatten_case_base
from src.hierarchy import Hierarchy
from src.models import Case, Decision, Rule
from src.opinion import build_opinion
from src.priority import reasons_for


def R(*premise, to):
    return Rule(frozenset(premise), to)


def case(h, label, x, outcome, *levels):
    return Case(frozenset(x), build_opinion(h, x, list(levels)), outcome, label)


# Same reasons bear on two concerns, with the single issue above them.
TWO_CONCERNS = Hierarchy(
    [("a", "s"), ("b", "s2"), ("a", "t"), ("b", "t2"), ("s", "pi"), ("t2", "delta")],
    [("s", "s2"), ("t", "t2"), ("pi", "delta")],
)
SMALL_STANDARD = Hierarchy([("a", "pi"), ("b", "pi"), ("c", "delta"), ("d", "delta")], [("pi", "delta")])


def subsets(factors):
    factors = sorted(factors)
    return [frozenset(c) for n in range(len(factors) + 1) for c in combinations(factors, n)]


def all_decisions(h, concern):
    return [
        Decision(facts, Rule(premise, side), side)
        for facts in subsets(h.bearing(concern))
        for side in concern
        for premise in reasons_for(h, side)
        if premise <= facts
    ]


def test_singletons_are_consistent(cases, h):
    assert all(consistent([c], h) for c in cases.values())


def test_conflict_result_shape(cases, h):
    result = check_consistency([cases["c1"], cases["c2"]], h)
    assert result["is_consistent"] is False
    (conflict,) = result["conflicts"]
    assert conflict["concern"] == "pi/delta"
    assert conflict["reasons"] == {"pi": ["q"], "delta": ["r_prime"]}
    assert [(p["case"], p["decision"]) for p in conflict["priorities"]] == [("c1", "d4"), ("c2", "d8")]
    assert check_consistency([cases["c1"]], h) == {"is_consistent": True, "conflicts": []}


def test_opposite_outcomes_can_be_consistent(cases, h):
    assert cases["c2"].outcome != cases["c6"].outcome
    assert consistent([cases["c2"], cases["c6"]], h)


def test_same_outcome_can_conflict_on_intermediate_concern(cases, h):
    assert cases["c1"].outcome == cases["c6"].outcome
    result = check_consistency([cases["c1"], cases["c6"]], h)
    assert [c["concern"] for c in result["conflicts"]] == ["r/r_prime"]


def test_same_outcome_decisions_never_conflict():
    d = Decision(frozenset({"a", "c"}), R("a", to="pi"), "pi")
    e = Decision(frozenset({"a", "c"}), R("a", to="pi"), "pi")
    assert not opposed(d, e, SMALL_STANDARD)


def test_opposed_needs_both_premises():
    d = Decision(frozenset({"a", "c"}), R("a", to="pi"), "pi")
    assert opposed(d, Decision(frozenset({"a", "c"}), R("c", to="delta"), "delta"), SMALL_STANDARD)
    assert not opposed(d, Decision(frozenset({"c"}), R("c", to="delta"), "delta"), SMALL_STANDARD)
    assert not opposed(d, Decision(frozenset({"a", "d"}), R("d", to="delta"), "delta"), SMALL_STANDARD)


def test_priorities_are_concern_specific():
    h = TWO_CONCERNS
    d = Decision(frozenset({"a", "b"}), R("a", to="s"), "s")
    e = Decision(frozenset({"a", "b"}), R("b", to="t2"), "t2")
    assert not opposed(d, e, h)
    assert not exhaustive_conflicts([d, e], h)
    single = case(h, "c", {"a", "b"}, "pi", {"d": d.rule, "e": e.rule}, {"f": R("s", to="pi")})
    assert consistent([single], h)


FIGURE_4 = Hierarchy(
    [
        ("f1", "f19"), ("f20", "f19'"), ("f21", "f19'"), ("f11", "f3"), ("f10", "f3'"), ("f22", "f3'"),
        ("f19", "pi"), ("f3'", "delta"),
    ],
    [("f19", "f19'"), ("f3", "f3'"), ("pi", "delta")],
)


@pytest.fixture(scope="module")
def domicile():
    h = FIGURE_4
    return {
        "c3": case(h, "c3", {"f1", "f20", "f11", "f10"}, "pi",
                   {"d9": R("f1", to="f19"), "d10": R("f10", to="f3'")}, {"d11": R("f19", to="pi")}),
        "c4": case(h, "c4", {"f1", "f20", "f11", "f10", "f22"}, "delta",
                   {"d12": R("f1", to="f19"), "d13": R("f10", "f22", to="f3'")}, {"d14": R("f3'", to="delta")}),
        "c5": case(h, "c5", {"f1", "f20", "f21", "f11", "f10"}, "delta",
                   {"d15": R("f20", "f21", to="f19'"), "d16": R("f10", to="f3'")}, {"d17": R("f3'", to="delta")}),
    }


def test_figure4_gamma4_inconsistent_p7(domicile):
    assert not consistent([domicile["c3"], domicile["c4"]], FIGURE_4)
    assert not permitted([domicile["c3"]], domicile["c4"], FIGURE_4)


def test_figure4_gamma5_consistent_p8(domicile):
    assert consistent([domicile["c3"], domicile["c5"]], FIGURE_4)
    assert permitted([domicile["c3"]], domicile["c5"], FIGURE_4)


def test_standard_setting_aies_examples():
    """AIES 2022 pp.174-175."""
    h = Hierarchy(
        [("p1", "pi"), ("p2", "pi"), ("p3", "pi"), ("d1", "delta"), ("d2", "delta"), ("d3", "delta")],
        [("pi", "delta")],
    )
    x1, x2 = {"p1", "p2", "d1", "d2"}, {"p1", "p2", "d1", "d2", "d3"}
    c1 = case(h, "c1", x1, "pi", {"a": R("p1", to="pi")})
    c2 = case(h, "c2", x2, "delta", {"b": R("d1", "d2", to="delta")})
    c3 = case(h, "c3", x2, "delta", {"c": R("d1", "d3", to="delta")})
    assert not consistent([c1, c2], h)
    assert consistent([c1, c3], h)


def test_permission_needs_consistent_background(cases, h):
    with pytest.raises(ValueError, match="Def 10"):
        permitted([cases["c1"], cases["c2"]], cases["c6"], h)


@pytest.mark.parametrize(
    "hierarchy, concerns",
    [
        (Hierarchy([("a", "pi"), ("b", "delta")], [("pi", "delta")]), [("pi", "delta")]),
        (SMALL_STANDARD, [("pi", "delta")]),
        (TWO_CONCERNS, [("s", "s2"), ("t", "t2"), ("pi", "delta")]),
    ],
)
def test_opposed_matches_enumeration(hierarchy, concerns):
    for concern in concerns:
        for d, e in combinations(all_decisions(hierarchy, concern), 2):
            assert opposed(d, e, hierarchy) == bool(exhaustive_conflicts([d, e], hierarchy)), (d, e)


def test_opposed_matches_enumeration_on_figure3(h):
    checked = conflicting = 0
    for concern in h.concerns:
        for d, e in combinations(all_decisions(h, concern), 2):
            expected = bool(exhaustive_conflicts([d, e], h))
            assert opposed(d, e, h) == expected, (d, e)
            checked += 1
            conflicting += expected
    assert checked > 500 and conflicting > 50  # the sweep exercises both answers


def test_enumeration_with_empty_premises():
    d = Decision(frozenset(), R(to="pi"), "pi")
    e = Decision(frozenset(), R(to="delta"), "delta")
    assert not exhaustive_conflicts([d], SMALL_STANDARD)
    assert opposed(d, e, SMALL_STANDARD) and exhaustive_conflicts([d, e], SMALL_STANDARD)


def test_checker_matches_enumeration_on_published_cases(cases, h, flat_h):
    bases = chain.from_iterable(combinations(cases.values(), n) for n in range(1, 5))
    seen = set()
    for base in bases:
        for chosen, context in ((list(base), h), (flatten_case_base(base, h), flat_h)):
            decisions = [d for c in chosen for d in c.opinion.merge]
            exhaustive = exhaustive_conflicts(decisions, context)
            result = check_consistency(chosen, context)
            assert result["is_consistent"] == (not exhaustive)
            seen.add(result["is_consistent"])
            for conflict in result["conflicts"]:
                concern = tuple(conflict["concern"].split("/"))
                reasons = conflict["reasons"]
                assert (concern, frozenset(reasons[concern[1]]), frozenset(reasons[concern[0]])) in exhaustive
    assert seen == {True, False}
