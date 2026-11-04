"""Priority orderings on reasons relative to a concern (Definitions 6-8), by enumeration."""

from collections import defaultdict
from itertools import chain, combinations
from typing import NamedTuple

from .hierarchy import Hierarchy
from .models import Case, CaseBase, Concern, Decision, Factor


class Priority(NamedTuple):
    """weaker < stronger, where `stronger` is a reason for `side` and `weaker` for its contrary."""

    weaker: frozenset[Factor]
    stronger: frozenset[Factor]
    side: Factor


def reasons_for(h: Hierarchy, s: Factor) -> list[frozenset[Factor]]:
    """Every subset of F^s, the empty one included."""
    factors = sorted(h.direct(s))
    return [frozenset(c) for n in range(len(factors) + 1) for c in combinations(factors, n)]


def decision_priorities(d: Decision, h: Hierarchy) -> set[Priority]:
    """Def 6: U < V iff U is a reason against the outcome holding in Facts(d) and Premise(r) is within V.

    Exponential in |F^s|. consistency.opposed is the fast path.
    """
    s = d.outcome
    return {
        Priority(u, v, s)
        for u in reasons_for(h, h.contrary(s))
        if u <= d.facts
        for v in reasons_for(h, s)
        if d.rule.premise <= v
    }


def priorities(decisions, h: Hierarchy) -> dict[Concern, set[Priority]]:
    relation = defaultdict(set)
    for d in decisions:
        relation[h.concern(d.outcome)] |= decision_priorities(d, h)
    return dict(relation)


def case_priorities(case: Case, h: Hierarchy) -> dict[Concern, set[Priority]]:
    """Def 7: the priorities of every decision in the case's opinion, per concern."""
    return priorities(case.opinion.merge, h)


def case_base_priorities(cases: CaseBase, h: Hierarchy) -> dict[Concern, set[Priority]]:
    """Def 8: the priorities of every decision in the case base, per concern."""
    return priorities(chain.from_iterable(c.opinion.merge for c in cases), h)
