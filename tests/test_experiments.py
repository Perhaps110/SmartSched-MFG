from __future__ import annotations

import json
from pathlib import Path

from smartsched.experiments import (
    load_config,
    resolve_dataset,
    run_config,
    run_experiment,
    save_experiment,
    summarize_runs,
)
from smartsched.models import Objective


def test_experiment_records_and_reference(case1) -> None:
    output = run_experiment(
        ["ft06", "case1"],
        ["FCFS", "CP-SAT"],
        objective=Objective.MAKESPAN,
        time_limit=2,
        seeds=[0, 1],
        validate=True,
    )
    assert len(output.runs) == 8
    assert (output.runs["status"] == "error").sum() == 0
    assert set(output.summary.columns) >= {
        "best",
        "worst",
        "mean",
        "std",
        "mean_runtime_seconds",
        "relative_deviation_best_percent",
    }
    ft = output.runs[output.runs["dataset"] == "ft06"]
    assert (ft["reference_value"] == 55).all()
    assert set(ft["reference_type"]) == {"known_optimum"}
    assert output.metadata["validation_enabled"] is True
    assert output.metadata["error_runs"] == 0
    assert resolve_dataset("case1").name == case1.name


def test_experiment_config_and_save(tmp_path: Path) -> None:
    config = {
        "name": "tiny",
        "datasets": ["case1"],
        "algorithms": ["FCFS", "MWKR"],
        "objective": "makespan",
        "time_limit": 1,
        "seeds": [0],
    }
    output = run_config(config)
    assert len(output.runs) == 2
    folder = save_experiment(output, tmp_path, name="tiny")
    assert (folder / "runs.csv").exists()
    assert (folder / "summary.csv").exists()
    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["time_limit_seconds"] == 1
    assert "packages" in metadata
    with (tmp_path / "config.json").open("w", encoding="utf-8") as handle:
        json.dump(config, handle)
    assert load_config(tmp_path / "config.json")["algorithms"] == ["FCFS", "MWKR"]


def test_summarize_runs_handles_error_only_group() -> None:
    import pandas as pd

    frame = pd.DataFrame(
        [
            {
                "dataset": "x",
                "algorithm": "A",
                "status": "error",
                "objective_value": float("nan"),
                "runtime_seconds": 1.0,
                "reference_value": float("nan"),
                "reference_type": "best_found_in_experiment",
            }
        ]
    )
    summary = summarize_runs(frame)
    assert summary.iloc[0]["valid_runs"] == 0
    assert pd.isna(summary.iloc[0]["best"])
