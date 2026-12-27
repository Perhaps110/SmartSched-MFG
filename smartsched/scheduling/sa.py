"""Simulated annealing over operation-sequence and machine genes."""

from __future__ import annotations

import math
import random
import time
from typing import Any, ClassVar

from ..metrics import compute_metrics
from ..models import Constraint, Instance, Objective
from ..results import HistoryPoint, SolveResult
from .base import BaseScheduler, check_objective
from .encoding import (
    SearchBudget,
    best_dispatch_encoding,
    decode,
    dispatch_encoding,
)
from .moves import guided_random_neighbor


class SimulatedAnnealingScheduler(BaseScheduler):
    """Geometric-cooling SA with an automatically calibrated initial temperature."""

    name: ClassVar[str] = "SA"
    label_zh: ClassVar[str] = "模拟退火算法 / Simulated Annealing"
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
        check_objective(instance, objective)
        started = time.perf_counter()
        rng = random.Random(seed if seed is not None else 0)
        initial_rule = str(parameters.get("initial_rule", "BEST")).upper()
        iterations = int(parameters.get("iterations", 50000))
        cooling_rate = float(parameters.get("cooling_rate", 0.985))
        minimum_temperature = float(parameters.get("minimum_temperature", 1e-3))
        machine_probability = float(parameters.get("machine_probability", 0.2))
        critical_probability = float(parameters.get("critical_probability", 0.65))
        reheat = bool(parameters.get("reheat", True))
        history_interval = int(parameters.get("history_interval", 200))
        default_markov = (
            1
            if iterations <= 300
            else max(10, min(40, max(instance.num_operations // 2, 10)))
        )
        markov_length = int(parameters.get("markov_length", default_markov))
        if not 0 < cooling_rate < 1:
            raise ValueError("cooling_rate 必须在 (0, 1) 内。")
        if iterations < 1:
            raise ValueError("iterations 必须为正整数。")
        if markov_length < 1:
            raise ValueError("markov_length 必须为正整数。")

        if history_interval < 1 or not minimum_temperature > 0:
            raise ValueError("记录间隔和最低温度必须为正数。")
        if not 0 <= machine_probability <= 1 or not 0 <= critical_probability <= 1:
            raise ValueError("邻域概率必须在 [0, 1] 内。")
        budget = SearchBudget(instance, objective, started, time_limit, parameters.get("max_evaluations"))
        evaluate = budget.evaluate
        evaluator = budget.evaluator
        if initial_rule == "BEST":
            current, current_value = best_dispatch_encoding(instance, objective, budget=budget)
        else:
            current = dispatch_encoding(instance, initial_rule)
            current_value = evaluate(current)
        best = current
        best_value = current_value

        # Calibrate T0 so a typical uphill move has roughly 50% acceptance.
        initial_temperature = parameters.get("initial_temperature")
        # 重放时还原标定过程，包括它消耗的随机数和评价预算。
        auto_calibrate = parameters.get("auto_calibrate", initial_temperature is None)
        if not isinstance(auto_calibrate, bool):
            raise ValueError("auto_calibrate 必须为布尔值。")
        if not auto_calibrate and initial_temperature is None:
            raise ValueError("关闭自动标定时必须指定 initial_temperature。")
        if auto_calibrate:
            deltas: list[float] = []
            budget.phase = "calibration"
            for _ in range(20):
                if budget.stopped:
                    break
                neighbor, _move = guided_random_neighbor(
                    evaluator,
                    current,
                    rng,
                    objective,
                    critical_probability=critical_probability,
                    machine_probability=machine_probability,
                )
                value = evaluate(neighbor)
                if value < best_value:
                    best, best_value = neighbor, value
                delta = value - current_value
                if delta > 0:
                    deltas.append(delta)
            initial_temperature = (
                max(1.0, (sum(deltas) / len(deltas)) / math.log(2))
                if deltas
                else 1.0
            )
        temperature = float(initial_temperature)
        if not temperature > 0 or not math.isfinite(temperature):
            raise ValueError("初始温度必须是有限正数。")
        budget.phase = "annealing"
        history: list[HistoryPoint] = [
            HistoryPoint(
                step=0,
                elapsed_seconds=time.perf_counter() - started,
                best_value=best_value,
                current_value=current_value,
                note="initial",
            )
        ]
        accepted = 0
        completed = 0
        reheats = 0

        for iteration in range(1, iterations + 1):
            if budget.stopped:
                break
            candidate, _move = guided_random_neighbor(
                evaluator,
                current,
                rng,
                objective,
                critical_probability=critical_probability,
                machine_probability=machine_probability,
            )
            candidate_value = evaluate(candidate)
            delta = candidate_value - current_value
            if delta <= 0 or rng.random() < math.exp(-delta / max(temperature, 1e-12)):
                current = candidate
                current_value = candidate_value
                accepted += 1
                if current_value < best_value:
                    best = current
                    best_value = current_value
            completed = iteration
            if iteration % markov_length == 0:
                temperature = max(minimum_temperature, temperature * cooling_rate)
            if (
                iteration % history_interval == 0
                or current_value <= best_value
                and history[-1].best_value != best_value
            ):
                history.append(
                    HistoryPoint(
                        step=iteration,
                        elapsed_seconds=time.perf_counter() - started,
                        best_value=best_value,
                        current_value=current_value,
                    )
                )
            if temperature <= minimum_temperature and iteration > 1:
                if reheat and time.perf_counter() - started < time_limit:
                    reheats += 1
                    current = best
                    current_value = best_value
                    temperature = max(minimum_temperature * 10.0, float(initial_temperature) * 0.35)
                else:
                    break

        schedule = decode(instance, best)
        metrics = compute_metrics(instance, schedule)
        elapsed = time.perf_counter() - started
        if history[-1].step != completed:
            history.append(
                HistoryPoint(
                    step=completed,
                    elapsed_seconds=elapsed,
                    best_value=best_value,
                    current_value=current_value,
                    note="final",
                )
            )
        return SolveResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objective=objective,
            objective_value=metrics.objective_value(objective),
            schedule=schedule,
            metrics=metrics,
            status="feasible",
            runtime_seconds=elapsed,
            seed=seed,
            history=tuple(history),
            parameters={
                "objective": objective.value,
                "initial_rule": initial_rule,
                "iterations": iterations,
                "iterations_completed": completed,
                "cooling_rate": cooling_rate,
                "initial_temperature": float(initial_temperature),
                "auto_calibrate": auto_calibrate,
                "minimum_temperature": minimum_temperature,
                "machine_probability": machine_probability,
                "critical_probability": critical_probability,
                "reheat": reheat,
                "history_interval": history_interval,
                "markov_length": markov_length,
                "time_limit": time_limit,
                "max_evaluations": parameters.get("max_evaluations"),
            },
            solver_metadata={
                "optimality_proven": False,
                "accepted_moves": accepted,
                **budget.metadata("iterations" if completed == iterations else "temperature"),
                "reheats": reheats,
                "markov_length": markov_length,
                "note": "启发式算法；可行解不代表最优。",
            },
            solution_encoding=best,
        )
