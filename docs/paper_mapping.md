# Paper mapping

Maps Canavotto and Horty, *Reasoning with Hierarchies of Open-Textured Predicates* (ICAIL 2023,
CC BY 4.0), to this code.

Page numbers are PDF pages 1-10, since the PDF prints none. "AIES 2022" is the supporting paper,
*Piecemeal Knowledge Acquisition for Computational Normative Reasoning*, cited by its printed page
numbers.

## Definitions to code

| Paper | Page | Code | Main tests |
| --- | --- | --- | --- |
| Factors, contraries, links, Base, abstract, intermediate, top-level | 2 | `src/hierarchy.py` `Hierarchy` | `test_hierarchy.py` |
| Concern, F^s, F^{s/s-bar} | 2-3 | `Hierarchy.concern`, `.direct`, `.bearing` | `test_figure3_direct_favoring` |
| Def 1, acyclicity | 3 | `Hierarchy._acyclic_degrees` | `test_generalized_cycle_rejected` |
| Def 2, favoring | 3 | `Hierarchy._favoring`, `.favor` | `test_favor_on_figure2_p3` |
| Def 3, factor uniformity | 3 | `Hierarchy.__init__` | `test_non_uniform_rejected` |
| Single-issue | 4 | `Hierarchy.__init__`, `.issue` | `test_two_top_level_concerns_rejected` |
| Def 4, standard hierarchy | 4 | `Hierarchy.is_standard` | `test_flattened_figure3_p8` |
| Reason, rule, decision | 4 | `reasons_for`, `Rule`, `Decision` | `test_rule_needs_its_premise` |
| Degree, Degree^n, Concern(X), Concern^n(X) | 4 | `Hierarchy.degree`, `.concerns_of_degree`, `.concerns_raised` | `test_concerns_raised_by_x1_p4` |
| Resolution, complete resolution | 5 | `resolve_level` | `test_incomplete_resolution_rejected` |
| Def 5, opinion | 5 | `build_opinion`, `Opinion`, `fact_situations` | `test_enriched_situations` |
| Def 5, all opinions on X | 5 | `enumerate_opinions`, `completions` | `test_enumerator_count_on_x1` |
| Case, case base | 5-6 | `Case`, `CaseBase` | `test_supported_outcomes` |
| Def 6, priority from a decision | 6 | `decision_priorities` | `test_d4_d8_priorities_p7` |
| Merge | 6 | `Opinion.merge` | `test_merge_matches_published_rules` |
| Def 7, priority from a case | 6 | `case_priorities` | `test_priorities_lift_to_cases_p7` |
| Def 8, priority from a case base | 6 | `case_base_priorities` | same |
| Def 9, consistency | 6 | `exhaustive_conflicts` (literal), `check_consistency` and `opposed` (fast) | `test_opposed_matches_enumeration*` |
| Def 10, permitted opinions | 6 | `permitted` | `test_observation1_as_permission` |
| Def 11, flatten a hierarchy | 8 | `flatten_hierarchy` | `test_flattened_figure3_p8` |
| Def 12, projection | 8 | `project` | `test_flat_premises_match_the_paper` |
| Def 13, flatten an opinion | 8 | `flatten_opinion` | `test_flat_opinion_is_valid_def5` |
| Def 14, flatten a case or case base | 8 | `flatten_case`, `flatten_case_base` | `test_flat_case_keeps_facts_and_outcome` |
| Observation 1 | 9 | `experiments/reproduce.py` | `test_observation1.py` |
| Wambaugh's test (project proxy) | 10 | `flip_outcomes`, `nonessential` | `test_d2_flagged_d1_d3_retained_on_c1` |

Published values outside Observation 1 are used as independent checks: the Favor sets of Figure 2
(p.3), the Figure 4 cases c3, c4 and c5 (pp.7-8), and the standard-setting examples of AIES 2022
(pp.174-175).

## Figure 3 transcription

`fixtures/figure3.json` holds 11 links:

```text
f1 -> p        f2 -> p        f3 -> p'       f3 -> q'
f4 -> r        f5 -> r'       f6 -> r'
p  -> q        p' -> q'
q  -> pi       r' -> delta
```

Figure 3 on p.4 has 11 arrows.

An earlier transcription had 12 links and differed from the figure in three places: it left out
f3 -> q' and added r -> π and q' -> δ. The code follows the figure.

- The text confirms f3 -> q'. Page 4 gives Concern(X1) = {p/p', q/q', r/r'}, and only f3 can raise
  q/q' in X1 (`test_earlier_links_contradict_concerns_p4`).
- The published Flatten(H) does not need r -> π or q' -> δ, because Def 2 clause 3 derives f4 -> π
  and f3 -> δ from the contraries (`test_favor_on_figure3_uses_clause_3`).
- All four Observation 1 statuses and flat premises are the same under either link set
  (`test_observation1_holds_under_earlier_links`).
- The sample does depend on the choice. Under the figure, d3 ranks {f3} below {p} on q/q', a
  priority the earlier links cannot express, and {f3} and {f4} alone never reach the issue, while
  they would under the earlier links.

## Paper typos

