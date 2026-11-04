import pytest

from src.models import Case, Decision, Rule
from src.opinion import build_opinion, completions, enumerate_opinions, fact_situations, reaches_issue, selections


def R(*premise, to):
    return Rule(frozenset(premise), to)


X1 = {"f1", "f3", "f4", "f5"}
X2 = {"f2", "f6"}
X6 = {"f1", "f4", "f5"}
X7 = {"f1", "f5"}

# Hand-copied from the paper: (X, level 1 outcomes, level 2 outcomes, level 3 outcomes).
PUBLISHED = {
    "c1": (X1, {"p", "r_prime"}, {"q"}, {"pi"}),
    "c2": (X2, {"p", "r_prime"}, {"q"}, {"delta"}),
    "c6": (X6, {"p", "r"}, {"q"}, {"pi"}),
    "c7": (X7, {"p", "r_prime"}, {"q"}, {"delta"}),
}

RULES = {
    "c1": {"d1": R("f1", to="p"), "d2": R("f5", to="r_prime"), "d3": R("p", to="q"), "d4": R("q", to="pi")},
    "c2": {"d5": R("f2", to="p"), "d6": R("f6", to="r_prime"), "d7": R("p", to="q"), "d8": R("r_prime", to="delta")},
    "c6": {"d18": R("f1", to="p"), "d19": R("f4", to="r"), "d20": R("p", to="q"), "d21": R("q", to="pi")},
    "c7": {"d22": R("f1", to="p"), "d23": R("f5", to="r_prime"), "d24": R("p", to="q"), "d25": R("r_prime", to="delta")},
}


@pytest.mark.parametrize("label", PUBLISHED)
def test_enriched_situations(cases, label):
    x, level1, level2, level3 = PUBLISHED[label]
    expected = [x, x | level1, x | level1 | level2, x | level1 | level2 | level3]
    assert fact_situations(cases[label]) == expected
    for resolve, y in zip(cases[label].opinion.resolutions, expected):
        assert all(d.facts == y for d in resolve)


@pytest.mark.parametrize("label", PUBLISHED)
def test_outcomes_per_level(cases, label):
    _, *levels = PUBLISHED[label]
    assert [{d.outcome for d in r} for r in cases[label].opinion.resolutions] == levels


@pytest.mark.parametrize("label", RULES)
def test_merge_matches_published_rules(cases, label):
    assert {d.label: d.rule for d in cases[label].opinion.merge} == RULES[label]


def test_supported_outcomes(cases):
    assert {k: c.outcome for k, c in cases.items()} == {"c1": "pi", "c2": "delta", "c6": "pi", "c7": "delta"}


def test_original_facts_differ_from_enriched(cases):
    c1 = cases["c1"]
    assert c1.facts == X1
    assert c1.opinion.final.facts == X1 | {"p", "r_prime", "q"}


def test_rule_needs_its_premise():
    with pytest.raises(ValueError, match="not applicable"):
        Decision(frozenset({"f2"}), R("f1", to="p"), "p")


def test_d23_as_printed_rejected():
    with pytest.raises(ValueError, match="does not conclude"):
        Decision(frozenset(X7), R("f5", to="r_prime"), "r")


def good_levels():
    return [{"d1": R("f1", to="p"), "d2": R("f5", to="r_prime")}, {"d3": R("p", to="q")}, {"d4": R("q", to="pi")}]


def test_good_levels_build(h):
    assert build_opinion(h, X1, good_levels()).final.outcome == "pi"


def test_incomplete_resolution_rejected(h):
    levels = good_levels()
    del levels[0]["d2"]
    with pytest.raises(ValueError, match="level 1"):
        build_opinion(h, X1, levels)


def test_concern_resolved_twice_rejected(h):
    levels = good_levels()
    levels[0]["extra"] = R("f3", to="p_prime")
    with pytest.raises(ValueError, match="level 1"):
        build_opinion(h, X1, levels)


def test_concern_resolved_too_early_rejected(h):
    # f3 raises q/q' in X1, but degree 2 concerns wait for level 2.
    levels = good_levels()
    levels[0]["extra"] = R("f3", to="q_prime")
    with pytest.raises(ValueError, match="level 1"):
        build_opinion(h, X1, levels)


def test_premise_must_be_a_reason(h):
    levels = good_levels()
    levels[1] = {"d3": R("f1", to="q")}
    with pytest.raises(ValueError, match="not a reason"):
        build_opinion(h, X1, levels)


def test_rule_cannot_conclude_base_factor(h):
    levels = good_levels()
    levels[0]["d1"] = R(to="f1")
    with pytest.raises(ValueError, match="not a reason"):
        build_opinion(h, X1, levels)


def test_wrong_level_count_rejected(h):
    with pytest.raises(ValueError, match="3 levels"):
        build_opinion(h, X1, good_levels()[:2])


def test_facts_must_be_base_level(h):
    with pytest.raises(ValueError, match="base-level"):
        build_opinion(h, {"p"}, good_levels())


def test_case_outcome_must_match_opinion(h):
    with pytest.raises(ValueError, match="supports pi"):
        Case(frozenset(X1), build_opinion(h, X1, good_levels()), "delta")


@pytest.mark.parametrize(
    "x, levels",
    [
        ({"f4"}, [{"d": R("f4", to="r")}, {}, {}]),
        ({"f3"}, [{"d": R("f3", to="p_prime")}, {"e": R("f3", to="q_prime")}, {}]),
    ],
)
def test_def5_can_leave_issue_unresolved(h, x, levels):
    """Figure 3 has no link from r or q' to the issue, despite the claim on p.5."""
    opinion = build_opinion(h, x, levels)
    assert opinion.resolutions[-1] == frozenset()
    with pytest.raises(ValueError, match="no outcome"):
        Case(frozenset(x), opinion, "pi")


def test_enumerator_finds_published_opinions(cases, h):
    for c in cases.values():
        assert c.opinion in enumerate_opinions(h, c.facts)


def test_enumerator_count_on_x1(h):
    """p, r': q reaches pi or delta, q' only delta. p, r: q reaches pi, q' nothing. p', r': three
    premises for q', each reaching delta. p', r: three premises for q', none reaching anything."""
    opinions = enumerate_opinions(h, {"f1", "f3", "f4", "f5"})
    assert len(opinions) == 3 + 2 + 3 + 3
    assert sum(reaches_issue(o) for o in opinions) == 3 + 1 + 3 + 0


def test_enumerator_skips_empty_premise(h):
    opinions = enumerate_opinions(h, {"f1", "f2", "f5"})
    premises = {d.rule.premise for o in opinions for d in o.resolutions[0] if d.outcome == "p"}
    assert premises == {frozenset({"f1"}), frozenset({"f2"}), frozenset({"f1", "f2"})}
    assert all(d.rule.premise for o in opinions for d in o.merge)


def test_enumerator_on_empty_situation(h):
    (o,) = enumerate_opinions(h, set())
    assert not o.merge and not reaches_issue(o)


def test_completions_keep_fixed_levels(cases, h):
    c1 = cases["c1"]
    prefix = selections(c1.opinion)[:2]
    outcomes = {o.final.outcome for o in completions(h, c1.facts, prefix)}
    assert all(o.resolutions[:2] == c1.opinion.resolutions[:2] for o in completions(h, c1.facts, prefix))
    assert outcomes == {"pi", "delta"}  # Y_2 holds both q and r_prime


def test_selections_rebuild_opinion(cases, h):
    for c in cases.values():
        assert build_opinion(h, c.facts, selections(c.opinion)) == c.opinion
