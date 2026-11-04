from src.models import Decision, Rule
from src.priority import Priority, case_base_priorities, case_priorities, decision_priorities, reasons_for

ISSUE = ("pi", "delta")


def fs(*factors):
    return frozenset(factors)


def decision(cases, case, label):
    return next(d for d in cases[case].opinion.merge if d.label == label)


def test_reasons_are_subsets_of_direct_factors(h):
    assert set(reasons_for(h, "r_prime")) == {fs(), fs("f5"), fs("f6"), fs("f5", "f6")}


def test_d4_d8_priorities_p7(cases, h):
    assert decision_priorities(decision(cases, "c1", "d4"), h) == {
        Priority(fs("r_prime"), fs("q"), "pi"),
        Priority(fs(), fs("q"), "pi"),
    }
    assert decision_priorities(decision(cases, "c2", "d8"), h) == {
        Priority(fs("q"), fs("r_prime"), "delta"),
        Priority(fs(), fs("r_prime"), "delta"),
    }


def test_priorities_lift_to_cases_p7(cases, h):
    forward = Priority(fs("r_prime"), fs("q"), "pi")
    backward = Priority(fs("q"), fs("r_prime"), "delta")
    assert forward in case_priorities(cases["c1"], h)[ISSUE]
    assert backward in case_priorities(cases["c2"], h)[ISSUE]
    assert {forward, backward} <= case_base_priorities([cases["c1"], cases["c2"]], h)[ISSUE]


def test_d2_ranks_f5_over_f4_p10(cases, h):
    relation = case_priorities(cases["c1"], h)[("r", "r_prime")]
    assert Priority(fs("f4"), fs("f5"), "r_prime") in relation


def test_stronger_reason_need_not_hold(cases, h):
    """Def 6 only asks Premise(r) to sit inside V. AIES 2022 p.174 gives the same reading."""
    d2 = decision(cases, "c1", "d2")
    assert "f6" not in d2.facts
    assert Priority(fs("f4"), fs("f5", "f6"), "r_prime") in decision_priorities(d2, h)


def test_stronger_reason_contains_premise(cases, h):
    assert Priority(fs("f4"), fs("f6"), "r_prime") not in decision_priorities(decision(cases, "c1", "d2"), h)


def test_weaker_reason_must_hold(h):
    d = Decision(fs("f5"), Rule(fs("f5"), "r_prime"), "r_prime")
    assert Priority(fs("f4"), fs("f5"), "r_prime") not in decision_priorities(d, h)


def test_decision_facts_are_enriched(cases, h):
    assert "r_prime" not in cases["c1"].facts
    assert Priority(fs("r_prime"), fs("q"), "pi") in decision_priorities(decision(cases, "c1", "d4"), h)


def test_one_relation_per_concern(cases, h):
    relation = case_priorities(cases["c1"], h)
    assert set(relation) == {("p", "p_prime"), ("q", "q_prime"), ("r", "r_prime"), ISSUE}
    assert Priority(fs("f3"), fs("f1"), "p") in relation[("p", "p_prime")]
    assert Priority(fs("f3"), fs("f1"), "p") not in relation[ISSUE]


def test_f3_q_prime_link_adds_a_priority(cases, h, earlier_h):
    d3 = decision(cases, "c1", "d3")
    assert Priority(fs("f3"), fs("p"), "q") in decision_priorities(d3, h)
    assert Priority(fs("f3"), fs("p"), "q") not in decision_priorities(d3, earlier_h)
