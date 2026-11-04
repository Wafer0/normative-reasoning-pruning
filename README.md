# Hierarchical Normative Reasoning Under Intermediate-Decision Pruning

CMSC 848A: an independent implementation of Canavotto and Horty (ICAIL 2023).

Andreas Nikolaos Tzitzikas and Pranav Sushil Kulkarni

## Claim

We formally reproduce both directions of Observation 1: flattening can remove constraint and can add
it. This verifies published counterexamples and is not a new proof. The paper raises trimming
opinions with Wambaugh's test but does not run it, so our twist, a synthetic extension, tests how
admissibility changes, and whether Observation 1 survives, when only selected intermediate
decisions bind.

## Method

We implement Definitions 1-14 on Figure 3's 11 links; `docs/experimental_protocol.md` has the full
protocol. The 64 subsets give 520 opinions, of which 90 (17.3%) reach no top-level outcome, leaving
430 cases. Empty premises are excluded. |Γ| = 1, 2 are exhaustive, and 3, 5 are seeded draws of
5,000 P0-consistent Γ. Candidates are all cases outside Γ.

P0 binds every decision. P1 and P2 bind final decisions plus a random share of intermediates (seeds
0-9) or the unflagged ones. P3 flattens. P2 flips a decision and re-enumerates later levels:
P2-exists flags it if some completion keeps the outcome, P2-all if every completion reaching an
outcome does and one exists. A decision is contested if a nonempty reason for its contrary holds in
its facts; uncontested ones cannot conflict. Matched P1 keeps as many decisions per Γ as P2, from
all or only contested intermediates. A Γ inconsistent once flattened is excluded for every policy.

## Results

In E1 (formal, [Table A](results/tables/table_a_reproduction.csv)), all four consistency statuses
and flat premises match the paper. E2-E4 are synthetic, in percent of evaluated pairs N. P1 and P2
never newly prohibit, so D_P is the newly permitted rate. Plots:
[Figure B](results/figures/figure_b_pruning_sensitivity.png),
[Figure C](results/figures/figure_c_policy_comparison.png).

| | \|Γ\|=1 | 2 | 3 | 5 |
| --- | --- | --- | --- | --- |
| N | 184,470 | 25,789,996 | 1,900,577 | 1,699,575 |
| Pairs excluded | 0 | 1,423,528 | 234,423 | 425,425 |
| Prohibited under P0 | 31.1 | 42.8 | 49.1 | 55.0 |
| P1, 100% pruned | 20.2 | 27.1 | 30.6 | 33.6 |
| **P2-exists** | **14.6** | **18.6** | **20.3** | **21.6** |
| matched P1, contested | 12.7 | 14.6 | 14.6 | 12.7 |
| matched P1, all | 8.5 | 6.9 | 5.5 | 3.9 |
| **P2-all** | **4.8** | **6.0** | **6.3** | **6.8** |
| matched P1, contested | 5.4 | 5.7 | 5.3 | 4.3 |
| matched P1, all | 4.3 | 3.1 | 2.3 | 1.6 |
| P3, D_P | 25.5 | 32.2 | 34.7 | 35.7 |
| P3, newly prohibited | 3.6 | 3.8 | 3.5 | 2.8 |

P2-exists retains 70.6-78.9% of intermediates and 43.9-47.7% of contested ones, and P2-all retains
84.1-90.8% and 69.7-77.1%.

- At |Γ| = 1, 37,304 of 57,304 prohibited pairs (65.1%) rest on intermediate decisions alone.
- P2 matches the paper's example on c1 but reduces to a structural rule here. Over all 1,260
  intermediate occurrences, P2-exists flags the contested decisions off the path to the final reason
  (370), P2-all those favoring the losing side (200), and nothing else.
- 600 of the 1,260 are uncontested, so the all-intermediates control overstates P2. On contested
  ones, P2-exists leads by 2.0-8.9 points as |Γ| grows; P2-all trails at |Γ| = 1, then leads
  by at most 2.4.
- Of 92,235 two-case Γ, 3,326 are consistent only in full and 20,170 only when flat.

Case study: c1 and c6 both reach π, yet P0 prohibits c6 after c1, as d2 and d19 rank {f4} and {f5}
oppositely on r/r'. Only the matched P1 draw that drops d2 permits c6; P2 always drops d2.

## Conclusion

Observation 1 reproduces and survives our twist under every P1 fraction and both P2 variants: c1 and
c2 clash on final decisions, which always bind, and pruning never newly prohibits, so c6 + c7 stays
consistent while its flattening does not, as a test checks.

Also supported: intermediates drive most prohibitions in this sample, and P2 reduces constraint,
newly permitting 14.6-21.6% of pairs (P2-exists) or 4.8-6.8% (P2-all). The policies keep original
opinions and outcomes by design.

Not supported: that P2 finds the legal ratio; that permitting more is better, since consistency is
not ethical validity; or that any rate generalizes beyond one six-factor hierarchy with two paths to
the issue and equally weighted opinions.

## Honesty

- Failed attempt: our first Figure 3 transcription had 12 links and three errors (f3 -> q' missing;
  r -> π and q' -> δ spurious). Fixed from the PDF; Observation 1 holds either way.
- Paper typos are corrected in `docs/paper_mapping.md`. Two touch fixtures.
- Uncontested decisions cannot conflict only because empty premises are excluded, as a test shows.
  Exclusions condition every rate at |Γ| >= 2 on flat consistency.
- Idempotent flattening is our departure from Def 13.

## Reproduce

Python 3.12.15, macOS arm64, versions pinned in `requirements.txt`. Reruns give identical tables,
figures and sample; only `results/runtime` changes. Run in this order:

```bash
python3.12 -m venv .venv && source .venv/bin/activate && python -m pip install -e .
pytest -q
for m in reproduce exhaustive pruning_sensitivity counterfactual
do python -m experiments.$m || break; done
```
