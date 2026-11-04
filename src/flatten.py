"""Flattening of hierarchies, reasons, opinions, cases and case bases (Definitions 11-14)."""

from .hierarchy import Hierarchy
from .models import Case, CaseBase, Decision, Opinion, Rule


def flatten_hierarchy(h: Hierarchy) -> Hierarchy:
    """Def 11: link each base-level factor directly to the side of the issue it favors."""
    return Hierarchy({(s, t) for t in h.issue for s in h.favor(t) & h.base}, [h.issue])


def project(v, x, h: Hierarchy) -> frozenset:
    """Def 12, literally. A base-level member of V has an empty Favor, so it drops out."""
    return frozenset(x) & frozenset().union(*(h.favor(factor) for factor in v))


def flatten_opinion(case: Case, h: Hierarchy) -> Opinion:
    """Def 13: one step from the original X, using the projection of the final reason."""
    final = case.opinion.final
    rule = Rule(project(final.rule.premise, case.facts, h), final.outcome)
    return Opinion((frozenset({Decision(case.facts, rule, final.outcome, f"{final.label}'")}),))


def flatten_case(case: Case, h: Hierarchy) -> Case:
    """Def 14. Returning flat cases unchanged is our convention: see docs/paper_mapping.md."""
    if h.is_standard:
        return case
    return Case(case.facts, flatten_opinion(case, h), case.outcome, f"Flatten({case.label})")


def flatten_case_base(cases: CaseBase, h: Hierarchy) -> list[Case]:
    """Def 14, applied to each case."""
    return [flatten_case(c, h) for c in cases]
