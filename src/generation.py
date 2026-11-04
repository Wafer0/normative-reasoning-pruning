"""The shared sample of (Gamma, candidate) pairs on Figure 3.

Every policy reads the one exported file, so all of them see the same pairs.
"""

import json
import random
from dataclasses import dataclass, field
from functools import reduce
from itertools import combinations
from math import comb
from operator import or_
from pathlib import Path

from .consistency import conflict_mask
from .flatten import flatten_case, flatten_hierarchy
from .hierarchy import FIXTURES, Hierarchy, load_hierarchy
from .models import Case, Decision, Rule
from .opinion import build_opinion, enumerate_opinions, reaches_issue, selections

RESULTS = Path(__file__).resolve().parents[1] / "results"
SAMPLE_PATH = RESULTS / "sample" / "sample.json"
CONFIG = {
    "hierarchy": "fixtures/figure3.json",
    "sample_seed": 0,
    "exhaustive_gamma_sizes": [1, 2],
    "sampled_gamma_sizes": {"3": 5000, "5": 5000},
    "seeds": list(range(10)),
    "pruning_fractions": [0.0, 0.25, 0.5, 0.75, 1.0],
    "timed_pairs_per_gamma_size": 2000,
}


def base_subsets(h: Hierarchy) -> list[frozenset]:
    base = sorted(h.base)
    return [frozenset(c) for n in range(len(base) + 1) for c in combinations(base, n)]


def valid_cases(h: Hierarchy) -> tuple[list[Case], dict]:
    """Every case on `h`, with the count at each filter stage."""
    subsets = base_subsets(h)
    opinions = [(x, o) for x in subsets for o in enumerate_opinions(h, x)]
    kept = [(x, o) for x, o in opinions if reaches_issue(o)]
    cases = [Case(x, o, o.final.outcome, f"k{i:03}") for i, (x, o) in enumerate(kept)]
    with_case = {c.facts for c in cases}
    return cases, {
        "base_subsets": len(subsets),
        "situations_with_a_case": len(with_case),
        "situations_without_a_case": [sorted(x) for x in subsets if x not in with_case],
        "opinions": len(opinions),
        "opinions_without_top_level_outcome": len(opinions) - len(kept),
        "cases": len(cases),
    }


@dataclass
class Sample:
    """Cases, Gammas as tuples of case indices, and every conflict the experiments ask about.

    `masks` maps a decision to the bitset of cases opposed to it, so a set of binding decisions
    prohibits the OR of its masks. `flat_masks` is the same for each case's flat decision.
    """

    h: Hierarchy
    cases: list[Case]
    gammas: dict[int, list[tuple[int, ...]]] = field(default_factory=dict)
    excluded: dict[int, list[tuple[int, ...]]] = field(default_factory=dict)
    stages: dict = field(default_factory=dict)

    def __post_init__(self):
        self.flat_h = flatten_hierarchy(self.h)
        self.flat = [flatten_case(c, self.h) for c in self.cases]
        decisions = {d for c in self.cases for d in c.opinion.merge}
        self.masks: dict[Decision, int] = {d: conflict_mask(d, self.cases, self.h) for d in decisions}
        self.flat_masks = {
            c.opinion.final: conflict_mask(c.opinion.final, self.flat, self.flat_h) for c in self.flat
        }
        # conflicts[i] is a bitset of the cases opposed to some decision of case i.
        self.conflicts = [reduce(or_, (self.masks[d] for d in c.opinion.merge)) for c in self.cases]
        self.flat_conflicts = [self.flat_masks[c.opinion.final] for c in self.flat]
        self.everything = (1 << len(self.cases)) - 1

    def members(self, gamma) -> int:
        return sum(1 << i for i in gamma)

    def candidates(self, gamma) -> int:
        return self.everything & ~self.members(gamma)

    def prohibited_p0(self, gamma) -> int:
        return reduce(or_, (self.conflicts[i] for i in gamma))

    def prohibited_p3(self, gamma) -> int:
        return reduce(or_, (self.flat_conflicts[i] for i in gamma))

    def consistent(self, gamma, conflicts) -> bool:
        members = self.members(gamma)
        return not any(conflicts[i] & members for i in gamma)


