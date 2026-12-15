from __future__ import annotations

import json

from smartsched.cases import case1_instance
from smartsched.experiments import run_experiment
from smartsched.models import Objective
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.scheduling.nsga2 import NSGA2Scheduler
from smartsched.visualization import (
    algorithm_comparison_figure,
    convergence_figure,
    delivery_figure,
    gantt_figure,
    machine_load_figure,
    pareto_front_figure,
    playback_figure,
    route_matrix_figure,
    utilization_heatmap_figure,
    wip_figure,
)


def test_all_plotly_figures_serialize(case1, case1_optimal_schedule) -> None:
    result = DispatchRuleScheduler("MWKR").solve(case1)
    instance = case1_instance()
    figures = [
        gantt_figure(instance, case1_optimal_schedule),
        machine_load_figure(instance, result.metrics),
        utilization_heatmap_figure(instance, case1_optimal_schedule, bucket_size=5),
        convergence_figure(result),
        delivery_figure(instance, result.metrics),
        route_matrix_figure(instance),
        wip_figure(instance, case1_optimal_schedule),
        playback_figure(instance, case1_optimal_schedule),
    ]
    for figure in figures:
        payload = json.loads(figure.to_json())
        assert payload["data"]
        assert payload["layout"]["paper_bgcolor"] == "#FFFFFF"


def test_gantt_has_job_traces_and_hover_fields() -> None:
    instance = case1_instance()
    schedule = DispatchRuleScheduler("MWKR").solve(instance).schedule
    figure = gantt_figure(instance, schedule)
    assert len(figure.data) == 3
    assert sched_size(figure) == 9
    assert "换型间隔" in figure.data[0].hovertemplate


def sched_size(figure) -> int:
    return sum(len(trace.customdata) for trace in figure.data)


def test_playback_has_real_frames() -> None:
    instance = case1_instance()
    schedule = DispatchRuleScheduler("MWKR").solve(instance).schedule
    figure = playback_figure(instance, schedule)
    assert len(figure.frames) >= 2
    assert figure.layout.updatemenus
    assert figure.layout.sliders
    assert figure.frames[0].data
    assert "加工中" in figure.data[0].hovertemplate or "状态" in figure.data[0].hovertemplate


def test_pareto_and_comparison_figures() -> None:
    instance = case1_instance()
    pareto = NSGA2Scheduler().solve(
        instance,
        time_limit=5,
        seed=0,
        population_size=10,
        generations=3,
    )
    figure = pareto_front_figure(pareto)
    assert figure.data
    assert "帕累托" not in json.dumps(figure.to_json())
    summary = run_experiment(
        ["case1"],
        ["FCFS", "MWKR"],
        objective=Objective.MAKESPAN,
        time_limit=1,
        seeds=[0],
    ).summary
    comparison = algorithm_comparison_figure(summary, "case1")
    assert comparison.data
    assert "均值" in comparison.layout.title.text
