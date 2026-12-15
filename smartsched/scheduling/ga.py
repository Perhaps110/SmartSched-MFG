"""Genetic algorithm with operation-based encoding for JSSP/FJSP."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, ClassVar

from ..metrics import compute_metrics
from ..models import Constraint, Instance, Objective
from ..results import HistoryPoint, SolveResult
from .base import BaseScheduler
from .encoding import (
    DISPATCH_RULES,
    Encoding,
    FastEvaluator,
    decode,
    dispatch_encoding,
    flatten_operations,
    random_encoding,
    smart_random_encoding,
    validate_encoding,
)
from .moves import insert_position, swap_positions


@dataclass(frozen=True)
class _Individual:
    encoding: Encoding
    value: float


def job_based_crossover(
    instance: Instance,
    parent_a: Encoding,
    parent_b: Encoding,
    rng: random.Random,
) -> Encoding:
    """Precedence-preserving job-set crossover.

    A random subset of jobs is inherited from ``parent_a``; all remaining
    labels are taken in their relative order from ``parent_b``.  Machine genes
    follow the parent that donated the corresponding job, which guarantees
    eligibility without a repair step.
    """
    selected = {index for index in range(instance.num_jobs) if rng.random() < 0.5}
    if not selected:
        selected.add(rng.randrange(instance.num_jobs))
    if len(selected) == instance.num_jobs:
        selected.remove(rng.choice(sorted(selected)))
    child_os = [None] * len(parent_a.os)
    for position, label in enumerate(parent_a.os):
        if label in selected:
            child_os[position] = label
    fill = iter(label for label in parent_b.os if label not in selected)
    for position, label in enumerate(child_os):
        if label is None:
            child_os[position] = next(fill)
    child_machines = tuple(
        parent_a.machines[index]
        if instance.jobs[operation_job_index(instance, index)].id
        in {instance.jobs[j].id for j in selected}
        else parent_b.machines[index]
        for index in range(instance.num_operations)
    )
    child = Encoding(tuple(child_os), child_machines)
    validate_encoding(instance, child)
    return child


def operation_job_index(instance: Instance, operation_index: int) -> int:
    cursor = 0
    for job_index, job in enumerate(instance.jobs):
        if operation_index < cursor + len(job.operations):
            return job_index
        cursor += len(job.operations)
    raise IndexError(operation_index)


def mutate(
    instance: Instance,
    encoding: Encoding,
    rng: random.Random,
    *,
    mutation_rate: float,
    machine_mutation_rate: float,
) -> Encoding:
    """Apply order moves and eligible machine changes without repair."""
    result = encoding
    length = len(result.os)
    if length > 1 and rng.random() < mutation_rate:
        if rng.random() < 0.5:
            left = rng.randrange(length)
            choices = [i for i in range(length) if result.os[i] != result.os[left]]
            if choices:
                result = swap_positions(result, left, rng.choice(choices))
        else:
            source = rng.randrange(length)
            target = rng.randrange(length)
            result = insert_position(result, source, target)
    if machine_mutation_rate > 0:
        machines = list(result.machines)
        operations = flatten_operations(instance)
        for index, operation in enumerate(operations):
            if len(operation.eligible_machines) > 1 and rng.random() < machine_mutation_rate:
                current = machines[index]
                alternatives = [
                    machine
                    for machine in operation.eligible_machines
                    if machine != current
                ]
                if alternatives:
                    if len(alternatives) > 1 and rng.random() < 0.65:
                        machines[index] = min(
                            alternatives,
                            key=lambda m: (operation.processing_times[m], m),
                        )
                    else:
                        machines[index] = rng.choice(alternatives)
        result = Encoding(result.os, tuple(machines))
    validate_encoding(instance, result)
    return result


class GeneticAlgorithmScheduler(BaseScheduler):
    """Elitist GA with tournament selection and job-based crossover."""

    name: ClassVar[str] = "GA"
    label_zh: ClassVar[str] = "遗传算法 / Genetic Algorithm"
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
        population_size = int(parameters.get("population_size", 50))
        generations = int(parameters.get("generations", 300))
        crossover_rate = float(parameters.get("crossover_rate", 0.9))
        mutation_rate = float(parameters.get("mutation_rate", 0.25))
        machine_mutation_rate = float(parameters.get("machine_mutation_rate", 0.1))
        tournament_size = int(parameters.get("tournament_size", 3))
        elitism = int(parameters.get("elitism", 2))
        stagnant_limit = int(parameters.get("stagnant_limit", 25))
        if population_size < 2:
            raise ValueError("population_size 至少为 2。")
        if not 0 <= crossover_rate <= 1 or not 0 <= mutation_rate <= 1:
            raise ValueError("交叉率与变异率必须在 [0, 1] 内。")

        evaluator = FastEvaluator(instance)
        cache: dict[Encoding, float] = {}

        def fitness(encoding: Encoding) -> float:
            cached = cache.get(encoding)
            if cached is not None:
                return cached
            value = evaluator.evaluate_objective(encoding, objective)
            cache[encoding] = value
            return value

        seed_encodings: list[Encoding] = []
        for rule in DISPATCH_RULES:
            try:
                seed_encodings.append(dispatch_encoding(instance, rule))
            except Exception:  # pragma: no cover - dispatch is always valid here
                continue
        if len(seed_encodings) > population_size:
            seed_encodings = sorted(
                seed_encodings, key=fitness
            )[:population_size]
        initial = list(seed_encodings)
        while len(initial) < population_size:
            if len(initial) % 2 == 0:
                initial.append(smart_random_encoding(instance, rng))
            else:
                initial.append(random_encoding(instance, rng))
        population = [_Individual(encoding, fitness(encoding)) for encoding in initial]
        population.sort(key=lambda individual: individual.value)
        best = population[0]
        history: list[HistoryPoint] = [
            HistoryPoint(
                step=0,
                elapsed_seconds=time.perf_counter() - started,
                best_value=best.value,
                current_value=population[0].value,
                note="initial population",
            )
        ]
        stagnant = 0

        for generation in range(1, generations + 1):
            if time.perf_counter() - started >= time_limit:
                break
            next_population: list[_Individual] = population[: max(0, elitism)]
            while len(next_population) < population_size:
                parent_a = self._tournament(population, rng, tournament_size).encoding
                parent_b = self._tournament(population, rng, tournament_size).encoding
                if rng.random() < crossover_rate:
                    child = job_based_crossover(instance, parent_a, parent_b, rng)
                else:
                    child = parent_a
                child = mutate(
                    instance,
                    child,
                    rng,
                    mutation_rate=mutation_rate,
                    machine_mutation_rate=machine_mutation_rate,
                )
                next_population.append(_Individual(child, fitness(child)))
            population = sorted(
                next_population, key=lambda individual: individual.value
            )[:population_size]
            if population[0].value < best.value:
                best = population[0]
                stagnant = 0
            else:
                stagnant += 1
                if stagnant >= stagnant_limit and population_size >= 6:
                    # Refresh worst 20% to preserve diversity while keeping elites
                    refresh_count = max(1, population_size // 5)
                    keep = population_size - refresh_count
                    for r_idx in range(keep, population_size):
                        immigrant = (
                            smart_random_encoding(instance, rng)
                            if r_idx % 2 == 0
                            else random_encoding(instance, rng)
                        )
                        population[r_idx] = _Individual(immigrant, fitness(immigrant))
                    population.sort(key=lambda individual: individual.value)
                    if population[0].value < best.value:
                        best = population[0]
                    stagnant = 0
            mean_value = sum(individual.value for individual in population) / len(population)
            history.append(
                HistoryPoint(
                    step=generation,
                    elapsed_seconds=time.perf_counter() - started,
                    best_value=best.value,
                    current_value=mean_value,
                    note="generation",
                )
            )
            if time.perf_counter() - started >= time_limit:
                break

        schedule = decode(instance, best.encoding)
        metrics = compute_metrics(instance, schedule)
        elapsed = time.perf_counter() - started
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
                "population_size": population_size,
                "generations": generations,
                "crossover_rate": crossover_rate,
                "mutation_rate": mutation_rate,
                "machine_mutation_rate": machine_mutation_rate,
                "tournament_size": tournament_size,
                "elitism": elitism,
                "time_limit": time_limit,
                "encoding": "operation sequence + per-operation machine gene",
            },
            solver_metadata={
                "optimality_proven": False,
                "evaluations": len(cache),
                "generations_completed": history[-1].step,
                "note": "启发式算法；可行解不代表最优。",
            },
            solution_encoding=best.encoding,
        )

    @staticmethod
    def _tournament(
        population: list[_Individual],
        rng: random.Random,
        size: int,
    ) -> _Individual:
        contenders = rng.sample(population, k=min(size, len(population)))
        return min(contenders, key=lambda individual: individual.value)
