"""Reproduce both parts of Observation 1 and write results/tables/reproduction.json."""

import csv
import json
import sys
from pathlib import Path

from src.consistency import check_consistency, permitted
from src.flatten import flatten_case, flatten_case_base, flatten_hierarchy
from src.hierarchy import FIXTURES, load_hierarchy
from src.models import fmt
from src.opinion import fact_situations, load_cases

OUTPUT = Path(__file__).resolve().parents[1] / "results" / "tables" / "reproduction.json"
PARTS = (FIXTURES / "observation1_part1.json", FIXTURES / "observation1_part2.json")


def status(is_consistent: bool) -> str:
    return "consistent" if is_consistent else "inconsistent"


def case_record(case, h, expected_premise: list[str]) -> dict:
    observed = sorted(flatten_case(case, h).opinion.final.rule.premise)
    return {
        "facts": sorted(case.facts),
        "outcome": case.outcome,
        "fact_situations": [sorted(y) for y in fact_situations(case)],
        "resolutions": [
            [{"decision": d.label, "rule": str(d.rule)} for d in sorted(resolve, key=lambda d: d.label)]
            for resolve in case.opinion.resolutions
        ],
        "flat_premise": {
            "expected": expected_premise,
            "observed": observed,
            "pass": observed == expected_premise,
        },
    }


def consistency_record(ids, setting, cases, h, expected: bool) -> dict:
    result = check_consistency(cases, h)
    return {
        "cases": ids,
        "setting": setting,
        "expected": status(expected),
        "observed": status(result["is_consistent"]),
        "pass": result["is_consistent"] == expected,
        "conflicts": result["conflicts"],
    }


def build_report() -> dict:
    h = load_hierarchy(FIXTURES / "figure3.json")
    flat_h = flatten_hierarchy(h)
    report = {
        "source": "Canavotto & Horty, ICAIL 2023, Section 5, Observation 1",
        "hierarchy": {
            "links": sorted(h.links),
            "degrees": {c[0]: h.degree(c[0]) for c in h.concerns},
            "flattened_links": sorted(flat_h.links),
        },
        "cases": {},
        "consistency": [],
        "permission": [],
    }
    for part in PARTS:
        expected = json.loads(part.read_text())["expected"]
        cases = load_cases(part, h)
        for label, case in cases.items():
            report["cases"][label] = case_record(case, h, expected["flat_premises"][label])
        for row in expected["consistency"]:
            chosen = [cases[label] for label in row["cases"]]
            flat = flatten_case_base(chosen, h)
            report["consistency"].append(consistency_record(row["cases"], "hierarchical", chosen, h, row["hierarchical"]))
            report["consistency"].append(consistency_record(row["cases"], "flattened", flat, flat_h, row["flattened"]))
        background, candidate = cases.values()
        report["permission"].append({
            "background": [background.label],
            "candidate": candidate.label,
            "hierarchical": permitted([background], candidate, h),
            "flattened": permitted(flatten_case_base([background], h), flatten_case(candidate, h), flat_h),
        })
    report["all_pass"] = all(c["flat_premise"]["pass"] for c in report["cases"].values()) and all(
        row["pass"] for row in report["consistency"]
    )
    return report


def verdict(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def write_table_a(report: dict) -> None:
    rows = {}
    for row in report["consistency"]:
        rows.setdefault("+".join(row["cases"]), {})[row["setting"]] = row
    with OUTPUT.with_name("table_a_reproduction.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["cases", "expected_full", "observed_full", "expected_flat", "observed_flat", "result"])
        for cases, setting in rows.items():
            full, flat = setting["hierarchical"], setting["flattened"]
            writer.writerow([
                cases, full["expected"], full["observed"], flat["expected"], flat["observed"],
                verdict(full["pass"] and flat["pass"]),
            ])


def print_report(report: dict) -> None:
    print("Observation 1 reproduction (Canavotto & Horty, ICAIL 2023, Section 5)\n")
    print("Flat premises")
    print(f"  {'case':<6}{'outcome':<9}{'expected':<10}{'observed':<10}result")
    for label, case in report["cases"].items():
        premise = case["flat_premise"]
        print(
            f"  {label:<6}{case['outcome']:<9}{fmt(premise['expected']):<10}"
            f"{fmt(premise['observed']):<10}{verdict(premise['pass'])}"
        )
    print("\nConsistency")
    print(f"  {'cases':<9}{'setting':<14}{'expected':<14}{'observed':<14}result")
    for row in report["consistency"]:
        print(
            f"  {'+'.join(row['cases']):<9}{row['setting']:<14}{row['expected']:<14}"
            f"{row['observed']:<14}{verdict(row['pass'])}"
        )
    print("\nPermission (Def 10)")
    for row in report["permission"]:
        print(
            f"  {row['candidate']} against {{{', '.join(row['background'])}}}: "
            f"hierarchical {'permitted' if row['hierarchical'] else 'not permitted'}, "
            f"flattened {'permitted' if row['flattened'] else 'not permitted'}"
        )
    print("\nConflict witnesses")
    for row in report["consistency"]:
        for conflict in row["conflicts"]:
            print(f"  {'+'.join(row['cases'])} {row['setting']}: {conflict['text']}")
    print(f"\nWrote {OUTPUT} and table_a_reproduction.csv")
    print(f"Observation 1: {'REPRODUCED' if report['all_pass'] else 'NOT REPRODUCED'}")


def main() -> int:
    report = build_report()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n")
    write_table_a(report)
    print_report(report)
    return 0 if report["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
