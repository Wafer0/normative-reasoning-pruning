"""Factor hierarchies: Section 2 (Definitions 1-4) plus Degree and Concern from Section 3."""

import json
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from .models import Concern, Factor

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class HierarchyError(ValueError):
    """The links and contraries break an assumption the paper builds into a hierarchy."""


class Hierarchy:
    """Factor links plus the contrary pairs of the abstract factors.

    Construction rejects anything the paper excludes, including violations of generalized
    acyclicity (Def 1), factor uniformity (Def 3) and the single-issue assumption.
    """

    def __init__(self, links, contraries):
        self.links = frozenset(tuple(link) for link in links)
        self.concerns: tuple[Concern, ...] = tuple(tuple(pair) for pair in contraries)
        self._concern = {}
        for pair in self.concerns:
            for side in pair:
                if pair[0] == pair[1] or side in self._concern:
                    raise HierarchyError(f"bad contrary pair {pair}")
                self._concern[side] = pair

        heads = {t for _, t in self.links}
        tails = {s for s, _ in self.links}
        if missing := heads - self._concern.keys():
            raise HierarchyError(f"abstract factors need contraries: {sorted(missing)}")
        if unlinked := [c for c in self.concerns if not heads & set(c)]:
            raise HierarchyError(f"base-level factors cannot have contraries: {unlinked}")

        self.abstract = frozenset(self._concern)
        self.base = frozenset(tails - self.abstract)
        self._direct = {s: frozenset(t for t, u in self.links if u == s) for s in self.abstract}
        self._degree = self._acyclic_degrees()
        self._favor = self._favoring()

        for s, t in self.concerns:
            if shared := self._favor[s] & self._favor[t]:
                raise HierarchyError(f"not factor uniform (Def 3): {sorted(shared)} favor {s} and {t}")

        top = [c for c in self.concerns if not tails & set(c)]
        if len(top) != 1:
            raise HierarchyError(f"not single-issue: top-level concerns {top}")
        self.issue: Concern = top[0]

    def _node(self, s: Factor):
        return self._concern.get(s, s)

    def _acyclic_degrees(self) -> dict:
        """Def 1 and Degree, over a graph with one node per concern or base-level factor.

        A cycle in this graph is exactly a sequence s1 -> s2, s2* -> s3, ..., sn* -> sn+1
        of Def 1, so this rejects more than ordinary directed cycles among factors.
        """
        into = {}
        for s, t in self.links:
            into.setdefault(self._node(t), set()).add(self._node(s))
        try:
            order = list(TopologicalSorter(into).static_order())
        except CycleError as error:
            raise HierarchyError(f"not acyclic (Def 1): {error.args[1]}") from error
        degrees = {}
        for node in order:
            degrees[node] = 1 + max(degrees[t] for t in into[node]) if node in into else 0
        return degrees

    def _favoring(self) -> dict[Factor, frozenset[Factor]]:
        """Def 2 as a fixpoint: clause 3 links the two sides of every concern."""
        favor = {s: set(self._direct[s]) for s in self.abstract}  # clause 1
        size = -1
        while size != sum(map(len, favor.values())):
            size = sum(map(len, favor.values()))
            for s in self.abstract:
                for t in tuple(favor[s]):
                    favor[s] |= self.direct(t)  # clause 2
                    if t in self.abstract:
                        favor[self.contrary(s)].add(self.contrary(t))  # clause 3
        return {s: frozenset(factors) for s, factors in favor.items()}

    def contrary(self, s: Factor) -> Factor:
        first, second = self._concern[s]
        return second if s == first else first

    def concern(self, s: Factor) -> Concern:
        return self._concern[s]

    def direct(self, s: Factor) -> frozenset[Factor]:
        """F^s, empty for a base-level factor."""
        return self._direct.get(s, frozenset())

    def bearing(self, concern: Concern) -> frozenset[Factor]:
        """F^{s/s-bar}."""
        return self.direct(concern[0]) | self.direct(concern[1])

    def favor(self, s: Factor) -> frozenset[Factor]:
        """Favor^s, empty for a base-level factor since Def 2 derives nothing for one."""
        return self._favor.get(s, frozenset())

    def degree(self, s: Factor) -> int:
        return self._degree[self._node(s)]

    def concerns_of_degree(self, n: int) -> set[Concern]:
        """Degree^n."""
        return {c for c in self.concerns if self.degree(c[0]) == n}

    def concerns_raised(self, x, n: int | None = None) -> set[Concern]:
        """Concern(X), or Concern^n(X) when a degree n is given."""
        raised = {c for c in self.concerns if x & self.bearing(c)}
        return raised if n is None else raised & self.concerns_of_degree(n)

    @property
    def is_standard(self) -> bool:
        """Def 4: the issue is the only concern, and every link points at one of its sides."""
        return self.concerns == (self.issue,) and all(t in self.issue for _, t in self.links)


def load_hierarchy(path) -> Hierarchy:
    raw = json.loads(Path(path).read_text())
    return Hierarchy(raw["links"], raw["contraries"])
