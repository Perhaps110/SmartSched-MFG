"""对数值边界、解码、非支配分层和归档交叉核对的回归测试。"""

from dataclasses import replace

import pandas as pd
import pytest

from smartsched.editing import apply_order_edits
from smartsched.exceptions import DataFormatError, InstanceError
from smartsched.experiments import run_experiment, save_experiment, verify_archive
from smartsched.metrics import compute_metrics, setup_gap_before
from smartsched.models import Instance, Job, Machine, Objective, Operation, UnavailableInterval
from smartsched.scheduling.encoding import Encoding, FastEvaluator, decode
from smartsched.scheduling.nsga2 import _fast_non_dominated_sort, _Individual
from smartsched.validator import validate_result


@pytest.mark.parametrize("bad", [True, 0.5, float("nan"), float("inf")])
def test_domain_rejects_non_integer_parameters(case1, bad):
    job = case1.jobs[0]
    for obj, field in (
        (job, "release_time"), (job, "priority"), (job, "due_date"),
        (job.operations[0], "sequence"), (case1.machines[0], "available_from"),
        (UnavailableInterval(0, 4), "start"),
    ):
        with pytest.raises(InstanceError):
            replace(obj, **{field: bad})


def test_editor_rejects_boolean_priorities(case1):
    rows = [
        dict(job_id=j.id, job_name=j.name, release_time=0, priority=True, due_date=j.due_date)
        for j in case1.jobs
    ]
    with pytest.raises(InstanceError, match="priority"):
        apply_order_edits(case1, pd.DataFrame(rows))


@pytest.mark.parametrize(("setup", "start"), [(0, 3), (1, 8)])
def test_exact_fit_before_an_operation(setup, start):
    jobs = tuple(
        Job(key, (Operation(key, key, 0, key, {"M": length}, key),), release_time=t)
        for key, length, t in (("A", 2, 6), ("B", 3, 3))
    )
    instance = Instance("边界", jobs, (Machine("M"),), setup_times={("B", "A"): setup})
    encoding = Encoding((0, 1), ("M", "M"))
    schedule = decode(instance, encoding, active=True)
    assert schedule.entry_by_operation()["B"].start == start
    assert FastEvaluator(instance).decode_detailed(encoding).starts == (6, start)
    assert validate_result(
        instance, schedule, metrics_summary=compute_metrics(instance, schedule).audit_values()
    ).is_feasible


def test_metrics_and_audit_build_constant_number_of_indexes(case1, case1_optimal_schedule, monkeypatch):
    accesses = 0
    original = Instance.operation_index

    @property
    def tracked(self):
        nonlocal accesses
        accesses += 1
        return original.fget(self)

    monkeypatch.setattr(Instance, "operation_index", tracked)
    schedule = case1_optimal_schedule
    metrics = compute_metrics(case1, schedule)
    assert sum(setup_gap_before(case1, schedule).values()) == metrics.total_required_setup_time
    assert validate_result(case1, schedule, metrics_summary=metrics.audit_values()).is_feasible
    assert accesses <= 4


def test_pareto_ties_and_dominance_preserve_front_order():
    points = [(4, 4), (2, 2), (1, 3), (2, 2), (2, 4), (3, 1), (3, 2), (3, 4)]
    population = [_Individual(Encoding((i,), ()), pair) for i, pair in enumerate(points)]
    fronts = _fast_non_dominated_sort(population)
    assert [[p.encoding.os[0] for p in f] for f in fronts] == [[1, 2, 3, 5], [4, 6], [7], [0]]
    assert all(p.rank == i for i, front in enumerate(fronts) for p in front)


@pytest.mark.parametrize("fault", ["duplicate", "metric", "objective", "status", "budget"])
def test_archive_rejects_inconsistent_records_even_if_saved_together(tmp_path, fault):
    output = run_experiment(["case1"], ["MWKR"], seeds=[0, 1])
    if fault == "duplicate":
        output.runs.loc[1, "seed"] = output.records[1]["seed"] = 0
    elif fault == "metric":
        output.runs.loc[1, "total_completion_time"] += 1
    elif fault == "objective":
        output.runs["objective"] = Objective.TOTAL_COMPLETION.value
    elif fault == "budget":
        output.runs["time_limit_seconds"] = 3.0
    else:
        output.records[1]["validation_status"] = "not_run"
    with pytest.raises(DataFormatError):
        verify_archive(save_experiment(output, tmp_path))


def test_budget_failure_is_not_a_verified_run(tmp_path):
    output = run_experiment(
        ["case1"], ["GA"], seeds=[0], max_evaluations=200,
        parameters={"GA": {"generations": 1, "population_size": 5}},
    )
    assert output.runs.loc[0, "validation_status"] == "passed"
    assert output.metadata["error_runs"] == 1
    assert output.metadata["verified_runs"] == 0
    assert verify_archive(save_experiment(output, tmp_path)) == 0


def test_unvalidated_archive_can_be_read_but_does_not_count(tmp_path):
    output = run_experiment(["case1"], ["MWKR"], seeds=[0], validate=False)
    assert verify_archive(save_experiment(output, tmp_path)) == 0
