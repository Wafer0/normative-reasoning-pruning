import copy
import random

import pytest

from experiments import counterfactual, exhaustive, pruning_sensitivity
from src.consistency import check_consistency, exhaustive_conflicts, opposed, permitted
from src.flatten import flatten_case, flatten_case_base
from src.models import Decision, Rule
from src.opinion import applicable_rules
from src.pruning import (
    admissible, against_outcome, contested, flip_outcomes, intermediates, nonessential, on_path,
    p2_binding, prohibited, pruned_count,
)


@pytest.fixture(scope="module")
def e3(sample):
    return pruning_sensitivity.run(sample, seeds=[0, 1])


@pytest.fixture(scope="module")
def e4(sample):
    return counterfactual.run(sample, seeds=[0, 1])


def decision(case, label):
    return next(d for d in case.opinion.merge if d.label == label)


def all_intermediates(sample):
    return [(c, d) for c in sample.cases for d in intermediates(c)]


# Vacuous decisions


def test_uncontested_decisions_are_never_opposed(sample):
    h = sample.h
    decisions = list(sample.masks)
    uncontested = [d for d in decisions if not contested(d, h)]
    assert uncontested
    for d in uncontested:
        assert not any(opposed(d, e, h) for e in decisions)
        assert sample.masks[d] == 0


def test_contested_intermediates_are_opposed(sample):
    assert all(sample.masks[d] for _, d in all_intermediates(sample) if contested(d, sample.h))


def test_vacuity_needs_empty_premise_exclusion(h):
    d = Decision(frozenset({"f2", "p"}), Rule(frozenset({"p"}), "q"), "q")
    e = Decision(frozenset({"p", "f3"}), Rule(frozenset(), "q_prime"), "q_prime")
    assert not contested(d, h)
    assert opposed(d, e, h)


