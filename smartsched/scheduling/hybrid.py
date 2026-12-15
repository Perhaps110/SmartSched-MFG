"""Memetic hybrid: GA global exploration followed by tabu local search."""

from __future__ import annotations

import random
import time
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
    random_encoding,
    smart_random_encoding,
)
from .ga import job_based_crossover, mutate
from .moves import critical_neighbors
from .ts import TabuSearchScheduler


def _memetic_local_search(
    evaluator: FastEvaluator,
    encoding: Encoding,
    objective: Objective,
    cache: dict[Encoding, float],
    *,
    steps: int,
    tenure: int = 5,
    deadline: float,
) -> tuple[Encoding, float]:
    """Short deterministic critical-path tabu intensification inside GA generations."""
    current = encoding
    if current not in cache:
        cache[current] = evaluator.evaluate_objective(current, objective)
    current_val = cache[current]
    best = current
    best_val = current_val
    tabu: dict[tuple[Any, ...], int] = {}

    for step in range(1, steps + 1):
        if time.perf_counter() >= deadline:
            break
        cands = critical_neighbors(evaluator, current, objective, max_moves=60)
        if not cands:
            break
        scored: list[tuple[float, tuple[Any, ...], tuple[Any, ...], Encoding]] = []
        for cand, key, rev_key, _ in cands:
            val = cache.get(cand)
            if val is None:
                val = evaluator.evaluate_objective(cand, objective)
                cache[cand] = val
            scored.append((val, key, rev_key, cand))
        admissible = [
            item
            for item in scored
            if tabu.get(item[1], 0) < step or item[0] < best_val - 1e-12
        ]
        if not admissible:
            admissible = [min(scored, key=lambda x: (x[0], x[1]))]
        chosen_val, _, rev_key, chosen_enc = min(
            admissible, key=lambda x: (x[0], x[1])
        )
        current = chosen_enc
        current_val = chosen_val
        tabu[rev_key] = step + tenure
        if current_val < best_val:
            best = current
            best_val = current_val
    return best, best_val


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
        population_size = int(parameters.pop("population_size", 45))
        generations = int(parameters.pop("generations", 180))
        crossover_rate = float(parameters.pop("crossover_rate", 0.9))
        mutation_rate = float(parameters.pop("mutation_rate", 0.25))
        machine_mutation_rate = float(parameters.pop("machine_mutation_rate", 0.1))
        tournament_size = int(parameters.pop("tournament_size", 3))
        elitism = int(parameters.pop("elitism", 2))
        local_search_interval = int(parameters.pop("local_search_interval", 5))
        memetic_ts_steps = int(parameters.pop("memetic_ts_steps", 8))
        ts_iterations = int(parameters.pop("ts_iterations", 400))
        ts_tenure = int(parameters.pop("ts_tenure", 7))

        rng = random.Random(seed if seed is not None else 0)
        evaluator = FastEvaluator(instance)
        cache: dict[Encoding, float] = {}

        def fitness(encoding: Encoding) -> float:
            cached = cache.get(encoding)
            if cached is not None:
                return cached
            val = evaluator.evaluate_objective(encoding, objective)
            cache[encoding] = val
            return val

        ga_deadline = started + max(0.05, time_limit * ga_share)
        seed_encodings: list[Encoding] = []
        for rule in DISPATCH_RULES:
            try:
                seed_encodings.append(dispatch_encoding(instance, rule))
            except Exception:  # pragma: no cover
                continue
        if len(seed_encodings) > population_size:
            seed_encodings = sorted(seed_encodings, key=fitness)[:population_size]
        initial = list(seed_encodings)
        while len(initial) < population_size:
            if len(initial) % 2 == 0:
                initial.append(smart_random_encoding(instance, rng))
            else:
                initial.append(random_encoding(instance, rng))
        population: list[tuple[Encoding, float]] = sorted(
            [(enc, fitness(enc)) for enc in initial],
            key=lambda item: item[1],
        )
        best_enc, best_val = population[0]
        history: list[HistoryPoint] = [
            HistoryPoint(
                step=0,
                elapsed_seconds=time.perf_counter() - started,
                best_value=best_val,
                current_value=best_val,
                note="memetic initial",
            )
        ]

        for generation in range(1, generations + 1):
            if time.perf_counter() >= ga_deadline:
                break
            next_pop: list[tuple[Encoding, float]] = list(population[: max(0, elitism)])
            while len(next_pop) < population_size:
                pa = min(rng.sample(population, min(tournament_size, len(population))), key=lambda x: x[1])[0]
                pb = min(rng.sample(population, min(tournament_size, len(population))), key=lambda x: x[1])[0]
                child = (
                    job_based_crossover(instance, pa, pb, rng)
                    if rng.random() < crossover_rate
                    else pa
                )
                child = mutate(
                    instance,
                    child,
                    rng,
                    mutation_rate=mutation_rate,
                    machine_mutation_rate=machine_mutation_rate,
                )
                next_pop.append((child, fitness(child)))
            population = sorted(next_pop, key=lambda x: x[1])[:population_size]
            if (
                local_search_interval > 0
                and generation % local_search_interval == 0
                and time.perf_counter() < ga_deadline
            ):
                ls_enc, ls_val = _memetic_local_search(
                    evaluator,
                    population[0][0],
                    objective,
                    cache,
                    steps=memetic_ts_steps,
                    tenure=max(3, ts_tenure - 2),
                    deadline=ga_deadline,
                )
                if ls_val < population[0][1]:
                    population[0] = (ls_enc, ls_val)
                    population.sort(key=lambda x: x[1])
            if population[0][1] < best_val:
                best_enc, best_val = population[0]
            mean_val = sum(v for _, v in population) / len(population)
            history.append(
                HistoryPoint(
                    step=generation,
                    elapsed_seconds=time.perf_counter() - started,
                    best_value=best_val,
                    current_value=mean_val,
                    note="memetic generation",
                )
            )

        ga_elapsed = time.perf_counter() - started
        remaining = time_limit - ga_elapsed
        ts_result: SolveResult | None = None
        ts_parameters: dict[str, Any] = {
            "iterations": ts_iterations,
            "tenure": ts_tenure,
        }
        if remaining > 0.02:
            try:
                ts_result = TabuSearchScheduler().solve(
                    instance,
                    objective=objective,
                    time_limit=remaining,
                    seed=seed,
                    initial_encoding=best_enc,
                    **ts_parameters,
                )
            except Exception:  # pragma: no cover - Memetic GA result remains usable
                ts_result = None

        final_encoding = best_enc
        final_schedule = decode(instance, best_enc)
        final_value = best_val
        if ts_result is not None and ts_result.objective_value <= best_val:
            final_encoding = ts_result.solution_encoding or best_enc
            final_schedule = ts_result.schedule
            final_value = ts_result.objective_value
        elapsed = time.perf_counter() - started
        if ts_result is not None:
            offset = history[-1].step if history else 0
            history.extend(
                HistoryPoint(
                    step=offset + point.step,
                    elapsed_seconds=ga_elapsed + point.elapsed_seconds,
                    best_value=min(point.best_value, final_value),
                    current_value=point.current_value,
                    note="tabu phase",
                )
                for point in ts_result.history
            )
        metrics = compute_metrics(instance, final_schedule)
        return SolveResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objective=objective,
            objective_value=metrics.objective_value(objective),
            schedule=final_schedule,
            metrics=metrics,
            status="feasible",
            runtime_seconds=elapsed,
            seed=seed,
            history=tuple(history),
            parameters={
                "objective": objective.value,
                "ga_share": ga_share,
                "population_size": population_size,
                "generations": generations,
                "local_search_interval": local_search_interval,
                "memetic_ts_steps": memetic_ts_steps,
                "time_limit": time_limit,
                "ts_parameters": dict(ts_parameters),
            },
            solver_metadata={
                "optimality_proven": False,
                "ga_objective": best_val,
                "ts_objective": (
                    ts_result.objective_value if ts_result is not None else None
                ),
                "evaluations": len(cache) + (
                    int(ts_result.solver_metadata.get("evaluations", 0))
                    if ts_result is not None
                    else 0
                ),
                "note": "代内 Memetic 混合启发式（GA+关键路径TS）；可行解不代表最优。",
            },
            solution_encoding=final_encoding,
        )
