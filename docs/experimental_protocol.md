# Experimental protocol

This covers the synthetic experiments E2-E4. E1, the formal reproduction, is in
`docs/paper_mapping.md`. Most counts are in `results/`.

Consistency is a formal property, and agreement with P0 is not accuracy.

## Sample

All experiments use the 11-link Figure 3 fixture and read `results/sample/sample.json`, which
`python -m experiments.exhaustive` writes. Starting from all 2^6 subsets of the base-level factors,
the enumeration takes every side and every nonempty applicable premise at each level. Opinions that
reach no top-level outcome are dropped and counted as `opinions_without_top_level_outcome`. Γ of
sizes 1 and 2 are every subset consistent under P0, and sizes 3 and 5 use uniform rejection sampling
until 5,000 consistent Γ are found. Stage counts are in `e2_case_funnel.json` and
`e2_gamma_stages.csv`.

Members of Γ are left out as candidates because they would be trivially permitted. A candidate may
share Γ's facts with a different opinion, since a later court can face the same facts.

The distribution is synthetic. Each enumerated opinion has equal weight, so situations with more
factors contribute more cases. Γ sizes are never pooled, since size 2 would swamp the others.

## Policies

`README.md` defines P0-P3. Cases never change, a candidate always keeps its full opinion, and
`opposed` is the only conflict test. P3 replaces each case, candidate included, by its flattening in
the flattened hierarchy.

A_P(Γ, c) is 1 when no binding decision is opposed to a decision of c. Γ is consistent under P0, so
only binding-against-candidate pairs can conflict.

P1 prunes 0, 25, 50, 75 or 100% of Γ's eligible intermediate decisions, rounded half up per Γ, with
seeds 0-9. Each seed shuffles each Γ once, so the pruned sets nest across fractions. Rounding is
coarse for small Γ: it collapses 50% and 75% requested pruning to 66.7% and 67.5% at |Γ| = 1.
Achieved fractions are recorded and plotted.

A decision `<Y, r, s>` is contested when Y contains a factor bearing directly on the contrary of s.
With no empty premises an uncontested decision cannot conflict, because `opposed(d, e)` needs
Premise(e) within Facts(d). Tests verify this over all generated decisions.

P2 is a computational proxy inspired by Wambaugh's test. For an intermediate decision at level n,
keep the levels below n and the other decisions at level n, replace the decision by a nonempty
applicable rule for the contrary, and re-enumerate every completion of the later levels. O is the
set of top-level outcomes those completions reach. Completions that reach none are not cases and
add nothing to O.

| Situation | P2-exists | P2-all |
| --- | --- | --- |
| No applicable rule for the contrary | retained, counted as no valid flip | same |
| O is empty | retained, counted | same |
| Case's outcome in O, O has another outcome | flagged | retained |
| O is only the case's outcome | flagged | flagged |
| Case's outcome not in O | retained | retained |

No valid flip coincides with uncontested (600 of 600), which holds by definition.

## Shared evaluation set

Def 10 is undefined on an inconsistent background, so `permitted` raises. A Γ consistent under P0
can be inconsistent once flattened, as c6 + c7 is. Such a Γ has no P3 value, so it is excluded for
every policy and N is the same across policies. Exclusions are counted, since each is a place where
flattening adds constraint. `e2_observation1_census.csv` counts all two-case Γ by status in both
settings.

## E4 controls

Per-Γ matching separates which decisions bind from how many. For each Γ and seed 0-9:

- The all pool keeps at random as many intermediate decisions as P2 keeps for that Γ.
- The contested pool keeps every uncontested decision, as P2 does, and at random as many contested
  decisions as P2 keeps for that Γ. Total and contested retention then both equal P2's.

P2 keeps every uncontested decision, which cannot bind anything, so only the contested pool compares
like with like. Both are reported, along with an aggregate comparison that interpolates the E3 curve
at P2's overall retention (`p1_curve_at_same_retention`). Matched rates are means over ten seeds,
ranging at most 1.3 points.

The lead of P2-exists over the contested pool grows with |Γ| as opposing intermediates per prohibited
pair rise from 0.67 to 1.26. We did not test whether one causes the other.

`e4_conflict_sources.csv` classifies each pair prohibited under P0 at |Γ| = 1 by what opposes the
candidate: final decisions, or decisions on or off the path to the final reason.

`case_study.json` enumerates every matched P1 draw for Γ = {c1} and candidate c6, with its status and
witness. P2 flags only d2 on c1, so each draw drops one of the contested d1, d2 and d3, and only
dropping d2 permits c6.

## Metrics

Every rate is over N, the evaluated pairs for that Γ size, unless a table says otherwise.

- D_P: pairs where A_P differs from A_P0, over N.
- Retention: retained over eligible intermediate decision occurrences, for all and for contested
  ones. Final decisions always bind and are not counted. P3 has no retention figure, since it
  replaces decisions.
- Runtime: `permitted` on 2,000 seeded pairs per Γ size, full and flat.
- Variability: mean, standard deviation and min-max over seeds 0-9. These show P1 randomness only.
  Sizes 3 and 5 also carry Γ sampling error, which `e4_gamma_draw_sensitivity.csv` measures for P2
  and P3 on the headline sample (seed 0) and three redraws of Γ (seeds 1-3). Redrawing moved sizes 3
  and 5 by at most 0.3 points.

## Checks and reruns

The tests enforce that P1 and P2 never newly prohibit, that N is the same across policies, and that
the fast path matches Defs 6-9 by enumeration on a random sample of all policies. The pytest run uses
two seeds, and the experiments assert that nothing is newly prohibited on all ten.

`results/config.json` holds the sample seed, seeds 0-9 and the run settings, and `sample.json` holds
the same config with the sample. The Γ redraw seeds are set in `experiments/counterfactual.py`.
Measured times and the environment are in `results/runtime`. Run the experiments in the order given
in `README.md`, since `counterfactual` reads the E2 and E3 tables.
