"""E4: the counterfactual policy (P2) against random pruning at matched retention, plus the case study."""

import json
import random
from collections import Counter
from itertools import combinations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiments.exhaustive import compare_p0_p3
from experiments.pruning_sensitivity import save
from src.consistency import check_consistency, permitted
from src.flatten import flatten_case, flatten_case_base
from src.generation import CONFIG, RESULTS, build_sample, load_sample
from src.hierarchy import FIXTURES
from src.models import fmt
from src.opinion import load_cases
from src.pruning import (
    VARIANTS, admissible, against_outcome, contested, count_retention, flip_outcomes, intermediates,
    items, nonessential, on_path, p2_binding, prohibited, rates, record, sweep_inputs,
)

TABLES = RESULTS / "tables"
FIGURE = RESULTS / "figures" / "figure_c_policy_comparison.png"


def flag_table(sample) -> pd.DataFrame:
    """One row per intermediate decision of every case."""
    h, rows = sample.h, []
    for c in sample.cases:
        for d in intermediates(c):
            outcomes = flip_outcomes(c, d, h)
            rows.append({
                "case": c.label,
                "facts": fmt(c.facts),
                "case_outcome": c.outcome,
                "final_reason": fmt(c.opinion.final.rule.premise),
                "decision": str(d.rule),
                "concern": "/".join(h.concern(d.outcome)),
                "contested": contested(d, h),
                "flip_outcomes": "no valid flip" if outcomes is None else fmt(outcomes),
                "on_path": on_path(c, d, h),
                "against_outcome": against_outcome(c, d, h),
                "nonessential_exists": nonessential(c, d, h, "exists"),
                "nonessential_all": nonessential(c, d, h, "all"),
            })
    return pd.DataFrame(rows)


def flag_summary(flags: pd.DataFrame) -> dict:
    uncontested = ~flags["contested"]
    no_flip = flags["flip_outcomes"] == "no valid flip"
    return {
        "denominator": "intermediate decision occurrences over all cases",
        "intermediate_decisions": len(flags),
        "contested": int(flags["contested"].sum()),
        "uncontested": int(uncontested.sum()),
        "no_valid_flip": int(no_flip.sum()),
        "no_valid_flip_equals_uncontested": bool((no_flip == uncontested).all()),
        "flip_reaches_no_outcome": int((flags["flip_outcomes"] == "{}").sum()),
        "flagged_exists": int(flags["nonessential_exists"].sum()),
        "flagged_all": int(flags["nonessential_all"].sum()),
        "exists_is_contested_and_off_path": bool(
            (flags["nonessential_exists"] == (flags["contested"] & ~flags["on_path"])).all()
        ),
        "all_is_contested_and_against_outcome": bool(
            (flags["nonessential_all"] == (flags["contested"] & flags["against_outcome"])).all()
        ),
    }


