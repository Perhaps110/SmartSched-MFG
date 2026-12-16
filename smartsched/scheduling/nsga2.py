"""NSGA-II for two-objective FJSP/JSSP experiments."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import Any, ClassVar, Sequence

from ..exceptions import UnsupportedConstraintError
from ..metrics import Metrics, compute_metrics
from ..models import Constraint, Instance, Objective
from .base import check_objective
from .encoding import (
    Encoding,
    FastEvaluator,
    decode,
    dispatch_encoding,
    dispatch_rules,
    random_encoding,
    smart_random_encoding,
)
from .ga import job_based_crossover, mutate


@dataclass(frozen=True)
class ParetoSolution:
    encoding: Encoding
    schedule: Any
    metrics: Metrics
    objective_values: tuple[float, ...]


@dataclass(frozen=True)
class NSGAHistoryPoint:
    step: int
    elapsed_seconds: float
    front_size: int
    best_values: tuple[float, ...]


@dataclass(frozen=True)
class NSGAResult:
    algorithm: str
    algorithm_label: str
    instance_name: str
    objectives: tuple[Objective, ...]
    front: tuple[ParetoSolution, ...]
    history: tuple[NSGAHistoryPoint, ...]
    runtime_seconds: float
    seed: int | None
    parameters: dict[str, Any]
    solver_metadata: dict[str, Any]
    status: str = "feasible"

    def front_summary(self) -> list[dict[str, float]]:
        rows = []
        for solution in self.front:
            row = {
                "objective_" + objective.value: value
                for objective, value in zip(self.objectives, solution.objective_values)
            }
            row["makespan"] = solution.metrics.makespan
            row["total_tardiness"] = solution.metrics.total_tardiness
            row["total_completion_time"] = solution.metrics.total_completion_time
            row["average_utilization"] = solution.metrics.average_utilization
            rows.append(row)
        return rows


@dataclass
class _Individual:
    encoding: Encoding
    values: tuple[float, ...]
    rank: int = 0
    crowding: float = 0.0


def _dominates(left: Sequence[float], right: Sequence[float]) -> bool:
    return all(a <= b for a, b in zip(left, right)) and any(
        a < b for a, b in zip(left, right)
    )


def _fast_non_dominated_sort(
    population: list[_Individual],
) -> list[list[_Individual]]:
    domination_sets: list[list[int]] = [[] for _ in population]
    dominated_count = [0] * len(population)
    first_front: list[int] = []
    for i, individual_i in enumerate(population):
        for j, individual_j in enumerate(population):
            if i == j:
                continue
            if _dominates(individual_i.values, individual_j.values):
                domination_sets[i].append(j)
            elif _dominates(individual_j.values, individual_i.values):
                dominated_count[i] += 1
        if dominated_count[i] == 0:
            individual_i.rank = 0
            first_front.append(i)
    fronts: list[list[_Individual]] = []
    current_indices = first_front
    rank = 0
    while current_indices:
        fronts.append([population[index] for index in current_indices])
        next_indices: list[int] = []
        for index in current_indices:
            for dominated in domination_sets[index]:
                dominated_count[dominated] -= 1
                if dominated_count[dominated] == 0:
                    population[dominated].rank = rank + 1
                    next_indices.append(dominated)
        current_indices = next_indices
        rank += 1
    return fronts


def _assign_crowding(front: list[_Individual]) -> None:
    if not front:
        return
    for individual in front:
        individual.crowding = 0.0
    if len(front) <= 2:
        for individual in front:
            individual.crowding = float("inf")
        return
    dimensions = len(front[0].values)
    for dimension in range(dimensions):
        ordered = sorted(front, key=lambda individual: individual.values[dimension])
        ordered[0].crowding = float("inf")
        ordered[-1].crowding = float("inf")
        low = ordered[0].values[dimension]
        high = ordered[-1].values[dimension]
        span = high - low
        if span <= 0:
            continue
        for index in range(1, len(ordered) - 1):
            ordered[index].crowding += (
                ordered[index + 1].values[dimension]
                - ordered[index - 1].values[dimension]
            ) / span


class NSGA2Scheduler:
    """Non-dominated sorting genetic algorithm II (two objectives)."""

    name: ClassVar[str] = "NSGA-II"
    label_zh: ClassVar[str] = "NSGA-II 多目标遗传算法"
    capabilities: ClassVar[frozenset[Constraint]] = frozenset(Constraint)
    deterministic: ClassVar[bool] = False

    def solve(
        self,
        instance: Instance,
        *,
        objectives: Sequence[Objective | str] = (
            Objective.MAKESPAN,
            Objective.TOTAL_TARDINESS,
        ),
        time_limit: float = 10.0,
        seed: int | None = None,
        **parameters: Any,
    ) -> NSGAResult:
        missing = instance.constraints - self.capabilities
        if missing:
            raise UnsupportedConstraintError(
                "NSGA-II 不支持实例约束："
                + "、".join(sorted(item.value for item in missing))
            )
        objective_tuple = tuple(
            item if isinstance(item, Objective) else Objective(item)
            for item in objectives
        )
        if len(objective_tuple) != 2:
            raise ValueError("当前 NSGA-II 实现支持恰好两个目标。")
        if objective_tuple[0] == objective_tuple[1]:
            raise ValueError("多目标优化需要两个不同的目标。")
        for objective in objective_tuple:
            check_objective(instance, objective)
        population_size = int(parameters.get("population_size", 50))
        generations = int(parameters.get("generations", 150))
        if not math.isfinite(time_limit) or time_limit <= 0 or generations < 0:
            raise ValueError("时间上限应为有限正数，迭代代数不能为负。")
        if population_size < 2:
            raise ValueError("population_size 至少为 2。")
        rng = random.Random(seed if seed is not None else 0)
        started = time.perf_counter()
        evaluator = FastEvaluator(instance)
        cache: dict[Encoding, tuple[float, ...]] = {}

        def evaluate(encoding: Encoding) -> tuple[float, ...]:
            cached = cache.get(encoding)
            if cached is None:
                cached = evaluator.evaluate_multi(encoding, objective_tuple)
                cache[encoding] = cached
            return cached

        initial: list[Encoding] = []
        for rule in dispatch_rules(instance):
            initial.append(dispatch_encoding(instance, rule))
        while len(initial) < population_size:
            if len(initial) % 2 == 0:
                initial.append(smart_random_encoding(instance, rng))
            else:
                initial.append(random_encoding(instance, rng))
        population = [
            _Individual(encoding, evaluate(encoding))
            for encoding in initial[:population_size]
        ]
        fronts = _fast_non_dominated_sort(population)
        for front in fronts:
            _assign_crowding(front)
        history: list[NSGAHistoryPoint] = [
            self._history_point(0, started, population, fronts)
        ]

        for generation in range(1, generations + 1):
            if time.perf_counter() - started >= time_limit:
                break
            offspring: list[_Individual] = []
            while len(offspring) < population_size:
                if time.perf_counter() - started >= time_limit:
                    break
                parent_a = self._tournament(population, rng)
                parent_b = self._tournament(population, rng)
                if rng.random() < 0.9:
                    child_encoding = job_based_crossover(
                        instance, parent_a.encoding, parent_b.encoding, rng
                    )
                else:
                    child_encoding = parent_a.encoding
                child_encoding = mutate(
                    instance,
                    child_encoding,
                    rng,
                    mutation_rate=0.25,
                    machine_mutation_rate=0.1,
                )
                offspring.append(
                    _Individual(child_encoding, evaluate(child_encoding))
                )
            combined = population + offspring
            fronts = _fast_non_dominated_sort(combined)
            for front in fronts:
                _assign_crowding(front)
            next_population: list[_Individual] = []
            for front in fronts:
                if len(next_population) + len(front) <= population_size:
                    next_population.extend(front)
                else:
                    sorted_front = sorted(
                        front, key=lambda individual: individual.crowding, reverse=True
                    )
                    next_population.extend(
                        sorted_front[: population_size - len(next_population)]
                    )
                    break
            population = next_population
            fronts = _fast_non_dominated_sort(population)
            for front in fronts:
                _assign_crowding(front)
            history.append(
                self._history_point(generation, started, population, fronts)
            )
            if time.perf_counter() - started >= time_limit:
                break

        # 二维最小化。按第一目标升序扫描历史解，第二目标严格刷新才非支配。
        unique: dict[tuple[float, ...], ParetoSolution] = {}
        best_y = float("inf")
        for encoding, values in sorted(cache.items(), key=lambda pair: pair[1]):
            if values[1] < best_y:
                best_y = values[1]
                schedule = decode(instance, encoding)
                unique[values] = ParetoSolution(
                    encoding=encoding, schedule=schedule,
                    metrics=compute_metrics(instance, schedule), objective_values=values,
                )
        front = tuple(
            sorted(
                unique.values(),
                key=lambda solution: solution.objective_values,
            )
        )
        elapsed = time.perf_counter() - started
        return NSGAResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objectives=objective_tuple,
            front=front,
            history=tuple(history),
            runtime_seconds=elapsed,
            seed=seed,
            parameters={
                "population_size": population_size,
                "generations": generations,
                "generations_completed": history[-1].step,
                "crossover_rate": 0.9,
                "mutation_rate": 0.25,
                "machine_mutation_rate": 0.1,
                "time_limit": time_limit,
                "objectives": [objective.value for objective in objective_tuple],
            },
            solver_metadata={
                "optimality_proven": False,
                "evaluations": len(cache),
                "algorithm": "NSGA-II",
                "selection": "rank + crowding-distance tournament",
                "note": "Pareto 前沿是启发式近似，不代表已证明的完整 Pareto 集。",
            },
        )

    @staticmethod
    def _tournament(population: list[_Individual], rng: random.Random) -> _Individual:
        left, right = rng.sample(population, 2)
        if left.rank != right.rank:
            return left if left.rank < right.rank else right
        if left.crowding != right.crowding:
            return left if left.crowding > right.crowding else right
        return left if rng.random() < 0.5 else right

    @staticmethod
    def _history_point(
        step: int,
        started: float,
        population: list[_Individual],
        fronts: list[list[_Individual]],
    ) -> NSGAHistoryPoint:
        first_front = fronts[0] if fronts else population
        dimensions = len(population[0].values)
        best = tuple(
            min(individual.values[dimension] for individual in population)
            for dimension in range(dimensions)
        )
        return NSGAHistoryPoint(
            step=step,
            elapsed_seconds=time.perf_counter() - started,
            front_size=len(first_front),
            best_values=best,
        )
