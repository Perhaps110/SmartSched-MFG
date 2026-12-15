"""A short, fair, fixed-seed experiment (not the full benchmark report)."""

from __future__ import annotations

from smartsched.experiments import run_experiment
from smartsched.models import Objective


def main() -> None:
    output = run_experiment(
        ["case1", "ft06"],
        ["FCFS", "MWKR", "CP-SAT", "GA"],
        objective=Objective.MAKESPAN,
        time_limit=1.0,
        seeds=[0, 1],
        parameters={"GA": {"population_size": 20, "generations": 40}},
        validate=True,
    )
    print(output.summary.to_string(index=False))
    print("\nraw runs:", len(output.runs), "errors:", output.metadata["error_runs"])
    print("hardware:", output.metadata["platform"])


if __name__ == "__main__":
    main()
