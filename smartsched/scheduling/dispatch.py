"""Classic dispatching rules implemented through the common solver interface."""

from __future__ import annotations

import time
from typing import Any, ClassVar

from ..metrics import compute_metrics
from ..models import Constraint, Instance, Objective
from ..results import HistoryPoint, SolveResult
from .base import BaseScheduler, check_objective
from .encoding import DISPATCH_RULES, decode, dispatch_encoding

RULE_LABELS = {
    "FCFS": "先到先服务 / First-Come-First-Served",
    "SPT": "最短加工时间优先 / Shortest Processing Time",
    "LPT": "最长加工时间优先 / Longest Processing Time",
    "EDD": "最早交货期优先 / Earliest Due Date",
    "MWKR": "最大剩余工作量优先 / Most Work Remaining",
}


class DispatchRuleScheduler(BaseScheduler):
    """One of FCFS, SPT, LPT, EDD or MWKR.

    The rule builds a job priority list; ties are broken by higher priority,
    earlier due date and input order.  The resulting chromosome is decoded by
    the same serial SGS used by the metaheuristics, keeping comparisons fair.
    """

    capabilities: ClassVar[frozenset[Constraint]] = frozenset(Constraint)
    deterministic: ClassVar[bool] = True

    def __init__(self, rule: str) -> None:
        normalized = rule.upper()
        if normalized not in DISPATCH_RULES:
            raise ValueError(f"未知调度规则 {rule!r}，可选 {DISPATCH_RULES}。")
        self.rule = normalized
        self.name = normalized
        self.label_zh = RULE_LABELS[normalized]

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
        check_objective(instance, objective, rule=self.rule)
        started = time.perf_counter()
        encoding = dispatch_encoding(instance, self.rule)
        schedule = decode(instance, encoding)
        metrics = compute_metrics(instance, schedule)
        elapsed = time.perf_counter() - started
        value = metrics.objective_value(objective)
        return SolveResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objective=objective,
            objective_value=value,
            schedule=schedule,
            metrics=metrics,
            status="feasible",
            runtime_seconds=elapsed,
            seed=seed,
            history=(
                HistoryPoint(
                    step=0,
                    elapsed_seconds=elapsed,
                    best_value=value,
                    current_value=value,
                    note="constructive dispatch",
                ),
            ),
            parameters={"rule": self.rule},
            solver_metadata={
                "optimality_proven": False,
                "note": "调度规则只生成一个可行解，不提供最优性证明。",
                "time_limit": time_limit,
            },
            solution_encoding=encoding,
        )
