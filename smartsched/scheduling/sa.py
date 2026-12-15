"""Simulated annealing over operation-sequence and machine genes."""

from __future__ import annotations

import math
import random
import time
from typing import Any, ClassVar

from ..metrics import compute_metrics
from ..models import Constraint, Instance, Objective
from ..results import HistoryPoint, SolveResult
from .base import BaseScheduler
from .encoding import (
    Encoding,
    best_dispatch_encoding,
    decode,
    dispatch_encoding,
)
from .moves import random_neighbor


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
        started = time.perf_counter()
        rng = random.Random(seed if seed is not None else 0)
        initial_rule = str(parameters.get("initial_rule", "BEST")).upper()
        iterations = int(parameters.get("iterations", 1500))
        cooling_rate = float(parameters.get("cooling_rate", 0.97))
        minimum_temperature = float(parameters.get("minimum_temperature", 1e-3))
        machine_probability = float(parameters.get("machine_probability", 0.2))
        history_interval = int(parameters.get("history_interval", 50))
        if not 0 < cooling_rate < 1:
            raise ValueError("cooling_rate 必须在 (0, 1) 内。")
        if iterations < 1:
            raise ValueError("iterations 必须为正整数。")

        if initial_rule == "BEST":
            current, current_value = best_dispatch_encoding(instance, objective)
        else:
            current = dispatch_encoding(instance, initial_rule)
            current_value = float(
                compute_metrics(instance, decode(instance, current)).objective_value(
                    objective
                )
            )
        best = current
        best_value = current_value
        cache: dict[Encoding, float] = {current: current_value}

        def evaluate(encoding: Encoding) -> float:
            cached = cache.get(encoding)
            if cached is None:
                cached = float(
                    compute_metrics(instance, decode(instance, encoding)).objective_value(
                        objective
                    )
                )
                cache[encoding] = cached
            return cached

        # Calibrate T0 so a typical uphill move has roughly 50% acceptance.
        initial_temperature = parameters.get("initial_temperature")
        if initial_temperature is None:
            deltas: list[float] = []
            for _ in range(20):
                neighbor, _move = random_neighbor(
                    instance, current, rng, machine_probability=machine_probability
                )
                delta = evaluate(neighbor) - current_value
                if delta > 0:
                    deltas.append(delta)
            initial_temperature = (
                max(1.0, (sum(deltas) / len(deltas)) / math.log(2))
                if deltas
                else 1.0
            )
        temperature = float(initial_temperature)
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

        for iteration in range(1, iterations + 1):
            if time.perf_counter() - started >= time_limit:
                break
            candidate, _move = random_neighbor(
                instance, current, rng, machine_probability=machine_probability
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
                break

        schedule = decode(instance, best)
        metrics = compute_metrics(instance, schedule)
        elapsed = time.perf_counter() - started
        if history[-1].best_value != best_value:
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
                "minimum_temperature": minimum_temperature,
                "machine_probability": machine_probability,
                "time_limit": time_limit,
            },
            solver_metadata={
                "optimality_proven": False,
                "accepted_moves": accepted,
                "evaluations": len(cache),
                "note": "启发式算法；可行解不代表最优。",
            },
            solution_encoding=best,
        )