def run(sample, seeds=CONFIG["seeds"]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns one row per P2 variant and size, and one per matched variant, pool, seed and size."""
    p2_rows, matched_rows = [], []
    for variant in VARIANTS:
        kept_by_case = [
            items(sample, [d for d in p2_binding(c, sample.h, variant) if d != c.opinion.final]) for c in sample.cases
        ]
        inputs = {}
        for size, gammas in sample.gammas.items():
            t = Counter()
            inputs[size] = []
            for g, (valid, full, final, pool) in zip(gammas, sweep_inputs(sample, gammas)):
                kept = [x for i in g for x in kept_by_case[i]]
                blocked = final | prohibited(mask for mask, _ in kept)
                record(t, valid, full, blocked)
                count_retention(t, pool, kept)
                t["opposing_intermediates"] += sum((mask & valid).bit_count() for mask, _ in pool)
                inputs[size].append((valid, full, final, pool, kept, blocked))
            p2_rows.append({"gamma_size": size, "policy": f"P2-{variant}", **rates(t)})

        for seed in seeds:
            rng = random.Random(f"matched:{variant}:{seed}")
            for size, gammas in inputs.items():
                tallies = {"all": Counter(), "contested": Counter()}
                for valid, full, final, pool, kept, p2_blocked in gammas:
                    # Items are (mask, contested). The contested pool also keeps every uncontested
                    # decision, as P2 does, so only its contested draw is random.
                    hot = [x for x in pool if x[1]]
                    draws = {
                        "all": rng.sample(pool, len(kept)),
                        "contested": [x for x in pool if not x[1]] + rng.sample(hot, sum(x[1] for x in kept)),
                    }
                    for name, drawn in draws.items():
                        blocked = final | prohibited(mask for mask, _ in drawn)
                        record(tallies[name], valid, full, blocked)
                        count_retention(tallies[name], pool, drawn)
                        tallies[name]["differs_from_p2"] += ((blocked ^ p2_blocked) & valid).bit_count()
                matched_rows += [
                    {"gamma_size": size, "matched_to": f"P2-{variant}", "pool": name, "seed": seed, **rates(t)}
                    for name, t in tallies.items()
                ]
    return _shares(pd.DataFrame(p2_rows)), _shares(pd.DataFrame(matched_rows))


def _shares(df: pd.DataFrame) -> pd.DataFrame:
    if "opposing_intermediates" in df:
        df["opposing_intermediates_per_prohibited_pair"] = df["opposing_intermediates"] / df["p0_prohibited"]
    df["retained_share"] = df["retained_intermediate"] / df["eligible_intermediate"]
    df["retained_contested_share"] = df["retained_contested"] / df["eligible_contested"]
    return df


def comparison(p2: pd.DataFrame, matched: pd.DataFrame, e3: pd.DataFrame) -> pd.DataFrame:
    """P2 beside its matched controls, per size, with the E3 curve interpolated at P2's retention."""
    rows = []
    for row in p2.itertuples():
        curve = e3[e3["gamma_size"] == row.gamma_size].sort_values("retained_share")
        out = {
            "gamma_size": row.gamma_size,
            "policy": row.policy,
            "pairs": row.pairs,
            "p0_prohibited": row.p0_prohibited,
            "retained_share": row.retained_share,
            "retained_contested_share": row.retained_contested_share,
            "opposing_intermediates_per_prohibited_pair": row.opposing_intermediates_per_prohibited_pair,
            "p2_newly_permitted_rate": row.newly_permitted_rate,
            "p1_curve_at_same_retention": np.interp(row.retained_share, curve["retained_share"], curve["D_P_mean"]),
        }
        for pool in ("all", "contested"):
            part = matched[
                (matched["matched_to"] == row.policy)
                & (matched["gamma_size"] == row.gamma_size)
                & (matched["pool"] == pool)
            ]
            rate = part["newly_permitted_rate"]
            out |= {
                f"matched_{pool}_rate_mean": rate.mean(),
                f"matched_{pool}_rate_min": rate.min(),
                f"matched_{pool}_rate_max": rate.max(),
                f"matched_{pool}_contested_share": part["retained_contested_share"].mean(),
                f"matched_{pool}_differs_from_p2_rate": (part["differs_from_p2"] / part["pairs"]).mean(),
            }
        rows.append(out)
    return pd.DataFrame(rows)


def gamma_draw_sensitivity(draws=(0, 1, 2, 3)) -> pd.DataFrame:
    """D_P of the deterministic policies at the sampled Gamma sizes.

    Draw 0 is the headline sample and draws 1-3 are redraws.
    """
    rows = []
    for seed in draws:
        sample = build_sample({**CONFIG, "sample_seed": seed, "exhaustive_gamma_sizes": []})
        p2, _ = run(sample, seeds=[0])
        rows += [{"sample_seed": seed, "gamma_size": r.gamma_size, "policy": r.policy, "D_P": r.D_P} for r in p2.itertuples()]
        rows += [{"sample_seed": seed, "gamma_size": r["gamma_size"], "policy": "P3", "D_P": r["D_P"]} for r in compare_p0_p3(sample)]
    return pd.DataFrame(rows)


def policy_summary(p2: pd.DataFrame, matched: pd.DataFrame, e3: pd.DataFrame, e2: pd.DataFrame) -> pd.DataFrame:
    """One row per policy and Gamma size. P1 rows are means over seeds."""
    p0 = e2.assign(
        policy="P0", D_P=0.0, newly_permitted_rate=0.0, newly_prohibited_rate=0.0,
        retained_share=1.0, retained_contested_share=1.0,
    )
    p1 = e3.assign(
        policy=e3["requested_pruning"].map("P1 requested {:.0%} pruned".format),
        D_P=e3["D_P_mean"],
        newly_permitted_rate=e3["D_P_mean"],
        newly_prohibited_rate=e3["newly_prohibited_max"] / e3["pairs"],
    )
    controls = matched.groupby(["gamma_size", "matched_to", "pool"], as_index=False).agg(
        pairs=("pairs", "first"),
        D_P_min=("D_P", "min"),
        D_P_max=("D_P", "max"),
        D_P=("D_P", "mean"),
        newly_permitted_rate=("newly_permitted_rate", "mean"),
        newly_prohibited_rate=("newly_prohibited_rate", "mean"),
        retained_share=("retained_share", "mean"),
        retained_contested_share=("retained_contested_share", "mean"),
    )
    controls["policy"] = "P1 matched to " + controls["matched_to"] + ", " + controls["pool"] + " pool"
    table = pd.concat([p0, p1, p2, controls, e2]).sort_values("gamma_size", kind="stable")
    table["D_P_min"] = table["D_P_min"].fillna(table["D_P"])
    table["D_P_max"] = table["D_P_max"].fillna(table["D_P"])
    return table[[
        "gamma_size", "policy", "pairs", "D_P", "D_P_min", "D_P_max", "newly_permitted_rate",
        "newly_prohibited_rate", "retained_share", "retained_contested_share",
    ]]


def plot(table: pd.DataFrame) -> None:
    sizes = sorted(table["gamma_size"].unique())
    series = (
        ("P2", "p2_newly_permitted_rate", False, "C0", "o"),
        ("P1 matched, contested decisions only", "matched_contested_rate", True, "C1", "s"),
        ("P1 matched, all intermediates", "matched_all_rate", True, "C2", "^"),
    )
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.2), sharey=True, layout="constrained")
    for ax, policy in zip(axes, ("P2-exists", "P2-all")):
        part = table[table["policy"] == policy].sort_values("gamma_size")
        x = np.arange(len(sizes))
        for offset, (label, column, spread, color, marker) in zip((-0.16, 0, 0.16), series):
            if spread:
                y = part[f"{column}_mean"] * 100
                err = [y - part[f"{column}_min"] * 100, part[f"{column}_max"] * 100 - y]
            else:
                y, err = part[column] * 100, None
            ax.errorbar(
                x + offset, y, yerr=err, color=color, marker=marker, markersize=7,
                linestyle="none", capsize=3, label=label,
            )
        ax.set_xticks(x, [f"|Γ| = {s}" for s in sizes])
        ax.set_title(f"Matched to {policy}")
        ax.grid(axis="y")
    axes[0].set_ylabel("Newly permitted (% of evaluated pairs)")
    axes[0].set_ylim(bottom=0)
    axes[1].legend(loc="upper right")
    fig.suptitle("Newly permitted rate by |Γ|, P2 and matched P1")
    n = ", ".join(f"{s}: {int(table.loc[table['gamma_size'] == s, 'pairs'].iloc[0]):,}" for s in sizes)
    note = (
        f"Synthetic sample, Figure 3 hierarchy only. N evaluated pairs by |Γ| = {n}.\n"
        f"Whiskers: min-max over {len(CONFIG['seeds'])} seeds."
    )
    fig.text(0.01, -0.01, note, fontsize=8.5, va="top")
    save(fig, FIGURE)


