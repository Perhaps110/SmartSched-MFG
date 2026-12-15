from __future__ import annotations

from pathlib import Path

import pytest

from smartsched.benchmark import (
    available_benchmarks,
    benchmark_entry,
    load_benchmark,
    load_fjsplib_text,
    load_jsp_text,
    load_manifest,
    parse_scheduleopt_json,
)
from smartsched.dataio import (
    export_excel,
    instance_from_csv_text,
    instance_from_dict,
    instance_to_json,
    load_excel,
    load_instance,
    operations_to_csv,
    save_json,
    save_operations_csv,
    schedule_to_csv,
)
from smartsched.exceptions import DataFormatError
from smartsched.scheduling.dispatch import DispatchRuleScheduler


def test_json_roundtrip_preserves_full_instance(case2) -> None:
    payload = instance_to_json(case2)
    restored = instance_from_dict(__import__("json").loads(payload))
    assert restored.to_dict() == case2.to_dict()
    assert restored.setup_time("A", "B") == 2
    assert restored.machine_index["G1"].unavailable[0].reason == "计划保养"


def test_json_file_roundtrip(tmp_path: Path, case2) -> None:
    path = tmp_path / "case2.json"
    save_json(case2, path)
    restored = load_instance(path)
    assert restored.to_dict() == case2.to_dict()
    with pytest.raises(DataFormatError):
        instance_from_dict({"schema": "wrong"})
    with pytest.raises(DataFormatError):
        instance_from_dict({"name": "bad"})


def test_flat_csv_roundtrip(case2) -> None:
    text = operations_to_csv(case2)
    restored = instance_from_csv_text(text, name="csv")
    assert restored.num_jobs == case2.num_jobs
    assert restored.num_machines == case2.num_machines
    assert restored.num_operations == case2.num_operations
    # CSV explicitly does not carry changeover matrix or downtime.
    assert restored.setup_times == {}
    assert all(not machine.unavailable for machine in restored.machines)
    assert restored.operation_index["J1-00"].processing_times == {
        "L1": 6,
        "MC1": 7,
    }
    assert restored.due_dates_present
    with pytest.raises(DataFormatError):
        instance_from_csv_text("job_id,operation_id\nJ1,O1\n")


def test_csv_file_roundtrip(tmp_path: Path, case1) -> None:
    path = tmp_path / "case1.csv"
    save_operations_csv(case1, path)
    restored = load_instance(path)
    assert restored.num_operations == case1.num_operations


def test_excel_roundtrip(tmp_path: Path, case2) -> None:
    path = tmp_path / "case2.xlsx"
    export_excel(case2, path)
    restored = load_excel(path)
    assert restored.to_dict() == case2.to_dict()


def test_schedule_csv(case1) -> None:
    result = DispatchRuleScheduler("MWKR").solve(case1)
    text = schedule_to_csv(case1, result.schedule)
    assert "operation_id" in text
    assert "setup_gap_before" in text
    assert "J1-00" in text
    assert text.count("\n") == 10


def test_benchmark_manifest_and_license() -> None:
    manifest = load_manifest()
    assert manifest["license"] == "CC-BY-SA-4.0"
    assert manifest["source_commit"]
    entries = available_benchmarks()
    assert len(entries) >= 10
    for entry in entries:
        assert entry["source_url"].startswith("https://github.com/")
        assert entry["license"] == "CC-BY-SA-4.0"
        assert entry["best_known_makespan"] is not None
        assert entry["reference_type"] in {"known_optimum", "best_known"}
        assert benchmark_entry(entry["name"])["name"] == entry["name"]
        assert load_benchmark(entry["name"]).num_operations > 0
    with pytest.raises(KeyError):
        benchmark_entry("no-such-benchmark")


def test_jsp_text_parser() -> None:
    text = "2 2\n0 3 1 2\n1 1 0 4\n"
    instance = load_jsp_text(text, name="tiny")
    assert instance.num_jobs == 2
    assert instance.num_machines == 2
    assert instance.operation_index["J0-O1"].processing_times == {"M1": 2}
    with pytest.raises(DataFormatError):
        load_jsp_text("bad")


def test_fjsplib_text_parser() -> None:
    text = "2 2 1\n2 2 0 3 1 4 1 0 2\n1 2 0 2 1 5\n"
    instance = load_fjsplib_text(text, name="tiny-fjsp")
    assert instance.num_jobs == 2
    assert instance.operation_index["J0-O0"].processing_times == {"M0": 3, "M1": 4}
    assert instance.operation_index["J0-O1"].processing_times == {"M0": 2}


def test_parse_scheduleopt_json_rejects_unknown() -> None:
    with pytest.raises(DataFormatError):
        parse_scheduleopt_json({"operations": []})