def test_dropping_uncontested_changes_nothing(sample):
    h = sample.h
    for gammas in sample.gammas.values():
        for g in gammas[:: max(1, len(gammas) // 2000)]:
            decisions = [d for i in g for d in sample.cases[i].opinion.merge]
            assert prohibited(sample.masks[d] for d in decisions if contested(d, h)) == sample.prohibited_p0(g)


# P2 semantics


@pytest.mark.parametrize("variant", ["exists", "all"])
def test_d2_flagged_d1_d3_retained_on_c1(cases, h, variant):
    c1 = cases["c1"]
    assert nonessential(c1, decision(c1, "d2"), h, variant)
    assert not nonessential(c1, decision(c1, "d1"), h, variant)
    assert not nonessential(c1, decision(c1, "d3"), h, variant)


def test_flip_outcomes_on_c1(cases, h):
    c1 = cases["c1"]
    assert flip_outcomes(c1, decision(c1, "d2"), h) == {"pi"}  # with r, no r_prime is left for delta
    assert flip_outcomes(c1, decision(c1, "d1"), h) == {"delta"}  # with p', no reason for q is left
    assert flip_outcomes(c1, decision(c1, "d3"), h) == {"delta"}


def test_variants_differ_when_flip_opens_contrary(cases, h):
    c6 = cases["c6"]
    d19 = decision(c6, "d19")
    assert flip_outcomes(c6, d19, h) == {"pi", "delta"}
    assert nonessential(c6, d19, h, "exists")
    assert not nonessential(c6, d19, h, "all")


def test_dead_flip_retains_decision(sample):
    h = sample.h
    dead = [(c, d) for c, d in all_intermediates(sample) if flip_outcomes(c, d, h) == set()]
    assert dead
    assert not any(nonessential(c, d, h, v) for c, d in dead for v in ("exists", "all"))


def test_all_implies_exists(sample):
    h = sample.h
    assert all(nonessential(c, d, h, "exists") for c, d in all_intermediates(sample) if nonessential(c, d, h, "all"))


def test_no_valid_flip_equals_uncontested(sample):
    h = sample.h
    for c, d in all_intermediates(sample):
        assert (flip_outcomes(c, d, h) is None) == (not contested(d, h))
        assert bool(applicable_rules(h, d.facts, h.contrary(d.outcome))) == contested(d, h)


def test_no_valid_flip_stays_binding(cases, h):
    c2 = cases["c2"]
    assert flip_outcomes(c2, decision(c2, "d6"), h) is None
    assert decision(c2, "d6") in p2_binding(c2, h, "exists")


def test_p2_is_structural_on_figure3(sample):
    h = sample.h
    for c, d in all_intermediates(sample):
        assert nonessential(c, d, h, "exists") == (contested(d, h) and not on_path(c, d, h))
        assert nonessential(c, d, h, "all") == (contested(d, h) and against_outcome(c, d, h))


# Policies leave cases alone


def test_policies_never_change_a_case(cases, h):
    before = copy.deepcopy(cases)
    for c in cases.values():
        for variant in ("exists", "all"):
            p2_binding(c, h, variant)
        for d in intermediates(c):
            flip_outcomes(c, d, h)
    assert cases == before
    assert [c.opinion.final.outcome for c in cases.values()] == [c.outcome for c in before.values()]


def test_final_decisions_always_bind(sample):
    for c in sample.cases:
        assert c.opinion.final in p2_binding(c, sample.h, "exists")
        assert c.opinion.final in p2_binding(c, sample.h, "all")


def test_candidate_keeps_full_opinion(cases, h):
    c1, c6 = cases["c1"], cases["c6"]
    assert nonessential(c6, decision(c6, "d19"), h, "exists")
    assert not admissible([decision(c1, "d2")], c6, h)  # d19 still opposes d2


# Invariants


def test_p1_p2_never_newly_prohibit(e3, e4):
    p2, matched = e4
    assert e3["newly_prohibited"].sum() == 0
    assert p2["newly_prohibited"].sum() == 0
    assert matched["newly_prohibited"].sum() == 0


def test_p1_at_zero_pruning_equals_p0(e3):
    assert (e3[e3["requested_pruning"] == 0]["disagreement"] == 0).all()


def test_p1_at_full_pruning_keeps_finals(e3, sample):
    full = e3[e3["requested_pruning"] == 1]
    assert (full["retained_intermediate"] == 0).all()
    for row in full.itertuples():
        final_only = 0
        for g in sample.gammas[row.gamma_size]:
            blocked = prohibited(sample.masks[sample.cases[i].opinion.final] for i in g)
            final_only += (sample.prohibited_p0(g) & ~blocked & sample.candidates(g)).bit_count()
        assert row.newly_permitted == final_only


def test_p1_at_full_pruning_is_not_p3(sample, cases, h):
    c1 = cases["c1"]
    assert c1.opinion.final.rule.premise == {"q"}
    assert flatten_case(c1, h).opinion.final.rule.premise == {"f1"}
    table = pruning_sensitivity.full_pruning_against_p3(sample)
    assert (table["p1_full_pruning_differs_from_p3"] > 0).all()


def test_p3_is_not_monotonic(sample):
    assert all(row["newly_prohibited"] > 0 for row in exhaustive.compare_p0_p3(sample))


def test_disagreement_monotonic_in_pruning(e3):
    for _, part in e3.groupby(["gamma_size", "seed"]):
        ordered = part.sort_values("requested_pruning")["disagreement"]
        assert ordered.is_monotonic_increasing  # one shuffle per Gamma, so pruned sets nest


def test_seeds_repeat_and_differ(sample, e3):
    again = pruning_sensitivity.run(sample, seeds=[0, 1])
    assert again.equals(e3)
    by_seed = e3[(e3["requested_pruning"] == 0.25) & (e3["gamma_size"] == 1)]["disagreement"]
    assert by_seed.nunique() == 2


def test_matched_controls_keep_what_p2_keeps(e4):
    p2, matched = e4
    for row in matched.itertuples():
        target = p2[(p2["policy"] == row.matched_to) & (p2["gamma_size"] == row.gamma_size)].iloc[0]
        assert row.retained_intermediate == target["retained_intermediate"]
        if row.pool == "contested":
            assert row.retained_contested == target["retained_contested"]


def test_policies_share_pairs(sample, e3, e4):
    p2, matched = e4
    expected = {size: sum(sample.candidates(g).bit_count() for g in gammas) for size, gammas in sample.gammas.items()}
    p3 = {row["gamma_size"]: row["pairs"] for row in exhaustive.compare_p0_p3(sample)}
    assert p3 == expected
    for table in (e3, p2, matched):
        assert {size: set(part["pairs"]) for size, part in table.groupby("gamma_size")} == {k: {v} for k, v in expected.items()}


def test_pruned_count_rounds_half_up():
    assert [pruned_count(0.25, n) for n in (0, 1, 2, 3, 4)] == [0, 0, 1, 1, 1]
    assert pruned_count(0.5, 3) == 2 and pruned_count(1.0, 3) == 3 and pruned_count(0.0, 3) == 0


def test_admissibility_matches_enumeration(sample):
    """The bitset path against Def 6-9 by enumeration, with no use of `opposed`."""
    h, flat_h, rng = sample.h, sample.flat_h, random.Random(0)
    seen = set()
    for size in (1, 2, 3):
        for _ in range(150):
            g = rng.choice(sample.gammas[size])
            j = rng.choice([j for j in range(len(sample.cases)) if j not in g])
            candidate = sample.cases[j]
            full = [d for i in g for d in sample.cases[i].opinion.merge]
            pool = [d for i in g for d in intermediates(sample.cases[i])]
            finals = [sample.cases[i].opinion.final for i in g]
            bindings = {
                "P0": full,
                "P1": finals + rng.sample(pool, len(pool) // 2),
                "P2-exists": [d for i in g for d in p2_binding(sample.cases[i], h, "exists")],
                "P2-all": [d for i in g for d in p2_binding(sample.cases[i], h, "all")],
            }
            for name, binding in bindings.items():
                expected = not exhaustive_conflicts([*binding, *candidate.opinion.merge], h)
                assert admissible(binding, candidate, h) == expected, name
                assert (not prohibited(sample.masks[d] for d in binding) >> j & 1) == expected, name
                seen.add(expected)
            flat = [sample.flat[i].opinion.final for i in g]
            expected = not exhaustive_conflicts([*flat, sample.flat[j].opinion.final], flat_h)
            assert (not sample.prohibited_p3(g) >> j & 1) == expected
    assert seen == {True, False}


# Case study


@pytest.mark.parametrize("variant", ["exists", "all"])
def test_observation1_survives_pruning(cases, h, flat_h, variant):
    """Final decisions always bind and pruning only permits, so both parts hold under P1 and P2."""
    c1, c2, c6, c7 = (cases[label] for label in ("c1", "c2", "c6", "c7"))
    for binding in (p2_binding(c1, h, variant), [c1.opinion.final]):
        assert not admissible(binding, c2, h)  # d4 and d8 are both final
    assert permitted(flatten_case_base([c1], h), flatten_case(c2, h), flat_h)
    for binding in (p2_binding(c6, h, variant), [c6.opinion.final]):
        assert admissible(binding, c7, h)
    assert not permitted(flatten_case_base([c6], h), flatten_case(c7, h), flat_h)


def test_c6_against_c1_changes_when_d2_stops_binding(sample, cases, h):
    c1, c6 = cases["c1"], cases["c6"]
    assert not permitted([c1], c6, h)
    (witness,) = check_consistency([c1, c6], h)["conflicts"]
    assert witness["concern"] == "r/r_prime"
    assert [p["decision"] for p in witness["priorities"]] == ["d2", "d19"]
    assert admissible(p2_binding(c1, h, "exists"), c6, h)
    assert admissible(p2_binding(c1, h, "all"), c6, h)
    assert permitted(flatten_case_base([c1], h), flatten_case(c6, h), sample.flat_h)


def test_case_study_not_symmetric(cases, h):
    c1, c6 = cases["c1"], cases["c6"]
    assert admissible(p2_binding(c6, h, "exists"), c1, h)
    assert not admissible(p2_binding(c6, h, "all"), c1, h)


def test_matched_p1_permits_c6_only_by_dropping_d2(sample):
    example = counterfactual.case_study(sample)["p1_against_p2"]
    assert example["p2_drops"] == {"P2-exists": ["d2"], "P2-all": ["d2"]}
    draws = {row["dropped"][0]: row for row in example["matched_p1"]}
    assert len(example["matched_p1"]) == 3 and set(draws) == {"d1", "d2", "d3"}
    assert [label for label, row in draws.items() if row["permitted"]] == ["d2"]
    assert all(bool(row["witness"]) != row["permitted"] for row in draws.values())


def test_conflict_sources_cover_prohibited_pairs(sample):
    table, examples = counterfactual.conflict_sources(sample)
    prohibited_pairs = sum((sample.prohibited_p0(g) & sample.candidates(g)).bit_count() for g in sample.gammas[1])
    assert table["pairs"].sum() == prohibited_pairs
    assert len(examples) == len(table)