def matched_p1_draws(case, candidate, h) -> dict:
    """Every contested-pool matched P1 draw on Gamma = {case}, with its status against `candidate`."""
    flagged = {f"P2-{v}": [d for d in intermediates(case) if nonessential(case, d, h, v)] for v in VARIANTS}
    hot = [d for d in intermediates(case) if contested(d, h)]
    conflicts = check_consistency([case, candidate], h)["conflicts"]

    def draw(dropped) -> dict:
        kept = [d for d in case.opinion.merge if d not in dropped]
        labels = {d.label for d in kept}
        return {
            "dropped": [d.label for d in dropped],
            "permitted": admissible(kept, candidate, h),
            "witness": [w["text"] for w in conflicts if w["priorities"][0]["decision"] in labels],
        }

    sizes = sorted({len(dropped) for dropped in flagged.values()})
    return {
        "gamma": [case.label],
        "candidate": candidate.label,
        "contested": [d.label for d in hot],
        "p2_drops": {policy: [d.label for d in dropped] for policy, dropped in flagged.items()},
        "matched_p1": [draw(dropped) for n in sizes for dropped in combinations(hot, n)],
    }


def case_study(sample) -> dict:
    """The published pair c1, c6: same outcome, opposite ranking on r/r', and d2 is the paper's dictum."""
    h, flat_h = sample.h, sample.flat_h
    pub = {**load_cases(FIXTURES / "observation1_part1.json", h), **load_cases(FIXTURES / "observation1_part2.json", h)}
    c1, c6, c7 = pub["c1"], pub["c6"], pub["c7"]

    def ids(case):
        return next(c.label for c in sample.cases if c.facts == case.facts and c.opinion == case.opinion)

    def status(gamma: list, candidate) -> dict:
        p2 = {v: [d for c in gamma for d in p2_binding(c, h, v)] for v in VARIANTS}
        flat_gamma, flat_candidate = flatten_case_base(gamma, h), flatten_case(candidate, h)
        return {
            "gamma": [c.label for c in gamma],
            "candidate": candidate.label,
            "P0_permitted": permitted(gamma, candidate, h),
            "P0_witness": [w["text"] for w in check_consistency([*gamma, candidate], h)["conflicts"]],
            "P2_exists_permitted": admissible(p2["exists"], candidate, h),
            "P2_all_permitted": admissible(p2["all"], candidate, h),
            "P3_permitted": permitted(flat_gamma, flat_candidate, flat_h),
            "P3_witness": [w["text"] for w in check_consistency([*flat_gamma, flat_candidate], flat_h)["conflicts"]],
        }

    return {
        "note": "Uses the paper's d2 example.",
        "sample_ids": {"c1": ids(c1), "c6": ids(c6), "c7": ids(c7)},
        "flip_test": [
            {
                "case": case.label,
                "decision": d.label,
                "rule": str(d.rule),
                "contested": contested(d, h),
                "flip_outcomes": sorted(o) if (o := flip_outcomes(case, d, h)) is not None else None,
                "nonessential_exists": nonessential(case, d, h, "exists"),
                "nonessential_all": nonessential(case, d, h, "all"),
            }
            for case in (c1, c6)
            for d in intermediates(case)
        ],
        "c6_against_c1": status([c1], c6),
        "c1_against_c6": status([c6], c1),
        "c7_against_c6": status([c6], c7),
        "p1_against_p2": matched_p1_draws(c1, c6, h),
    }


