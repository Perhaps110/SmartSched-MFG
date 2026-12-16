"""Exhaustive enumeration for small instances.

This module enumerates every operation-sequence/machine-choice chromosome.  It
is not intended for production use; it gives tests an independent optimum for
small cases that can be compared with CP-SAT.
"""

from __future__ import annotations

import itertools
import math
import time
from dataclasses import dataclass
from typing import Iterator

from ..exceptions import SolverError
from ..metrics import compute_metrics
from ..models import Constraint, Instance, Objective, Schedule
from .base import BaseScheduler, check_objective
from .encoding import Encoding, decode, flatten_operations


@dataclass(frozen=True)
class BruteForceResult:
    objective: Objective
    best_value: float
    best_encoding: Encoding
    schedule: Schedule
    schedules_evaluated: int
    runtime_seconds: float
    proven_optimal: bool = True


def _multiset_permutations(counts: tuple[int, ...]) -> Iterator[tuple[int, ...]]:
    total = sum(counts)
    working = list(counts)
    prefix: list[int] = []

    def recurse() -> Iterator[tuple[int, ...]]:
        if len(prefix) == total:
            yield tuple(prefix)
            return
        for label, count in enumerate(working):
            if count:
                working[label] -= 1
                prefix.append(label)
                yield from recurse()
                prefix.pop()
                working[label] += 1

    yield from recurse()


def brute_force(
    instance: Instance,
    objective: Objective = Objective.MAKESPAN,
    *,
    max_candidates: int = 2_000_000,
) -> BruteForceResult:
    """Enumerate all encodings and return the best one.

    Raises ``SolverError`` before starting when the Cartesian product would
    exceed ``max_candidates``, so the helper cannot accidentally hang a test or
    notebook.
    """
    check_objective(instance, objective)
    started = time.perf_counter()
    operations = flatten_operations(instance)
    counts = tuple(len(job.operations) for job in instance.jobs)
    sequence_count = math.factorial(len(operations))
    for count in counts:
        sequence_count //= math.factorial(count)
    machine_count = math.prod(len(op.eligible_machines) for op in operations)
    total = sequence_count * machine_count
    if total > max_candidates:
        raise SolverError(
            f"穷举空间为 {total:,}，超过上限 {max_candidates:,}。"
            " 请改用 CP-SAT 或更大的上限。"
        )

    best_value = math.inf
    best_encoding: Encoding | None = None
    best_schedule: Schedule | None = None
    evaluated = 0
    for machine_tuple in itertools.product(
        *(op.eligible_machines for op in operations)
    ):
        machines = tuple(machine_tuple)
        for sequence in _multiset_permutations(counts):
            encoding = Encoding(os=sequence, machines=machines)
            # 固定设备顺序后求最早开工，不允许后来的工序改变已枚举的机序。
            schedule = decode(instance, encoding, verify=False, active=False)
            metrics = compute_metrics(instance, schedule)
            value = metrics.objective_value(objective)
            evaluated += 1
            if value < best_value - 1e-9:
                best_value = value
                best_encoding = encoding
                best_schedule = schedule
    if best_encoding is None or best_schedule is None:  # pragma: no cover
        raise SolverError("穷举没有找到任何可行编码。")
    elapsed = time.perf_counter() - started
    return BruteForceResult(
        objective=objective,
        best_value=float(best_value),
        best_encoding=best_encoding,
        schedule=best_schedule,
        schedules_evaluated=evaluated,
        runtime_seconds=elapsed,
        proven_optimal=True,
    )


class BruteForceScheduler(BaseScheduler):
    """Thin uniform wrapper around :func:`brute_force` for the support matrix."""

    name = "BruteForce"
    label_zh = "穷举验证 / Exhaustive search (small instances only)"
    capabilities = frozenset(Constraint)
    deterministic = True

    def solve(
        self,
        instance: Instance,
        *,
        objective: Objective = Objective.MAKESPAN,
        time_limit: float = 10.0,
        seed: int | None = None,
        **parameters,
    ):
        from ..results import SolveResult

        limit = int(parameters.get("max_candidates", 2_000_000))
        result = brute_force(instance, objective, max_candidates=limit)
        metrics = compute_metrics(instance, result.schedule)
        return SolveResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objective=objective,
            objective_value=result.best_value,
            schedule=result.schedule,
            metrics=metrics,
            status="optimal",
            runtime_seconds=result.runtime_seconds,
            seed=seed,
            parameters={"max_candidates": limit},
            solver_metadata={
                "optimality_proven": True,
                "schedules_evaluated": result.schedules_evaluated,
                "note": "穷举的是编码空间；用于小规模交叉验证。",
            },
            solution_encoding=result.best_encoding,
        )
