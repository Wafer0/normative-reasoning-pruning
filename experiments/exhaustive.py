"""E2: exhaustive Figure 3 evaluation. Builds and exports the sample all later experiments read.

Times go to results/runtime only, so rerunning leaves results/tables unchanged.
"""

import json
import platform
import random
import statistics
from collections import Counter
from importlib.metadata import version
from itertools import combinations
from time import perf_counter_ns

import pandas as pd

from src.consistency import permitted
from src.generation import CONFIG, RESULTS, build_sample, export_sample, load_sample
from src.pruning import rates, record

TABLES = RESULTS / "tables"
RUNTIME = RESULTS / "runtime"


def stage_rows(sample) -> list[dict]:
    return [{"gamma_size": int(size), **row} for size, row in sample.stages["gamma_sizes"].items()]


def compare_p0_p3(sample) -> list[dict]:
    rows = []
    for size, gammas in sample.gammas.items():
        t = Counter()
        for g in gammas:
            record(t, sample.candidates(g), sample.prohibited_p0(g), sample.prohibited_p3(g))
        rows.append({
            "gamma_size": size,
            "sampling": sample.stages["gamma_sizes"][str(size)]["sampling"],
            "policy": "P3",
            "p0_prohibited_rate": t["p0_prohibited"] / t["pairs"],
            **rates(t),
        })
    return rows


def observation1_census(sample) -> list[dict]:
    """Status of every two-case Gamma, full against flattened."""
    cells = Counter(
        (sample.consistent(g, sample.conflicts), sample.consistent(g, sample.flat_conflicts))
        for g in combinations(range(len(sample.cases)), 2)
    )
    status = {True: "consistent", False: "inconsistent"}
    return [{"full": status[a], "flattened": status[b], "gammas": n} for (a, b), n in sorted(cells.items(), reverse=True)]


def time_checks(sample) -> pd.DataFrame:
    rng = random.Random(CONFIG["sample_seed"])
    rows = []
    for size, gammas in sample.gammas.items():
        for _ in range(CONFIG["timed_pairs_per_gamma_size"]):
            g = rng.choice(gammas)
            i = rng.choice([i for i in range(len(sample.cases)) if i not in g])
            for setting, cases, h in (("full", sample.cases, sample.h), ("flattened", sample.flat, sample.flat_h)):
                background = [cases[j] for j in g]
                start = perf_counter_ns()
                permitted(background, cases[i], h)
                rows.append({"gamma_size": size, "setting": setting, "microseconds": (perf_counter_ns() - start) / 1000})
    return pd.DataFrame(rows)


def main():
    export_sample(build_sample())
    sample = load_sample()  # from here on, the exported file is the sample

    TABLES.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RESULTS / "config.json").write_text(json.dumps(CONFIG, indent=2) + "\n")
    funnel = {k: v for k, v in sample.stages.items() if k != "gamma_sizes"}
    (TABLES / "e2_case_funnel.json").write_text(json.dumps(funnel, indent=2) + "\n")
    stages = pd.DataFrame(stage_rows(sample))
    stages.to_csv(TABLES / "e2_gamma_stages.csv", index=False)
    policies = pd.DataFrame(compare_p0_p3(sample))
    policies.to_csv(TABLES / "e2_p0_vs_p3.csv", index=False, float_format="%.6f")
    census = pd.DataFrame(observation1_census(sample))
    census.to_csv(TABLES / "e2_observation1_census.csv", index=False)

    times = time_checks(sample)
    times.to_csv(RUNTIME / "consistency_check_times.csv", index=False, float_format="%.3f")
    timing = times.groupby(["gamma_size", "setting"])["microseconds"].describe(percentiles=[0.1, 0.5, 0.9]).reset_index()
    timing.to_csv(RUNTIME / "consistency_check_summary.csv", index=False, float_format="%.3f")
    packages = {name: version(name) for name in ("numpy", "pandas", "matplotlib", "pytest")}
    environment = {"python": platform.python_version(), "platform": platform.platform(), **packages}
    (RUNTIME / "environment.json").write_text(json.dumps(environment, indent=2) + "\n")

    print("E2: exhaustive Figure 3 evaluation (synthetic)\n")
    print(f"Subsets {funnel['base_subsets']} -> with a case {funnel['situations_with_a_case']}")
    print(f"  without a case: {funnel['situations_without_a_case']}")
    print(
        f"Opinions {funnel['opinions']} -> cases {funnel['cases']} "
        f"({funnel['opinions_without_top_level_outcome']} opinions reach no top-level outcome, "
        f"{funnel['opinions_without_top_level_outcome'] / funnel['opinions']:.1%})\n"
    )
    print("Gammas and pairs per size")
    print(stages[[
        "gamma_size", "sampling", "gammas_examined", "gammas_consistent_p0",
        "gammas_excluded_flat_inconsistent", "gammas_evaluated", "pairs_excluded", "pairs_evaluated",
    ]].to_string(index=False))
    print("\nP3 against P0 on the evaluated pairs (rates over N = pairs)")
    print(policies[[
        "gamma_size", "pairs", "p0_prohibited_rate", "D_P", "newly_permitted_rate", "newly_prohibited_rate",
    ]].to_string(index=False, float_format="%.4f"))
    print("\nEvery two-case Gamma, full against flattened")
    print(census.to_string(index=False))
    medians = times.groupby(["gamma_size", "setting"])["microseconds"].median().unstack()
    print(f"\nConsistency-check time, median microseconds over {CONFIG['timed_pairs_per_gamma_size']} pairs per size")
    print(medians.to_string(float_format="%.1f"))
    print(f"(median of all {len(times)} checks: {statistics.median(times['microseconds']):.1f}; distribution in results/runtime)")


if __name__ == "__main__":
    main()