def conflict_sources(sample) -> tuple[pd.DataFrame, list[dict]]:
    """Class the decisions of Gamma opposing the candidate at |Gamma| = 1: final, on path or off path.

    Returns the counts per class, and the first pair in sample order of each class as an example.
    """
    h, counts, examples = sample.h, Counter(), {}
    for i, c in enumerate(sample.cases):
        kinds = {
            d: "final" if d == c.opinion.final else "on path" if on_path(c, d, h) else "off path"
            for d in c.opinion.merge
        }
        kept = {v: set(p2_binding(c, h, v)) for v in VARIANTS}
        for j, candidate in enumerate(sample.cases):
            opposing = [d for d in kinds if i != j and sample.masks[d] >> j & 1]
            if not opposing:
                continue
            source = " + ".join(sorted({kinds[d] for d in opposing}))
            counts[source, "pairs"] += 1
            permits = {v: not any(d in kept[v] for d in opposing) for v in VARIANTS}
            for v in VARIANTS:
                counts[source, f"P2-{v}"] += permits[v]
            examples.setdefault(source, {
                "source": source,
                "gamma": c.label,
                "gamma_facts": fmt(c.facts),
                "gamma_outcome": c.outcome,
                "candidate": candidate.label,
                "candidate_facts": fmt(candidate.facts),
                "candidate_outcome": candidate.outcome,
                "witness": [w["text"] for w in check_consistency([c, candidate], h)["conflicts"]],
                "P2_exists_permits": permits["exists"],
                "P2_all_permits": permits["all"],
            })
    sources = sorted({source for source, _ in counts})
    table = pd.DataFrame([
        {
            "source_of_conflict": source,
            "pairs": counts[source, "pairs"],
            "p2_exists_permits": counts[source, "P2-exists"],
            "p2_all_permits": counts[source, "P2-all"],
        }
        for source in sources
    ])
    return table, [examples[source] for source in sources]


