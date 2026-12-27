"""固定评价预算时，重放已保存的参数应复现相同的搜索轨迹。"""

import json

import pytest

from smartsched.benchmark import load_benchmark
from smartsched.models import Objective
from smartsched.scheduling.registry import create_algorithm
from smartsched.validator import validate_result


@pytest.mark.parametrize(
    ("name", "options"),
    [
        ("GA", {"population_size": 10, "generations": 20, "stagnant_limit": 1}),
        ("SA", {"iterations": 50}),
        ("SA", {"iterations": 50, "initial_temperature": 2.5}),
        ("Hybrid GA+TS", {"population_size": 6, "generations": 1, "ts_iterations": 1, "ts_tenure": 2}),
    ],
)
def test_replay_recorded_search_parameters(name, options):
    instance = load_benchmark("mk01")
    solver = create_algorithm(name)
    first = solver.solve(instance, seed=1, max_evaluations=80, **options)
    recorded = json.loads(json.dumps(dict(first.parameters), allow_nan=False))
    assert all(recorded[key] == value for key, value in options.items())
    if name == "SA":
        assert recorded["auto_calibrate"] is ("initial_temperature" not in options)
        assert recorded["initial_temperature"] > 0

    recorded["objective"] = Objective(recorded["objective"])
    replay = solver.solve(instance, seed=first.seed, **recorded)
    assert replay.schedule == first.schedule
    assert replay.objective_value == first.objective_value
    assert replay.solver_metadata["phase_evaluations"] == first.solver_metadata["phase_evaluations"]
    assert [(p.step, p.best_value, p.current_value) for p in replay.history] == [
        (p.step, p.best_value, p.current_value) for p in first.history
    ]
    assert validate_result(
        instance,
        replay.schedule,
        objective=replay.objective,
        claimed_value=replay.objective_value,
        metrics_summary=replay.metrics.audit_values(),
    ).is_feasible


@pytest.mark.parametrize("flag", [False, "false"])
def test_sa_rejects_invalid_calibration_settings(case1, flag):
    with pytest.raises(ValueError, match="initial_temperature|auto_calibrate"):
        create_algorithm("SA").solve(case1, auto_calibrate=flag)
