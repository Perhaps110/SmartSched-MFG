"""针对仓库评审中发现的高风险错误保留最小反例。"""
from dataclasses import replace

import pytest
from ortools.sat.python import cp_model

from smartsched.dynamic import Breakdown, reschedule
from smartsched.exceptions import DataFormatError, InstanceError
from smartsched.experiments import resolve_dataset, run_experiment, save_experiment, verify_archive
from smartsched.models import Instance, Job, Machine, Objective, Operation, UnavailableInterval
from smartsched.scheduling.cpsat import _certificate
from smartsched.scheduling.encoding import Encoding, FastEvaluator
from smartsched.scheduling.moves import extract_critical_path
from smartsched.scheduling.nsga2 import NSGA2Scheduler
from smartsched.scheduling.registry import create_algorithm
from smartsched.statistics import hypervolume_2d, igd, paired_comparisons
from smartsched.validator import validate_result


def test_tolerance_is_not_a_proof():
    assert _certificate(cp_model.OPTIMAL, 67, 47) == (False, 20 / 67)
    assert _certificate(cp_model.OPTIMAL, 55, 55) == (True, 0)
    assert not _certificate(cp_model.FEASIBLE, 55, 55)[0]
    result = create_algorithm("CP-SAT").solve(resolve_dataset("ft06"), relative_gap_limit=0.5)
    meta = result.solver_metadata
    assert meta["best_bound"] <= 55 <= result.objective_value
    assert result.proven_optimal == (meta["relative_gap"] == 0 and meta["status"] == "OPTIMAL")
    if result.proven_optimal:
        assert result.objective_value == 55


@pytest.mark.parametrize("name", ["EDD", "FCFS", "GA", "SA", "TS", "Hybrid GA+TS", "CP-SAT"])
def test_incomplete_dates_are_not_zero(case1, name):
    instance = replace(case1, jobs=(replace(case1.jobs[0], due_date=None), *case1.jobs[1:]))
    with pytest.raises(InstanceError, match="交期"):
        create_algorithm(name).solve(instance, objective=(
            Objective.MAKESPAN if name == "EDD" else Objective.WEIGHTED_TARDINESS))
    with pytest.raises(InstanceError, match="交期"):
        NSGA2Scheduler().solve(instance, objectives=[Objective.MAKESPAN, Objective.TOTAL_TARDINESS])


def test_history_only_uses_observed_values():
    result = create_algorithm("Hybrid GA+TS").solve(
        resolve_dataset("mk01"), seed=0, population_size=6, generations=1, ts_iterations=50)
    first = next(p for p in result.history if p.note == "tabu phase")
    assert first.best_value == result.solver_metadata["ga_objective"]
    assert result.history[-1].best_value == result.objective_value
    for a, b in zip(result.history, result.history[1:]):
        assert a.step < b.step and a.best_value >= b.best_value


def test_critical_block_ends_at_calendar_gap():
    jobs = tuple(Job(j, (Operation(j, j, 0, "cut", {"M": t}),)) for j, t in [("A", 2), ("B", 3)])
    instance = Instance("gap", jobs, (Machine("M", unavailable=(UnavailableInterval(3, 10),)),))
    assert extract_critical_path(FastEvaluator(instance), Encoding((0, 1), ("M", "M"))) == (
        [1], [[1]], 13)


def test_repeated_breakdown_and_past_due_backlog():
    job = Job("J", (Operation("X", "J", 0, "cut", {"M": 10}),
                    Operation("Y", "J", 1, "test", {"M": 1})), due_date=8)
    instance = Instance("resume", (job,), (Machine("M"),))
    rule = create_algorithm("EDD")
    base = rule.solve(instance)
    first = reschedule(instance, base.schedule, 5, rule, policy="resume",
                       breakdowns=[Breakdown("M", 5, 9)])
    assert first.metrics.total_tardiness == 7
    assert first.fragments["X"][0] == "X"
    for t, window in [(7, (7, 11)), (12, (12, 14))]:
        first = reschedule(first.effective_instance, first.schedule, t, rule, policy="resume",
                           breakdowns=[Breakdown("M", *window)])
    entries = sorted(first.schedule.entries, key=lambda e: e.start)
    assert [(e.start, e.end) for e in entries] == [(0, 5), (11, 12), (14, 18), (18, 19)]
    assert first.metrics.total_processing_time == 11
    assert first.metrics.total_tardiness == 11
    assert validate_result(first.effective_instance, first.schedule,
                           metrics_summary=first.metrics.audit_values()).is_feasible


def test_experiment_audit_and_paired_statistics(tmp_path):
    skipped = run_experiment(["case1"], ["FCFS"], seeds=[1], validate=False)
    assert skipped.runs.validation_status.tolist() == ["not_run"]
    assert skipped.runs.validation_ok.isna().all()
    with pytest.raises(ValueError):
        paired_comparisons(skipped.runs)
    output = run_experiment(["case1"], ["GA", "SA", "TS", "Hybrid GA+TS"],
                            seeds=[0, 1], max_evaluations=100, time_limit=5)
    assert output.runs.evaluations.tolist() == [100] * 8
    comparisons = paired_comparisons(output.runs)
    assert len(comparisons) == 6
    assert (comparisons.p_holm >= comparisons.p_raw).all()
    path = save_experiment(output, tmp_path)
    assert verify_archive(path) == 8
    (path / "runs.csv").write_text("invalid")
    with pytest.raises(DataFormatError):
        verify_archive(path)


def test_pareto_indicators():
    points = [[2, 1], [1, 2], [2, 2], [2, 1]]
    assert hypervolume_2d(points, [3, 3]) == 3
    assert igd(points, [[1, 2], [2, 3]]) == 0.5
    with pytest.raises(ValueError):
        hypervolume_2d(points, [1, 1])
