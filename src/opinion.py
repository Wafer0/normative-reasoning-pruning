"""Opinions: replaying, validating and enumerating Definition 5."""

import json
from itertools import product
from pathlib import Path

from .hierarchy import Hierarchy
from .models import Case, Decision, Opinion, Rule, fmt
from .priority import reasons_for


def resolve_level(h: Hierarchy, y, n: int, choices: dict[str, Rule]) -> frozenset[Decision]:
    """Step 3a: check that `choices` (decision label -> rule) completely resolves Concern^n(Y)."""
    decisions = frozenset(Decision(y, rule, rule.conclusion, label) for label, rule in choices.items())
    for d in decisions:
        if d.outcome not in h.abstract or not d.rule.premise <= h.direct(d.outcome):
            raise ValueError(f"{d.rule}: the premise is not a reason for {d.outcome}")
    resolved = sorted(h.concern(d.outcome) for d in decisions)
    raised = sorted(h.concerns_raised(y, n))
    if resolved != raised:
        raise ValueError(f"level {n}: rules resolve {resolved}, but {fmt(y)} raises {raised}")
    return decisions


def build_opinion(h: Hierarchy, x, levels: list[dict[str, Rule]]) -> Opinion:
    """Def 5: run the procedure on base-level facts X, with `levels` as its selections."""
    y = frozenset(x)
    if not y <= h.base:
        raise ValueError(f"{fmt(y)} is not a base-level fact situation")
    m = h.degree(h.issue[0])
    if len(levels) != m:
        raise ValueError(f"an opinion needs {m} levels, got {len(levels)}")
    resolutions = []
    for n, choices in enumerate(levels, start=1):
        resolutions.append(resolve_level(h, y, n, choices))
        y = y | {d.outcome for d in resolutions[-1]}  # Step 3b
    return Opinion(tuple(resolutions))


def applicable_rules(h: Hierarchy, y, side: str) -> list[Rule]:
    """Rules for `side` holding in Y. Empty premises apply everywhere, so the sample leaves them out."""
    return [Rule(premise, side) for premise in reasons_for(h, side) if premise and premise <= y]


def completions(h: Hierarchy, x, levels: list[dict[str, Rule]]) -> list[Opinion]:
    """Every valid opinion on X that starts with the selections in `levels`."""
    y = frozenset(x) | {rule.conclusion for choices in levels for rule in choices.values()}
    n = len(levels) + 1
    if n > h.degree(h.issue[0]):
        return [build_opinion(h, x, levels)]
    options = [
        [(f"d_{side}", rule) for side in concern for rule in applicable_rules(h, y, side)]
        for concern in sorted(h.concerns_raised(y, n))
    ]
    return [o for picks in product(*options) for o in completions(h, x, [*levels, dict(picks)])]


def enumerate_opinions(h: Hierarchy, x) -> list[Opinion]:
    return completions(h, x, [])


def reaches_issue(o: Opinion) -> bool:
    """False when the final resolution is empty, which Figure 3 allows despite p.5. No case results."""
    return len(o.resolutions[-1]) == 1


def selections(o: Opinion) -> list[dict[str, Rule]]:
    """The `levels` that rebuild an opinion through build_opinion."""
    return [{d.label: d.rule for d in resolve} for resolve in o.resolutions]


def fact_situations(case: Case) -> list[frozenset]:
    """Y_0, ..., Y_m of a case."""
    ys = [case.facts]
    for resolve in case.opinion.resolutions:
        ys.append(ys[-1] | {d.outcome for d in resolve})
    return ys


def load_cases(path, h: Hierarchy) -> dict[str, Case]:
    cases = {}
    for raw in json.loads(Path(path).read_text())["cases"]:
        levels = [
            {d["id"]: Rule(frozenset(d["premise"]), d["conclusion"]) for d in level}
            for level in raw["opinion"]
        ]
        x = frozenset(raw["facts"])
        cases[raw["id"]] = Case(x, build_opinion(h, x, levels), raw["outcome"], raw["id"])
    return cases
