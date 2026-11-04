import pytest

from src.flatten import flatten_case, flatten_case_base, flatten_hierarchy, flatten_opinion, project
from src.hierarchy import Hierarchy
from src.opinion import build_opinion

FLAT_PREMISES = {"c1": {"f1"}, "c2": {"f6"}, "c6": {"f1"}, "c7": {"f5"}}


def test_flattened_figure3_p8(flat_h):
    assert flat_h.links == {
        ("f1", "pi"), ("f2", "pi"), ("f3", "delta"), ("f4", "pi"), ("f5", "delta"), ("f6", "delta"),
    }
    assert flat_h.is_standard


def test_flatten_hierarchy_idempotent(flat_h):
    assert flatten_hierarchy(flat_h).links == flat_h.links


@pytest.mark.parametrize("label, premise", FLAT_PREMISES.items())
def test_flat_premises_match_the_paper(cases, h, label, premise):
    assert flatten_case(cases[label], h).opinion.final.rule.premise == premise


@pytest.mark.parametrize("label", FLAT_PREMISES)
def test_flat_case_keeps_facts_and_outcome(cases, h, label):
    c = cases[label]
    flat = flatten_case(c, h)
    assert (flat.facts, flat.outcome) == (c.facts, c.outcome)
    assert len(flat.opinion.resolutions) == 1
    assert flat.opinion.final.facts == c.facts


@pytest.mark.parametrize("label", FLAT_PREMISES)
def test_flat_opinion_is_valid_def5(cases, h, flat_h, label):
    flat = flatten_case(cases[label], h)
    rebuilt = build_opinion(flat_h, flat.facts, [{"d": flat.opinion.final.rule}])
    assert rebuilt == flat.opinion


def test_flatten_leaves_original_case(cases, h):
    c1 = cases["c1"]
    before = c1.opinion
    flatten_case(c1, h)
    assert cases["c1"].opinion is before and len(before.merge) == 4


def test_flatten_case_base(cases, h):
    assert flatten_case_base([cases["c1"]], h) == [flatten_case(cases["c1"], h)]
    assert flatten_opinion(cases["c1"], h) == flatten_case(cases["c1"], h).opinion


def test_projection_takes_every_favoring_fact(h):
    assert project({"q"}, {"f1", "f2", "f5"}, h) == {"f1", "f2"}


def test_projection_on_unpublished_situations(h):
    assert project({"q_prime"}, {"f1", "f3"}, h) == {"f3"}
    assert project({"r_prime", "q"}, {"f2", "f4", "f6"}, h) == {"f2", "f6"}
    assert project({"pi"}, {"f1", "f3", "f4"}, h) == {"f1", "f4"}


def test_projection_ignores_unfavoring_facts(h):
    assert project({"q"}, {"f3", "f4"}, h) == frozenset()


def test_projection_uses_original_facts(cases, h):
    c1 = cases["c1"]
    final = c1.opinion.final
    assert project(final.rule.premise, c1.facts, h) == {"f1"}
    assert project(final.rule.premise, final.facts, h) == {"f1", "p"}


def test_projection_follows_given_hierarchy():
    h = Hierarchy([("a", "s"), ("b", "s2"), ("s", "pi")], [("s", "s2"), ("pi", "delta")])
    assert project({"s"}, {"a", "b"}, h) == {"a"}
    assert flatten_hierarchy(h).links == {("a", "pi"), ("b", "delta")}


def test_def12_base_level_reason_gives_empty_set(cases, h, flat_h):
    flat = flatten_case(cases["c1"], h)
    assert flat.opinion.final.rule.premise == {"f1"}
    assert project(flat.opinion.final.rule.premise, flat.facts, flat_h) == frozenset()


def test_flatten_flat_case_idempotent(cases, h, flat_h):
    flat = flatten_case(cases["c1"], h)
    assert flatten_case(flat, flat_h) == flat
    assert flatten_case_base([flat], flat_h) == [flat]
