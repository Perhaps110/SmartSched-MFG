"""Tabu search with a compact, explicit neighbourhood and aspiration."""

from __future__ import annotations

import time
from dataclasses import dataclass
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
    flatten_operations,
)
from .moves import change_machine, swap_positions


@dataclass(frozen=True)
class _Candidate:
    encoding: Encoding
    value: float
    tabu_key: tuple[Any, ...]
    reverse_key: tuple[Any, ...]
    description: str


class TabuSearchScheduler(BaseScheduler):
    """Best-admissible tabu search.

    Neighbourhood: swaps of any two different job labels on the operation
    sequence (deterministically sampled to ``max_pair_swaps``), plus every
    alternative eligible machine for every flexible operation.  A move is tabu
    for its tenure, unless aspiration (improving the global best) overrides it.
    """

    name: ClassVar[str] = "TS"
    label_zh: ClassVar[str] = "禁忌搜索 / Tabu Search"
    capabilities: ClassVar[frozenset[Constraint]] = frozenset(Constraint)
    deterministic: ClassVar[bool] = True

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
        initial_rule = str(parameters.get("initial_rule", "BEST")).upper()
        max_pair_swaps = int(parameters.get("max_pair_swaps", 1000))
        max_iterations = int(parameters.get("iterations", 300))
        tenure = int(parameters.get("tenure", 7))
        if max_iterations < 1:
            raise ValueError("iterations 必须为正整数。")
        if tenure < 1:
            raise ValueError("tenure 必须为正整数。")
        if max_pair_swaps < 1:
            raise ValueError("max_pair_swaps 必须为正整数。")
        initial_encoding = parameters.get("initial_encoding")
        if isinstance(initial_encoding, Encoding):
            current = initial_encoding
        elif initial_rule == "BEST":
            current, _ = best_dispatch_encoding(instance, objective)
        else:
            current = dispatch_encoding(instance, initial_rule)
        cache: dict[Encoding, float] = {}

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

        current_value = evaluate(current)
        best = current
        best_value = current_value
        tabu: dict[tuple[Any, ...], int] = {}
        history: list[HistoryPoint] = [
            HistoryPoint(
                step=0,
                elapsed_seconds=time.perf_counter() - started,
                best_value=best_value,
                current_value=current_value,
                note="initial",
            )
        ]
        iterations_done = 0

        for iteration in range(1, max_iterations + 1):
            if time.perf_counter() - started >= time_limit:
                break
            candidates: list[_Candidate] = []
            pairs = [
                (left, right)
                for left in range(len(current.os))
                for right in range(left + 1, len(current.os))
                if current.os[left] != current.os[right]
            ]
            if len(pairs) > max_pair_swaps:
                step = len(pairs) / max_pair_swaps
                pairs = [pairs[int(index * step)] for index in range(max_pair_swaps)]
            for left, right in pairs:
                if time.perf_counter() - started >= time_limit:
                    break
                left_label = current.os[left]
                right_label = current.os[right]
                neighbor = swap_positions(current, left, right)
                value = evaluate(neighbor)
                key = ("swap", min(left_label, right_label), max(left_label, right_label))
                candidates.append(
                    _Candidate(
                        encoding=neighbor,
                        value=value,
                        tabu_key=key,
                        reverse_key=key,
                        description=f"swap positions {left}/{right}",
                    )
                )
            for operation_index, operation in enumerate(flatten_operations(instance)):
                if len(operation.eligible_machines) <= 1:
                    continue
                current_machine = current.machines[operation_index]
                for machine_id in operation.eligible_machines:
                    if machine_id == current_machine:
                        continue
                    neighbor = change_machine(current, operation_index, machine_id)
                    value = evaluate(neighbor)
                    candidates.append(
                        _Candidate(
                            encoding=neighbor,
                            value=value,
                            tabu_key=("machine", operation.id, machine_id),
                            reverse_key=("machine", operation.id, current_machine),
                            description=f"{operation.id}: {current_machine}->{machine_id}",
                        )
                    )
                if time.perf_counter() - started >= time_limit:
                    break
            if not candidates:
                break

            admissible = [
                candidate
                for candidate in candidates
                if tabu.get(candidate.tabu_key, 0) < iteration
                or candidate.value < best_value - 1e-12
            ]
            if not admissible:
                admissible = sorted(candidates, key=lambda c: c.value)[:1]
            chosen = min(
                admissible,
                key=lambda candidate: (
                    candidate.value,
                    candidate.tabu_key,
                ),
            )
            current = chosen.encoding
            current_value = chosen.value
            tabu[chosen.reverse_key] = iteration + tenure
            iterations_done = iteration
            if current_value < best_value:
                best = current
                best_value = current_value
            if (
                current_value <= best_value
                and history[-1].best_value != best_value
            ) or iteration % 10 == 0:
                history.append(
                    HistoryPoint(
                        step=iteration,
                        elapsed_seconds=time.perf_counter() - started,
                        best_value=best_value,
                        current_value=current_value,
                    )
                )
            if time.perf_counter() - started >= time_limit:
                break

        schedule = decode(instance, best)
        metrics = compute_metrics(instance, schedule)
        elapsed = time.perf_counter() - started
        if history[-1].best_value != best_value:
            history.append(
                HistoryPoint(
                    step=iterations_done,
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
                "iterations": max_iterations,
                "iterations_completed": iterations_done,
                "tenure": tenure,
                "max_pair_swaps": max_pair_swaps,
                "time_limit": time_limit,
            },
            solver_metadata={
                "optimality_proven": False,
                "evaluations": len(cache),
                "neighbourhood": "pair swaps (capped) + machine reassignment",
                "seed_used": False,
                "note": "启发式算法；可行解不代表最优。",
            },
            solution_encoding=best,
        )
