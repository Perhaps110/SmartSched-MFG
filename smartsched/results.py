"""Unified solver result objects and optional history records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .metrics import Metrics
from .models import Objective, Schedule


@dataclass(frozen=True)
class HistoryPoint:
    """One point on a convergence or search trajectory."""

    step: int
    elapsed_seconds: float
    best_value: float
    current_value: float | None = None
    bound: float | None = None
    note: str = ""


@dataclass(frozen=True)
class SolveResult:
    """Result returned by every single-objective algorithm.

    ``status`` is deliberately conservative: a heuristic is always
    ``"feasible"`` even if it found a good answer, while CP-SAT may report
    ``"optimal"`` only when it proved optimality.
    """

    algorithm: str
    algorithm_label: str
    instance_name: str
    objective: Objective
    objective_value: float
    schedule: Schedule
    metrics: Metrics
    status: str
    runtime_seconds: float
    seed: int | None = None
    history: tuple[HistoryPoint, ...] = ()
    parameters: Mapping[str, Any] = field(default_factory=dict)
    solver_metadata: Mapping[str, Any] = field(default_factory=dict)
    solution_encoding: Any | None = None

    @property
    def proven_optimal(self) -> bool:
        return self.status == "optimal"

    @property
    def has_solution(self) -> bool:
        return self.status not in {"infeasible", "unknown", "error", "no_solution"}

    def summary(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "algorithm": self.algorithm,
            "algorithm_label": self.algorithm_label,
            "instance": self.instance_name,
            "objective": self.objective.value,
            "objective_value": self.objective_value,
            "status": self.status,
            "proven_optimal": self.proven_optimal,
            "runtime_seconds": self.runtime_seconds,
            "seed": self.seed,
        }
        data.update(self.metrics.summary())
        return data