def main():
    sample = load_sample()
    e2 = pd.read_csv(TABLES / "e2_p0_vs_p3.csv")
    e3 = pd.read_csv(TABLES / "e3_pruning_summary.csv")

    flags = flag_table(sample)
    summary = flag_summary(flags)
    p2, matched = run(sample)
    assert p2["newly_prohibited"].sum() == 0 and matched["newly_prohibited"].sum() == 0, "pruning cannot prohibit"
    table = comparison(p2, matched, e3)
    headline = policy_summary(p2, matched, e3, e2)
    sources, examples = conflict_sources(sample)
    study = case_study(sample) | {"conflict_source_examples": examples}

    flags.to_csv(TABLES / "e4_p2_flags.csv", index=False)
    (TABLES / "e4_flag_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    p2.to_csv(TABLES / "e4_p2_policies.csv", index=False, float_format="%.6f")
    matched.to_csv(TABLES / "e4_matched_by_seed.csv", index=False, float_format="%.6f")
    table.to_csv(TABLES / "e4_matched_comparison.csv", index=False, float_format="%.6f")
    headline.to_csv(TABLES / "policy_summary.csv", index=False, float_format="%.6f")
    sources.to_csv(TABLES / "e4_conflict_sources.csv", index=False)
    draws = gamma_draw_sensitivity()
    draws.to_csv(TABLES / "e4_gamma_draw_sensitivity.csv", index=False, float_format="%.6f")
    (TABLES / "case_study.json").write_text(json.dumps(study, indent=2) + "\n")
    plot(table)

    print("E4: counterfactual policy P2 against matched random pruning (synthetic; rates over N = pairs)\n")
    print("Flip test, over intermediate decision occurrences")
    print(json.dumps(summary, indent=2))
    print("\nP2 against P0")
    print(p2[[
        "gamma_size", "policy", "pairs", "D_P", "newly_permitted", "newly_prohibited", "retained_share",
        "retained_contested_share",
    ]].to_string(index=False, float_format="%.4f"))
    print("\nP2 against per-Gamma matched P1 (newly permitted rate; mean over seeds)")
    print(table[[
        "gamma_size", "policy", "p2_newly_permitted_rate", "matched_contested_rate_mean", "matched_all_rate_mean",
        "matched_all_contested_share", "matched_contested_differs_from_p2_rate", "p1_curve_at_same_retention",
        "opposing_intermediates_per_prohibited_pair",
    ]].to_string(index=False, float_format="%.4f"))
    print("\nWhat opposes the candidate, |Gamma| = 1, over pairs prohibited under P0")
    print(sources.to_string(index=False))
    print("\nD_P across four draws of the sampled Gamma sizes")
    spread = draws.groupby(["gamma_size", "policy"])["D_P"].agg(["min", "max"])
    print(spread.assign(spread=spread["max"] - spread["min"]).to_string(float_format="%.4f"))
    print("\nCase study")
    for key in ("c6_against_c1", "c1_against_c6", "c7_against_c6"):
        row = study[key]
        print(
            f"  {row['candidate']} against {{{', '.join(row['gamma'])}}}: P0 {row['P0_permitted']}, "
            f"P2-exists {row['P2_exists_permitted']}, P2-all {row['P2_all_permitted']}, P3 {row['P3_permitted']}"
        )
        for text in row["P0_witness"] + row["P3_witness"]:
            print(f"    {text}")
    example = study["p1_against_p2"]
    print(f"\nEvery matched P1 draw on {{{', '.join(example['gamma'])}}} against {example['candidate']}")
    for row in example["matched_p1"]:
        print(f"  drop {', '.join(row['dropped'])}: {'permitted' if row['permitted'] else 'not permitted'}")
        for text in row["witness"]:
            print(f"    {text}")
    print(f"\nWrote {FIGURE}")


if __name__ == "__main__":
    main()
