from __future__ import annotations

import json
from pathlib import Path

from smartsched.cli import main
from smartsched.generator import random_instance
from smartsched.scheduling.cpsat import CPSATScheduler
from smartsched.validator import validate_schedule


def test_random_instance_is_reproducible_and_feasible() -> None:
    first = random_instance(
        jobs=5,
        machines=3,
        seed=17,
        release_times=True,
        downtime_probability=0.5,
    )
    second = random_instance(
        jobs=5,
        machines=3,
        seed=17,
        release_times=True,
        downtime_probability=0.5,
    )
    assert first.to_dict() == second.to_dict()
    result = CPSATScheduler().solve(first, time_limit=10, seed=1)
    assert validate_schedule(first, result.schedule).is_feasible


def test_cli_solve_and_validate(tmp_path: Path, capsys) -> None:
    result_path = tmp_path / "result.json"
    schedule_path = tmp_path / "schedule.csv"
    code = main(
        [
            "solve",
            "--instance",
            "case1",
            "--algorithm",
            "CP-SAT",
            "--time-limit",
            "2",
            "--seed",
            "1",
            "--result-json",
            str(result_path),
            "--schedule-csv",
            str(schedule_path),
        ]
    )
    assert code == 0
    assert "optimal" in capsys.readouterr().out
    assert result_path.exists() and schedule_path.exists()
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["validation"]["is_feasible"] is True
    assert main(
        ["validate", "--instance", "case1", "--schedule-json", str(result_path)]
    ) == 0


def test_cli_list_and_reports(tmp_path: Path, capsys) -> None:
    assert main(["list-cases"]) == 0
    assert "case1" in capsys.readouterr().out
    assert main(["list-algorithms"]) == 0
    assert "CP-SAT" in capsys.readouterr().out
    assert main(["list-benchmarks"]) == 0
    assert "ft06" in capsys.readouterr().out


def test_cli_pareto_and_experiment(tmp_path: Path, capsys) -> None:
    pareto_path = tmp_path / "pareto.json"
    assert main(
        [
            "pareto",
            "--instance",
            "case1",
            "--time-limit",
            "2",
            "--seed",
            "0",
            "--population-size",
            "10",
            "--generations",
            "3",
            "--result-json",
            str(pareto_path),
        ]
    ) == 0
    assert "front" in json.loads(pareto_path.read_text(encoding="utf-8"))
    config = {
        "name": "cli-test",
        "datasets": ["case1"],
        "algorithms": ["FCFS"],
        "objective": "makespan",
        "time_limit": 1,
        "seeds": [0],
    }
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    assert main(
        [
            "experiment",
            "--config",
            str(config_path),
            "--output",
            str(tmp_path),
        ]
    ) == 0
    assert list(tmp_path.glob("cli-test-*/summary.csv"))