def _draw(sample: Sample, size: int, wanted: int, seed: int) -> tuple[list[tuple[int, ...]], int]:
    """Uniform over Gammas consistent under P0, by rejection. Returns them and the number of draws."""
    rng = random.Random(f"{seed}:{size}")
    accepted, draws = set(), 0
    while len(accepted) < wanted:
        gamma = tuple(sorted(rng.sample(range(len(sample.cases)), size)))
        draws += 1
        if sample.consistent(gamma, sample.conflicts):
            accepted.add(gamma)
    return sorted(accepted), draws


def build_sample(config: dict = CONFIG) -> Sample:
    h = load_hierarchy(FIXTURES / "figure3.json")
    cases, stages = valid_cases(h)
    sample = Sample(h, cases, stages=stages | {"gamma_sizes": {}})
    n = len(cases)
    for size in config["exhaustive_gamma_sizes"]:
        drawn = comb(n, size)
        consistent = [g for g in combinations(range(n), size) if sample.consistent(g, sample.conflicts)]
        _store(sample, size, consistent, "exhaustive", drawn)
    for key, wanted in config["sampled_gamma_sizes"].items():
        consistent, drawn = _draw(sample, int(key), wanted, config["sample_seed"])
        _store(sample, int(key), consistent, "seeded sample", drawn)
    return sample


def _store(sample: Sample, size: int, consistent: list, sampling: str, examined: int) -> None:
    sample.gammas[size] = [g for g in consistent if sample.consistent(g, sample.flat_conflicts)]
    sample.excluded[size] = [g for g in consistent if not sample.consistent(g, sample.flat_conflicts)]
    candidates = len(sample.cases) - size
    sample.stages["gamma_sizes"][str(size)] = {
        "sampling": sampling,
        "gammas_possible": comb(len(sample.cases), size),
        "gammas_examined": examined,
        "gammas_consistent_p0": len(consistent),
        "gammas_excluded_flat_inconsistent": len(sample.excluded[size]),
        "gammas_evaluated": len(sample.gammas[size]),
        "candidates_per_gamma": candidates,
        "pairs_consistent_p0": len(consistent) * candidates,
        "pairs_excluded": len(sample.excluded[size]) * candidates,
        "pairs_evaluated": len(sample.gammas[size]) * candidates,
    }


def _case_record(case: Case) -> dict:
    return {
        "id": case.label,
        "facts": sorted(case.facts),
        "outcome": case.outcome,
        "levels": [
            [
                {"label": label, "premise": sorted(rule.premise), "conclusion": rule.conclusion}
                for label, rule in sorted(level.items())
            ]
            for level in selections(case.opinion)
        ],
    }


def export_sample(sample: Sample, path: Path = SAMPLE_PATH, config: dict = CONFIG) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "config": config,
        "stages": sample.stages,
        "cases": [_case_record(c) for c in sample.cases],
        "gammas": {str(k): v for k, v in sample.gammas.items()},
        "excluded_flat_inconsistent": {str(k): v for k, v in sample.excluded.items()},
    }
    path.write_text(json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n")


def load_sample(path: Path = SAMPLE_PATH) -> Sample:
    """Read the exported sample, replaying every case through Def 5. Builds it if it is absent."""
    if not path.exists():
        export_sample(build_sample(), path)
    raw = json.loads(path.read_text())
    h = load_hierarchy(FIXTURES / "figure3.json")
    cases = []
    for record in raw["cases"]:
        levels = [
            {d["label"]: Rule(frozenset(d["premise"]), d["conclusion"]) for d in level}
            for level in record["levels"]
        ]
        x = frozenset(record["facts"])
        cases.append(Case(x, build_opinion(h, x, levels), record["outcome"], record["id"]))

    def as_gammas(part):
        return {int(k): [tuple(g) for g in v] for k, v in part.items()}

    return Sample(h, cases, as_gammas(raw["gammas"]), as_gammas(raw["excluded_flat_inconsistent"]), raw["stages"])