Two fixture entries differ from the printed text, and each has a `note` field in
`fixtures/observation1_part2.json`.

| Page | Printed | Reading | Why | Effect on fixtures or results |
| --- | --- | --- | --- | --- |
| 7, left | "By Definition 11" (the model does not permit c2) | Definition 10 | Def 10 is permission. Def 11 flattens a hierarchy and comes later. | None |
| 9, right | d23 = `<Y0, r23, r>`, with r23 = r2 = {f5} -> r' | Outcome r' | A decision needs Conclusion(rule) = outcome (p.4). Y1 = X7 ∪ {p, r'} and d25's {r'} -> δ need r'. The text also says o6 and o7 differ on r/r'. | Fixture uses r_prime with a note. `test_d23_as_printed_rejected` shows the printed form is rejected. |
| 9, right | d22 = `<Y0, r22, p>` ... r18 = r1 = {f1} -> p | r22 = r1 | The decision names r22. The neighbours follow the same pattern (r23 = r2, r24 = r3, r25 = r8). | Label only. The rule is unchanged. |
| 9, right | Flatten(c6) = `<X6, Flatten(o6), δ>` | Outcome π | c6 = `<X6, o6, π>` and Def 14 keeps the outcome. The same sentence gives d'21 = `<X6, r'21, π>`. | Outcome computed as π. The printed value is rejected by `Case`. |
| 9, right | r'25 = r'8 = {f5} -> δ | r'25 = {f5} -> δ, with no equality to r'8 | r'8 = {f6} -> δ on the same page. r25 = r8 holds before flattening, but projection depends on X, so the flat rules differ. | Computed as {f5}. No fixture involved. |
| 9, right | {f4} does not hold in Facts(d22) = X7 | Facts(d23) | The pair under discussion is d19 and d23. | None: both decisions have facts X7. |
| 9, right | "no inconsistency derives from d21 and d23" | d21 and d25 | The previous sentence names d21 and d25, and this clause goes on to discuss d25. | None |
| 3, 8 | Stray comma after f122 and a misplaced prime on f101 (p.3); "One again" (p.8) | Cosmetic | | None |

## Interpretation choices

- s/s-bar and s-bar/s are one concern, because Def 9 needs both directions on one concern.
- The outcome in Def 7's `c = <X, o, s>` is not tied to the concern's s. Read literally, Def 7 would
  cover only π/δ, but p.9 compares d19 and d23 on r/r', and p.10 derives a priority from d2 there.
- Priorities carry the side of the stronger reason. Without the tag, an empty-premise decision would
  give {} < {} and conflict with itself.
- The empty set is a reason (p.4 calls a reason "a subset" of F^s), so two opposite empty-premise
  decisions conflict. No published case has one, and the paper does not discuss the point.
- Generated opinions exclude empty premises, a sampling restriction, since such a rule would let any
  concern be resolved arbitrarily (`test_vacuity_needs_empty_premise_exclusion`).
- Favor of a base-level factor is empty, so Def 12 drops any base-level member of a final reason.
  Figure 3 cannot show this, but with a direct base -> π link, the flat link survives while
  projection drops that factor from a final reason. That would matter for generated hierarchies,
  which are out of scope.
- Def 5 can output an opinion that supports nothing, although p.5 says the final resolution holds a
  single decision. {f3} and {f4} alone never raise π/δ under Figure 3. `Case` rejects such an opinion
  and `valid_cases` filters and counts them (`test_def5_can_leave_issue_unresolved`).
- Under Def 12, Flatten(Flatten(c1)) has the rule {} -> π, so `flatten_case` returns a case unchanged
  when `h.is_standard`. This is our convention and departs from a literal Def 13. The paper never
  flattens flat inputs, and nothing in the reproduction flattens twice.
- `opposed` tests conflicts per decision pair, since Def 9 needs two priorities, each from one
  decision. `exhaustive_conflicts` enumerates Defs 6-9 and shares no logic with it.
- The prose on p.10 says resolving r/r' for r "simply strengthens the overall argument for π". r
  favors π by Def 2 clause 3 but has no link to it, so it supplies no premise. The flip in c1 removes
  r', the only reason for δ in Y_2, and as in the paper only π stays reachable.
- Pruning is by occurrence. A decision shared by two cases of Γ counts once per case and stops
  binding only if no retained occurrence keeps it. P2 can flag it in one case and not in the other.

## Scope and limits

All four Observation 1 statuses and all four flat premises match the paper: c1 + c2 is inconsistent
and flat-consistent, and c6 + c7 is the reverse. The synthetic experiments are this project's own.

Two results go beyond the published ones, and both are tested. {c1, c6} is inconsistent with the
same outcome π on both sides, because they rank {f4} and {f5} oppositely on r/r'. {c2, c6} is
consistent with opposite outcomes.

Left out by scope: CI configuration, since running `pytest` on a clean checkout covers it.

The exhaustive cross-check covers every decision pair on each Figure 3 concern, on two small
standard hierarchies and on a two-concern hierarchy, plus all 15 nonempty subsets of the published
cases in both settings. It does not sweep every decision pair in the flattened Figure 3 hierarchy.
Footnotes 6 and 7 cite a longer version of the paper, which was not available.
