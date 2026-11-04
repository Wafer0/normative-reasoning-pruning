"""E3: random pruning (P1) of intermediate decisions at fixed fractions over fixed seeds.

One shuffle per Gamma per seed, so the pruned sets nest across fractions.
"""

import random
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.generation import CONFIG, RESULTS, load_sample
from src.pruning import count_retention, prohibited, pruned_count, rates, record, sweep_inputs

TABLES = RESULTS / "tables"
FIGURE = RESULTS / "figures" / "figure_b_pruning_sensitivity.png"


def save(fig, path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight")


def run(sample, seeds=CONFIG["seeds"], fractions=CONFIG["pruning_fractions"]) -> pd.DataFrame:
    inputs = {size: sweep_inputs(sample, gammas) for size, gammas in sample.gammas.items()}
    rows = []
    for seed in seeds:
        rng = random.Random(seed)
        for size, gammas in inputs.items():
            tallies = {f: Counter() for f in fractions}
            for valid, full, final, pool in gammas:
                order = rng.sample(pool, len(pool))
                for f, t in tallies.items():
                    kept = order[pruned_count(f, len(order)):]
                    record(t, valid, full, final | prohibited(mask for mask, _ in kept))
                    count_retention(t, pool, kept)
            rows += [{"gamma_size": size, "requested_pruning": f, "seed": seed, **rates(t)} for f, t in tallies.items()]
    df = pd.DataFrame(rows)
    df["retained_share"] = df["retained_intermediate"] / df["eligible_intermediate"]
    df["retained_contested_share"] = df["retained_contested"] / df["eligible_contested"]
    return df


def full_pruning_against_p3(sample) -> pd.DataFrame:
    """Count pairs where P1 at 100%, which keeps the final decisions, differs from P3, which replaces them."""
    rows = []
    for size, gammas in sample.gammas.items():
        differs = pairs = 0
        for g, (valid, _, final, _) in zip(gammas, sweep_inputs(sample, gammas)):
            pairs += valid.bit_count()
            differs += ((final ^ sample.prohibited_p3(g)) & valid).bit_count()
        rows.append({"gamma_size": size, "pairs": pairs, "p1_full_pruning_differs_from_p3": differs, "rate": differs / pairs})
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Mean and spread across seeds. The counts behind each row are the same N for every seed."""
    grouped = df.groupby(["gamma_size", "requested_pruning"])
    summary = grouped.agg(
        seeds=("seed", "nunique"),
        pairs=("pairs", "first"),
        p0_prohibited=("p0_prohibited", "first"),
        eligible_intermediate=("eligible_intermediate", "first"),
        eligible_contested=("eligible_contested", "first"),
        achieved_pruning=("retained_share", lambda s: 1 - s.mean()),
        retained_share=("retained_share", "mean"),
        retained_contested_share=("retained_contested_share", "mean"),
        retained_contested_share_min=("retained_contested_share", "min"),
        retained_contested_share_max=("retained_contested_share", "max"),
        D_P_mean=("D_P", "mean"),
        D_P_sd=("D_P", "std"),
        D_P_min=("D_P", "min"),
        D_P_max=("D_P", "max"),
        newly_permitted_mean=("newly_permitted", "mean"),
        newly_prohibited_max=("newly_prohibited", "max"),
    )
    return summary.reset_index()


def plot(summary: pd.DataFrame) -> None:
    sizes = summary.groupby("gamma_size")["pairs"].first()
    colors = plt.get_cmap("viridis")
    fig, ax = plt.subplots(figsize=(7.5, 4.6), layout="constrained")
    for i, (size, part) in enumerate(summary.groupby("gamma_size")):
        part = part.sort_values("retained_share")
        y = part["D_P_mean"] * 100
        spread = [y - part["D_P_min"] * 100, part["D_P_max"] * 100 - y]
        ax.errorbar(
            part["retained_share"] * 100, y, yerr=spread, color=colors(i / len(sizes)), marker="o",
            markersize=5, linewidth=2, capsize=3, label=f"|Γ| = {size}",
        )
        ax.annotate(
            f"|Γ| = {size}", (0, y.iloc[0]), xytext=(-6, 0), textcoords="offset points", ha="right",
            va="center", fontsize=9,
        )
    ax.set_xlabel("Intermediate decisions kept binding (%, achieved, mean over seeds)")
    ax.set_ylabel("Disagreement with P0, D_P (% of evaluated pairs)")
    ax.set_xlim(-10, 102)
    ax.set_ylim(bottom=0)
    ax.grid(True)
    ax.legend(loc="upper right")
    ax.set_title("P1: disagreement with P0 by intermediate decisions kept binding")
    n = ", ".join(f"{size}: {pairs:,}" for size, pairs in sizes.items())
    note = (
        f"Synthetic sample, Figure 3 hierarchy only. N evaluated pairs by |Γ| = {n}.\n"
        f"Whiskers: min-max over {int(summary['seeds'].max())} seeds."
    )
    fig.text(0.01, -0.01, note, fontsize=8.5, va="top")
    save(fig, FIGURE)


def main():
    sample = load_sample()
    df = run(sample)
    assert df["newly_prohibited"].sum() == 0, "pruning cannot prohibit: the monotonicity invariant failed"
    summary = summarize(df)
    df.to_csv(TABLES / "e3_pruning_by_seed.csv", index=False, float_format="%.6f")
    summary.to_csv(TABLES / "e3_pruning_summary.csv", index=False, float_format="%.6f")
    against_p3 = full_pruning_against_p3(sample)
    against_p3.to_csv(TABLES / "e3_p1_full_pruning_vs_p3.csv", index=False, float_format="%.6f")
    plot(summary)

    print("E3: random pruning sensitivity, P1 against P0 (synthetic; rates over N = pairs)\n")
    shown = summary[[
        "gamma_size", "pairs", "requested_pruning", "achieved_pruning", "retained_contested_share",
        "D_P_mean", "D_P_sd", "D_P_min", "D_P_max", "newly_prohibited_max",
    ]]
    print(shown.to_string(index=False, float_format="%.4f"))
    print("\nP1 at 100% is not P3: pairs where the two differ")
    print(against_p3.to_string(index=False, float_format="%.4f"))
    print(f"\nSeeds {CONFIG['seeds']}. Wrote {FIGURE}")


if __name__ == "__main__":
    main()
