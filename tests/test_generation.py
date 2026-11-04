import pytest

from src.consistency import consistent, permitted
from src.flatten import flatten_case_base
from src.generation import CONFIG, base_subsets, build_sample, export_sample, load_sample, valid_cases
from src.opinion import build_opinion, selections


def index_of(sample, case):
    return next(i for i, c in enumerate(sample.cases) if c.facts == case.facts and c.opinion == case.opinion)


def test_64_base_subsets(h):
    assert len(base_subsets(h)) == 64 == len(set(base_subsets(h)))


def test_situations_without_a_case(h):
    # f3 and f4 alone never reach the issue, since r and q_prime have no link to it.
    _, stages = valid_cases(h)
    assert stages["situations_without_a_case"] == [[], ["f3"], ["f4"], ["f3", "f4"]]
    assert stages["situations_with_a_case"] == 60


def test_funnel_adds_up(sample):
    s = sample.stages
    assert s["opinions"] - s["opinions_without_top_level_outcome"] == s["cases"] == len(sample.cases)
    for row in s["gamma_sizes"].values():
        assert row["gammas_consistent_p0"] - row["gammas_excluded_flat_inconsistent"] == row["gammas_evaluated"]
        assert row["pairs_consistent_p0"] - row["pairs_excluded"] == row["pairs_evaluated"]


def test_cases_are_distinct_and_valid(sample):
    h = sample.h
    assert len(set(sample.cases)) == len(sample.cases)
    for c in sample.cases:
        assert build_opinion(h, c.facts, selections(c.opinion)) == c.opinion
        assert c.outcome in h.issue and all(d.rule.premise for d in c.opinion.merge)


def test_flat_cases_are_valid(sample):
    for c in sample.flat:
        assert build_opinion(sample.flat_h, c.facts, selections(c.opinion)) == c.opinion
        assert c.opinion.final.rule.premise


def test_published_cases_in_sample(sample, cases):
    assert all(index_of(sample, c) >= 0 for c in cases.values())


@pytest.mark.parametrize("size", [1, 2, 3, 5])
def test_evaluated_gammas_consistent_in_both_settings(sample, size):
    assert len({*sample.gammas[size]}) == len(sample.gammas[size])
    for g in sample.gammas[size][:: max(1, len(sample.gammas[size]) // 300)]:
        chosen = [sample.cases[i] for i in g]
        assert consistent(chosen, sample.h)
        assert consistent(flatten_case_base(chosen, sample.h), sample.flat_h)


@pytest.mark.parametrize("size", [2, 3, 5])
def test_excluded_gammas_break_def10_when_flat(sample, size):
    assert sample.excluded[size]
    for g in sample.excluded[size][:: max(1, len(sample.excluded[size]) // 100)]:
        chosen = [sample.cases[i] for i in g]
        assert consistent(chosen, sample.h)
        with pytest.raises(ValueError, match="Def 10"):
            permitted(flatten_case_base(chosen, sample.h), sample.flat[0], sample.flat_h)


def test_c6_c7_excluded_and_c1_c2_not_a_gamma(sample, cases):
    c6, c7 = sorted((index_of(sample, cases["c6"]), index_of(sample, cases["c7"])))
    c1, c2 = sorted((index_of(sample, cases["c1"]), index_of(sample, cases["c2"])))
    assert (c6, c7) in sample.excluded[2] and (c6, c7) not in sample.gammas[2]
    assert (c1, c2) not in sample.excluded[2] and (c1, c2) not in sample.gammas[2]  # inconsistent under P0


def test_masks_agree_with_permitted(sample):
    for size, step in ((1, 37), (2, 997), (3, 211)):
        for g in sample.gammas[size][::step]:
            background = [sample.cases[i] for i in g]
            flat_background = [sample.flat[i] for i in g]
            for j in range(0, len(sample.cases), 23):
                if j not in g:
                    assert permitted(background, sample.cases[j], sample.h) == (not sample.prohibited_p0(g) >> j & 1)
                    assert permitted(flat_background, sample.flat[j], sample.flat_h) == (not sample.prohibited_p3(g) >> j & 1)


def test_candidates_exclude_gamma(sample):
    g = sample.gammas[2][0]
    assert sample.candidates(g).bit_count() == len(sample.cases) - 2
    assert not any(sample.candidates(g) >> i & 1 for i in g)


def test_sampling_repeatable_and_seed_dependent(sample):
    assert build_sample().gammas == sample.gammas
    other = build_sample({**CONFIG, "sample_seed": 1})
    assert other.gammas[1] == sample.gammas[1] and other.gammas[3] != sample.gammas[3]


def test_export_round_trip(sample, tmp_path):
    path = tmp_path / "sample.json"
    export_sample(sample, path)
    loaded = load_sample(path)
    assert (loaded.cases, loaded.gammas, loaded.excluded) == (sample.cases, sample.gammas, sample.excluded)
    assert [c.label for c in loaded.cases] == [c.label for c in sample.cases]
    assert loaded.stages == sample.stages
