"""Case base consistency (Definition 9) and permitted opinions (Definition 10)."""

from itertools import combinations

from .hierarchy import Hierarchy
from .models import Case, CaseBase, Decision, fmt
from .priority import Priority, priorities


def opposed(d: Decision, e: Decision, h: Hierarchy) -> bool:
    """Do two decisions support conflicting priorities on one concern?

    U < V from d needs U within Facts(d) and Premise(d) within V. V < U from e needs V
    within Facts(e) and Premise(e) within U. Such U and V exist exactly when each premise
    holds in the other decision's facts, and then U = Premise(e), V = Premise(d) work.
    """
    return (
        e.outcome == h.contrary(d.outcome)
        and e.rule.premise <= d.facts
        and d.rule.premise <= e.facts
    )


def conflict_mask(d: Decision, cases: list[Case], h: Hierarchy) -> int:
    """`opposed` indexed by case: bit i is set when some decision of cases[i] is opposed to d."""
    return sum(1 << i for i, c in enumerate(cases) if any(opposed(d, e, h) for e in c.opinion.merge))


def exhaustive_conflicts(decisions, h: Hierarchy) -> set:
    """Def 9 read literally: search the enumerated relations for U < V and V < U.

    The tests use it to check `opposed`. Returns (concern, reason for concern[1], reason for
    concern[0]) triples.
    """
    return {
        (concern, p.weaker, p.stronger)
        for concern, relation in priorities(decisions, h).items()
        for p in relation
        if p.side == concern[0] and Priority(p.stronger, p.weaker, concern[1]) in relation
    }


def _witness(c: Case, d: Decision, c2: Case, e: Decision, h: Hierarchy) -> dict:
    u, v = e.rule.premise, d.rule.premise  # d puts U below V, e puts V below U.
    concern = "/".join(h.concern(d.outcome))
    return {
        "concern": concern,
        "reasons": {d.outcome: sorted(v), e.outcome: sorted(u)},
        "priorities": [
            {"weaker": sorted(u), "stronger": sorted(v), "case": c.label, "decision": d.label},
            {"weaker": sorted(v), "stronger": sorted(u), "case": c2.label, "decision": e.label},
        ],
        "text": (
            f"on {concern}, {c.label} decision {d.label} ({d.rule}) puts {fmt(u)} below {fmt(v)}, "
            f"but {c2.label} decision {e.label} ({e.rule}) puts {fmt(v)} below {fmt(u)}"
        ),
    }


def check_consistency(cases: CaseBase, h: Hierarchy) -> dict:
    """Def 9, with one witness per pair of opposed decisions."""
    tagged = [(c, d) for c in cases for d in sorted(c.opinion.merge, key=lambda d: d.label)]
    conflicts = [
        _witness(c, d, c2, e, h)
        for (c, d), (c2, e) in combinations(tagged, 2)
        if opposed(d, e, h)
    ]
    return {"is_consistent": not conflicts, "conflicts": conflicts}


def consistent(cases: CaseBase, h: Hierarchy) -> bool:
    return check_consistency(cases, h)["is_consistent"]


def permitted(case_base: CaseBase, case: Case, h: Hierarchy) -> bool:
    """Def 10, which takes a consistent background case base as given."""
    background = list(case_base)
    if not consistent(background, h):
        raise ValueError("Def 10 needs a consistent background case base")
    return consistent([*background, case], h)
