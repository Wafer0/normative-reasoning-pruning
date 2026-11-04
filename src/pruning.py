"""Binding-decision policies P1 and P2, this project's extension of the paper.

Each chooses which decisions of Gamma bind. P0 and P3 are the paper's settings: P0 binds every
decision, and P3 replaces cases by their flattenings, so it is not implemented here. See
docs/experimental_protocol.md.
"""

from collections import Counter
from functools import reduce
from operator import or_

from .consistency import opposed
from .hierarchy import Hierarchy
from .models import Case, Decision
from .opinion import applicable_rules, completions, reaches_issue, selections

VARIANTS = ("exists", "all")


def intermediates(case: Case) -> list[Decision]:
    return sorted(frozenset().union(*case.opinion.resolutions[:-1]), key=lambda d: d.label)


def contested(d: Decision, h: Hierarchy) -> bool:
    """Does some nonempty reason for the contrary hold in Facts(d)?"""
    return bool(d.facts & h.direct(h.contrary(d.outcome)))


def on_path(case: Case, d: Decision, h: Hierarchy) -> bool:
    """Is d's outcome the final reason, or something favoring it?"""
    premise = case.opinion.final.rule.premise
    return d.outcome in premise.union(*(h.favor(v) for v in premise))


def against_outcome(case: Case, d: Decision, h: Hierarchy) -> bool:
    return d.outcome in h.favor(h.contrary(case.outcome))


def flip_outcomes(case: Case, d: Decision, h: Hierarchy) -> set | None:
    """Top-level outcomes reachable once d's concern goes the other way, or None if it cannot.

    Earlier levels and the other decisions at d's level stay fixed, and everything downstream is
    re-enumerated. Y_{n+1} depends on outcomes only, so which contrary rule is used is immaterial.
    """
    rules = applicable_rules(h, d.facts, h.contrary(d.outcome))
    if not rules:
        return None
    levels = selections(case.opinion)
    n = next(i for i, resolve in enumerate(case.opinion.resolutions) if d in resolve)
    # Reusing d's label replaces its rule and leaves the rest of level n as it was.
    flipped = [*levels[:n], {**levels[n], d.label: rules[0]}]
    return {o.final.outcome for o in completions(h, case.facts, flipped) if reaches_issue(o)}


def nonessential(case: Case, d: Decision, h: Hierarchy, variant: str) -> bool:
    """P2's flag. `exists`: some completion keeps the outcome. `all`: every one that reaches an outcome does."""
    outcomes = flip_outcomes(case, d, h)
    if not outcomes:  # no valid flip, or no completion reaches the issue: the decision stays binding
        return False
    return case.outcome in outcomes if variant == "exists" else outcomes == {case.outcome}


def p2_binding(case: Case, h: Hierarchy, variant: str) -> list[Decision]:
    return [d for d in intermediates(case) if not nonessential(case, d, h, variant)] + [case.opinion.final]


def admissible(binding, candidate: Case, h: Hierarchy) -> bool:
    """A_P: `permitted` with a binding set for the background. The background is a subset of a
    consistent Gamma, so only binding-against-candidate pairs can conflict."""
    return not any(opposed(d, e, h) for d in binding for e in candidate.opinion.merge)


def prohibited(masks) -> int:
    """`admissible` for every candidate at once: bit i is set when some mask prohibits cases[i]."""
    return reduce(or_, masks, 0)


def items(sample, decisions) -> list[tuple[int, bool]]:
    """Decisions as (conflict mask, contested) pairs, the form the sweeps work on."""
    return [(sample.masks[d], contested(d, sample.h)) for d in decisions]


def sweep_inputs(sample, gammas) -> list[tuple]:
    """Per Gamma: its candidates, what P0 prohibits, what its final decisions alone prohibit, and
    its intermediate decisions as items. A decision shared by two cases counts once per case."""
    inter = [items(sample, intermediates(c)) for c in sample.cases]
    final = [sample.masks[c.opinion.final] for c in sample.cases]
    return [
        (
            sample.candidates(g),
            sample.prohibited_p0(g),
            prohibited(final[i] for i in g),
            [x for i in g for x in inter[i]],
        )
        for g in gammas
    ]


def pruned_count(fraction: float, n: int) -> int:
    """How many of n eligible decisions a requested fraction prunes, rounding half up."""
    return int(fraction * n + 0.5)


def record(t: Counter, valid: int, full: int, blocked: int) -> None:
    """Add one Gamma's pairs to a tally.

    `valid` is its candidates, `full` what P0 prohibits and `blocked` what the policy prohibits,
    all as bitsets over the cases.
    """
    t["pairs"] += valid.bit_count()
    t["p0_prohibited"] += (full & valid).bit_count()
    t["newly_permitted"] += (full & ~blocked & valid).bit_count()
    t["newly_prohibited"] += (blocked & ~full & valid).bit_count()


def count_retention(t: Counter, pool: list, kept: list) -> None:
    t["eligible_intermediate"] += len(pool)
    t["retained_intermediate"] += len(kept)
    t["eligible_contested"] += sum(hot for _, hot in pool)
    t["retained_contested"] += sum(hot for _, hot in kept)


def rates(t: Counter) -> dict:
    """Counts plus rates, every rate over all evaluated pairs."""
    changed = t["newly_permitted"] + t["newly_prohibited"]
    return {
        **t,
        "disagreement": changed,
        "D_P": changed / t["pairs"],
        "newly_permitted_rate": t["newly_permitted"] / t["pairs"],
        "newly_prohibited_rate": t["newly_prohibited"] / t["pairs"],
    }
