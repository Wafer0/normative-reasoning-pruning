"""Rules, decisions, opinions and cases (Section 3 of Canavotto & Horty 2023)."""

from collections.abc import Iterable
from dataclasses import dataclass, field

Factor = str  # Base-level or abstract status and contraries are relative to a Hierarchy.
Concern = tuple[Factor, Factor]  # (s, s-bar)


def fmt(factors: Iterable[Factor]) -> str:
    return "{" + ", ".join(sorted(factors)) + "}"


@dataclass(frozen=True)
class Rule:
    premise: frozenset[Factor]
    conclusion: Factor

    def __str__(self) -> str:
        return f"{fmt(self.premise)} -> {self.conclusion}"


@dataclass(frozen=True)
class Decision:
    """d = <Y, r, s>. `facts` is the enriched situation Y_n, not a case's original X."""

    facts: frozenset[Factor]
    rule: Rule
    outcome: Factor
    label: str = field(default="", compare=False)

    def __post_init__(self):
        if not self.rule.premise <= self.facts:
            raise ValueError(f"{self.rule} is not applicable in {fmt(self.facts)}")
        if self.rule.conclusion != self.outcome:
            raise ValueError(f"{self.rule} does not conclude the outcome {self.outcome}")


@dataclass(frozen=True)
class Opinion:
    """o = <Resolve_1, ..., Resolve_m>."""

    resolutions: tuple[frozenset[Decision], ...]

    @property
    def merge(self) -> frozenset[Decision]:
        return frozenset().union(*self.resolutions)

    @property
    def final(self) -> Decision:
        if len(self.resolutions[-1]) != 1:
            raise ValueError("the final resolution holds no single decision, so no outcome")
        return next(iter(self.resolutions[-1]))


@dataclass(frozen=True)
class Case:
    """c = <X, o, s>. `facts` is the original base-level situation X."""

    facts: frozenset[Factor]
    opinion: Opinion
    outcome: Factor
    label: str = field(default="", compare=False)

    def __post_init__(self):
        if self.opinion.final.outcome != self.outcome:
            raise ValueError(f"the opinion supports {self.opinion.final.outcome}, not {self.outcome}")


CaseBase = Iterable[Case]
