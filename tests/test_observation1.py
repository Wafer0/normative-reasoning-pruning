import json

from experiments import reproduce
from src.consistency import check_consistency, consistent, permitted
from src.flatten import flatten_case, flatten_case_base, flatten_hierarchy
from src.hierarchy import FIXTURES
from src.opinion import load_cases


def flat(cases, h, *labels):
    return flatten_case_base([cases[label] for label in labels], h)


def test_c1_c2_hierarchical_inconsistent_flattened_consistent(cases, h, flat_h):
    assert consistent([cases["c1"]], h)
    assert not consistent([cases["c1"], cases["c2"]], h)
    assert consistent(flat(cases, h, "c1", "c2"), flat_h)


def test_c6_c7_hierarchical_consistent_flattened_inconsistent(cases, h, flat_h):
    assert consistent([cases["c6"]], h)
    assert consistent([cases["c6"], cases["c7"]], h)
    assert not consistent(flat(cases, h, "c6", "c7"), flat_h)


def test_observation1_as_permission(cases, h, flat_h):
    c1, c2, c6, c7 = (cases[label] for label in ("c1", "c2", "c6", "c7"))
    assert not permitted([c1], c2, h)
    assert permitted(flat(cases, h, "c1"), flatten_case(c2, h), flat_h)
    assert permitted([c6], c7, h)
    assert not permitted(flat(cases, h, "c6"), flatten_case(c7, h), flat_h)


def test_c1_c2_witness_p7(cases, h):
    (conflict,) = check_consistency([cases["c1"], cases["c2"]], h)["conflicts"]
    assert conflict["reasons"] == {"pi": ["q"], "delta": ["r_prime"]}
    assert "d4" in conflict["text"] and "d8" in conflict["text"]


def test_c6_c7_witness_p9(cases, h, flat_h):
    (conflict,) = check_consistency(flat(cases, h, "c6", "c7"), flat_h)["conflicts"]
    assert conflict["concern"] == "pi/delta"
    assert conflict["reasons"] == {"pi": ["f1"], "delta": ["f5"]}
    assert "d21'" in conflict["text"] and "d25'" in conflict["text"]


def test_report_has_witness_for_each_inconsistent_base():
    report = reproduce.build_report()
    assert report["all_pass"] is True
    rows = report["consistency"]
    assert sum(row["observed"] == "inconsistent" for row in rows) == 2
    for row in rows:
        assert bool(row["conflicts"]) == (row["observed"] == "inconsistent")


def test_main_writes_valid_json(tmp_path, monkeypatch, capsys):
    target = tmp_path / "tables" / "reproduction.json"
    monkeypatch.setattr(reproduce, "OUTPUT", target)
    assert reproduce.main() == 0
    assert json.loads(target.read_text())["all_pass"] is True
    assert "REPRODUCED" in capsys.readouterr().out


def test_report_fails_on_wrong_expected_value(monkeypatch):
    original = reproduce.consistency_record
    monkeypatch.setattr(
        reproduce,
        "consistency_record",
        lambda ids, setting, cases, h, expected: original(ids, setting, cases, h, not expected),
    )
    assert reproduce.build_report()["all_pass"] is False


def test_observation1_holds_under_earlier_links(earlier_h):
    """An earlier transcription of Figure 3 breaks p.4 but gives the same statuses and flat premises."""
    flat_h = flatten_hierarchy(earlier_h)
    cases = {
        **load_cases(FIXTURES / "observation1_part1.json", earlier_h),
        **load_cases(FIXTURES / "observation1_part2.json", earlier_h),
    }
    assert not consistent([cases["c1"], cases["c2"]], earlier_h)
    assert consistent(flat(cases, earlier_h, "c1", "c2"), flat_h)
    assert consistent([cases["c6"], cases["c7"]], earlier_h)
    assert not consistent(flat(cases, earlier_h, "c6", "c7"), flat_h)
    premises = {k: flatten_case(c, earlier_h).opinion.final.rule.premise for k, c in cases.items()}
    assert premises == {"c1": {"f1"}, "c2": {"f6"}, "c6": {"f1"}, "c7": {"f5"}}
