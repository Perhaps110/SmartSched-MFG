"""Memetic hybrid: GA global exploration followed by tabu local search."""

from __future__ import annotations

import time
from typing import Any, ClassVar

from ..metrics import compute_metrics
from ..models import Constraint, Instance, Objective
from ..results import HistoryPoint, SolveResult
from .base import BaseScheduler
from .ga import GeneticAlgorithmScheduler
from .ts import TabuSearchScheduler


class HybridGATScheduler(BaseScheduler):
    """GA for global search, TS for intensification, under one time budget."""

    name: ClassVar[str] = "Hybrid GA+TS"
    label_zh: ClassVar[str] = "混合遗传-禁忌搜索 / Memetic GA+TS"
    capabilities: ClassVar[frozenset[Constraint]] = frozenset(Constraint)
    deterministic: ClassVar[bool] = False

    def solve(
        self,
        instance: Instance,
        *,
        objective: Objective = Objective.MAKESPAN,
        time_limit: float = 10.0,
        seed: int | None = None,
        **parameters: Any,
    ) -> SolveResult:
        self.assert_supported(instance)
        started = time.perf_counter()
        ga_share = float(parameters.pop("ga_share", 0.6))
        if not 0 < ga_share < 1:
            raise ValueError("ga_share 必须在 (0, 1) 内。")
        ga_time = max(0.05, time_limit * ga_share)
        ga_result = GeneticAlgorithmScheduler().solve(
            instance,
            objective=objective,
            time_limit=ga_time,
            seed=seed,
            **parameters,
        )
        remaining = time_limit - (time.perf_counter() - started)
        ts_result: SolveResult | None = None
        ts_parameters: dict[str, Any] = {}
        if parameters.get("ts_iterations") is not None:
            ts_parameters["iterations"] = int(parameters["ts_iterations"])
        if parameters.get("ts_tenure") is not None:
            ts_parameters["tenure"] = int(parameters["ts_tenure"])
        if remaining > 0.02 and ga_result.solution_encoding is not None:
            try:
                ts_result = TabuSearchScheduler().solve(
                    instance,
                    objective=objective,
                    time_limit=remaining,
                    seed=seed,
                    initial_encoding=ga_result.solution_encoding,
                    **ts_parameters,
                )
            except Exception:  # pragma: no cover - GA result remains usable
                ts_result = None
        chosen = ga_result
        if ts_result is not None and ts_result.objective_value <= ga_result.objective_value:
            chosen = ts_result
        elapsed = time.perf_counter() - started
        history = list(ga_result.history)
        if ts_result is not None:
            offset = history[-1].step if history else 0
            ga_elapsed = ga_result.runtime_seconds
            history.extend(
                HistoryPoint(
                    step=offset + point.step,
                    elapsed_seconds=ga_elapsed + point.elapsed_seconds,
                    best_value=min(point.best_value, chosen.objective_value),
                    current_value=point.current_value,
                    note="tabu phase",
                )
                for point in ts_result.history
            )
        return SolveResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objective=objective,
            objective_value=chosen.objective_value,
            schedule=chosen.schedule,
            metrics=compute_metrics(instance, chosen.schedule),
            status="feasible",
            runtime_seconds=elapsed,
            seed=seed,
            history=tuple(history),
            parameters={
                "objective": objective.value,
                "ga_share": ga_share,
                "time_limit": time_limit,
                "ga_parameters": dict(ga_result.parameters),
                "ts_parameters": dict(ts_parameters),
            },
            solver_metadata={
                "optimality_proven": False,
                "ga_objective": ga_result.objective_value,
                "ts_objective": (
                    ts_result.objective_value if ts_result is not None else None
                ),
                "note": "混合启发式；可行解不代表最优。",
            },
            solution_encoding=chosen.solution_encoding,
        )
