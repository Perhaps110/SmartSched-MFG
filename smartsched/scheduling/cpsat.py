"""Google OR-Tools CP-SAT model for JSSP and FJSP.

Model summary
-------------
* Each operation has integer ``start`` and ``end`` variables.
* Exactly one machine is selected from the eligible set.
* Job routes are enforced with ``start(next) >= end(previous)``.
* Machine capacity is enforced with optional intervals and ``NoOverlap``.
* Planned downtime is a fixed interval in the same ``NoOverlap``.
* Sequence-dependent setup is modelled with a per-machine circuit.  The depot
  arc carries the initial family; every real arc carries the changeover gap.

The setup gap is a minimum separation, not a resource-consuming task.  This is
the same convention used by the decoder and the validator, so a solution
accepted by one is measurable by all three.
"""

from __future__ import annotations

import math
import time
from collections import defaultdict
from importlib.metadata import PackageNotFoundError, version
from typing import Any, ClassVar

from ortools.sat.python import cp_model

from ..exceptions import SolverError
from ..metrics import compute_metrics
from ..models import (
    Constraint,
    Instance,
    Objective,
    Operation,
    Schedule,
    ScheduleEntry,
)
from ..results import HistoryPoint, SolveResult
from .base import BaseScheduler, check_objective
from .encoding import best_dispatch_encoding, decode, flatten_operations


def _ortools_version() -> str:
    try:
        return version("ortools")
    except PackageNotFoundError:  # pragma: no cover - only when packaging is broken
        return "unknown"


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not intervals:
        return []
    ordered = sorted(intervals)
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def _certificate(status: int, value: float, bound: float) -> tuple[bool, float]:
    """仅在整数目标的上下界闭合且求解器确认时发布最优性证明。"""
    if not (math.isfinite(value) and math.isfinite(bound)) or bound > value:
        raise SolverError("求解器上下界无效")
    gap = (value - bound) / max(1.0, abs(value))
    return status == cp_model.OPTIMAL and value == bound and abs(value) < 2**53, gap


class _SolutionCollector(cp_model.CpSolverSolutionCallback):
    """Record a real CP-SAT trajectory for convergence charts."""

    def __init__(self) -> None:
        super().__init__()
        self.points: list[HistoryPoint] = []

    def on_solution_callback(self) -> None:
        self.points.append(
            HistoryPoint(
                step=len(self.points) + 1,
                elapsed_seconds=float(self.WallTime()),
                best_value=float(self.ObjectiveValue()),
                current_value=float(self.ObjectiveValue()),
                bound=float(self.BestObjectiveBound()),
            )
        )


class CPSATScheduler(BaseScheduler):
    """Exact constraint-programming scheduler using OR-Tools CP-SAT."""

    name: ClassVar[str] = "CP-SAT"
    label_zh: ClassVar[str] = "CP-SAT 约束规划 / Constraint Programming"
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
        check_objective(instance, objective)
        tolerance = float(parameters.get("relative_gap_limit", 0))
        if not math.isfinite(tolerance) or not 0 <= tolerance <= 1:
            raise ValueError("relative_gap_limit 必须是 [0, 1] 内的有限数")
        if not math.isfinite(time_limit) or time_limit <= 0:
            raise ValueError("time_limit 必须为正数。")
        started = time.perf_counter()
        model = cp_model.CpModel()
        operations = flatten_operations(instance)
        job_groups: list[tuple[int, ...]] = []
        cursor = 0
        for job in instance.jobs:
            job_groups.append(tuple(range(cursor, cursor + len(job.operations))))
            cursor += len(job.operations)

        horizon = self._safe_horizon(instance)
        starts: dict[int, cp_model.IntVar] = {}
        ends: dict[int, cp_model.IntVar] = {}
        assignments: dict[tuple[int, str], cp_model.IntVar] = {}
        machine_intervals: dict[str, list[cp_model.IntervalVar]] = defaultdict(list)

        for operation_index, operation in enumerate(operations):
            start = model.NewIntVar(0, horizon, f"start_{operation_index}")
            end = model.NewIntVar(0, horizon, f"end_{operation_index}")
            starts[operation_index] = start
            ends[operation_index] = end
            assign_vars: list[cp_model.IntVar] = []
            for machine_id in operation.eligible_machines:
                assignment = model.NewBoolVar(
                    f"assign_{operation_index}_{machine_id}"
                )
                assignments[(operation_index, machine_id)] = assignment
                assign_vars.append(assignment)
                interval = model.NewOptionalIntervalVar(
                    start,
                    operation.processing_times[machine_id],
                    end,
                    assignment,
                    f"interval_{operation_index}_{machine_id}",
                )
                machine_intervals[machine_id].append(interval)
            model.AddExactlyOne(assign_vars)
            model.Add(
                end
                == start
                + sum(
                    operation.processing_times[machine_id] * assignment
                    for machine_id, assignment in zip(
                        operation.eligible_machines,
                        assign_vars,
                    )
                )
            )

        # Job precedence and job release dates.
        for job, group in zip(instance.jobs, job_groups):
            model.Add(starts[group[0]] >= job.release_time)
            for previous, current in zip(group, group[1:]):
                model.Add(starts[current] >= ends[previous])

        # Machine capacity, downtime, and initial availability.
        for machine in instance.machines:
            blocking = [(0, machine.available_from)] if machine.available_from > 0 else []
            blocking.extend(machine.unavailable_times)
            for window_start, window_end in _merge_intervals(blocking):
                machine_intervals[machine.id].append(
                    model.NewFixedSizeIntervalVar(
                        window_start,
                        window_end - window_start,
                        f"down_{machine.id}_{window_start}",
                    )
                )
            if machine_intervals[machine.id]:
                model.AddNoOverlap(machine_intervals[machine.id])

        has_setup = any(value > 0 for value in instance.setup_times.values())
        if has_setup:
            self._add_setup_circuits(
                model,
                instance,
                operations,
                starts,
                ends,
                assignments,
            )

        job_completions = [ends[group[-1]] for group in job_groups]
        if objective == Objective.MAKESPAN:
            makespan = model.NewIntVar(0, horizon, "makespan")
            model.AddMaxEquality(makespan, job_completions)
            model.Minimize(makespan)
        elif objective == Objective.TOTAL_COMPLETION:
            model.Minimize(sum(job_completions))
        elif objective in {
            Objective.TOTAL_TARDINESS,
            Objective.WEIGHTED_TARDINESS,
        }:
            tardiness_terms: list[cp_model.IntVar] = []
            for job, completion in zip(instance.jobs, job_completions):
                if job.due_date is None:
                    continue
                tardiness = model.NewIntVar(
                    0, max(0, horizon - job.due_date), f"tardy_{job.id}"
                )
                model.AddMaxEquality(tardiness, [completion - job.due_date, 0])
                if objective == Objective.WEIGHTED_TARDINESS:
                    tardiness_terms.append(tardiness * job.priority)
                else:
                    tardiness_terms.append(tardiness)
            model.Minimize(sum(tardiness_terms) if tardiness_terms else 0)
        else:  # pragma: no cover - Objective enum prevents this
            raise ValueError(f"不支持的优化目标：{objective}")

        if parameters.get("use_hint", True):
            self._add_dispatch_hint(
                instance, operations, model, starts, ends, assignments, objective
            )

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit)
        solver.parameters.num_search_workers = int(parameters.get("num_search_workers", 1))
        solver.parameters.random_seed = int(seed if seed is not None else 0)
        solver.parameters.log_search_progress = bool(
            parameters.get("log_search_progress", False)
        )
        solver.parameters.relative_gap_limit = tolerance
        solver.parameters.absolute_gap_limit = 0.0

        collector = _SolutionCollector()
        status = solver.Solve(model, collector)
        status_name = solver.StatusName(status)

        if status in {cp_model.INFEASIBLE, cp_model.MODEL_INVALID, cp_model.UNKNOWN}:
            raise SolverError(
                f"CP-SAT 未找到可行解，状态：{status_name}。"
                " 请检查实例约束或时间限制。"
            )
        if not (status == cp_model.OPTIMAL or status == cp_model.FEASIBLE):
            raise SolverError(f"CP-SAT 返回未处理状态：{status_name}。")

        schedule = self._extract_schedule(
            instance,
            operations,
            assignments,
            starts,
            ends,
            solver,
        )
        metrics = compute_metrics(instance, schedule)
        elapsed = time.perf_counter() - started
        best_bound = float(solver.BestObjectiveBound())
        objective_value = metrics.objective_value(objective)
        if objective_value != solver.ObjectiveValue():
            raise SolverError("排程复算目标与 CP-SAT 目标不一致")
        # CP-SAT 达到用户设置的正容差也可能返回 OPTIMAL。必须另查上下界。
        optimal, relative_gap = _certificate(status, objective_value, best_bound)
        reason = "proven" if optimal else (
            "gap_limit" if status == cp_model.OPTIMAL and tolerance else "feasible"
        )
        history = list(collector.points)
        if not history or history[-1].best_value != objective_value or history[-1].bound != best_bound:
            history.append(
                HistoryPoint(
                    step=len(history) + 1,
                    elapsed_seconds=float(solver.WallTime()),
                    best_value=objective_value,
                    bound=best_bound,
                )
            )

        return SolveResult(
            algorithm=self.name,
            algorithm_label=self.label_zh,
            instance_name=instance.name,
            objective=objective,
            objective_value=objective_value,
            schedule=schedule,
            metrics=metrics,
            status="optimal" if optimal else "feasible",
            runtime_seconds=elapsed,
            seed=seed,
            history=tuple(history),
            parameters={
                "time_limit": time_limit,
                "relative_gap_limit": tolerance,
                "num_search_workers": solver.parameters.num_search_workers,
                "random_seed": solver.parameters.random_seed,
                "use_hint": bool(parameters.get("use_hint", True)),
                "objective": objective.value,
                "has_setup": has_setup,
            },
            solver_metadata={
                "solver": "OR-Tools CP-SAT",
                "ortools_version": _ortools_version(),
                "status": status_name,
                "optimality_proven": optimal,
                "stop_reason": reason,
                "relative_gap_limit": tolerance,
                "best_bound": best_bound,
                "relative_gap": relative_gap,
                "wall_time_seconds": float(solver.WallTime()),
                "branches": int(solver.NumBranches()),
                "conflicts": int(solver.NumConflicts()),
                "num_search_workers": int(solver.parameters.num_search_workers),
                "has_setup": has_setup,
            },
        )

    # ------------------------------------------------------------------
    # Model construction helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _safe_horizon(instance: Instance) -> int:
        operations = instance.operations
        max_setup = max(instance.setup_times.values(), default=0)
        max_release = max(job.release_time for job in instance.jobs)
        max_available = max(machine.available_from for machine in instance.machines)
        max_downtime_end = max(
            (
                interval.end
                for machine in instance.machines
                for interval in machine.unavailable
            ),
            default=0,
        )
        # Any feasible serial schedule is bounded by the sum of all
        # processing times plus at most one setup gap per operation.
        return (
            max_release
            + max_available
            + max_downtime_end
            + sum(operation.max_duration for operation in operations)
            + (len(operations) + 1) * max_setup
            + 1
        )

    @staticmethod
    def _add_setup_circuits(
        model: cp_model.CpModel,
        instance: Instance,
        operations: tuple[Operation, ...],
        starts: dict[int, cp_model.IntVar],
        ends: dict[int, cp_model.IntVar],
        assignments: dict[tuple[int, str], cp_model.IntVar],
    ) -> None:
        """Add per-machine sequence circuits and setup constraints.

        Only machines that can process at least one operation get a circuit.
        The depot node represents "start/end of the machine sequence".
        """
        by_machine: dict[str, list[int]] = {}
        for index, operation in enumerate(operations):
            for machine_id in operation.eligible_machines:
                by_machine.setdefault(machine_id, []).append(index)

        for machine in instance.machines:
            indices = by_machine.get(machine.id)
            if not indices:
                continue
            depot = len(operations) + 1
            arcs: list[tuple[int, int, cp_model.IntVar]] = []
            active_vars: list[cp_model.IntVar] = []
            for index in indices:
                assignment = assignments[(index, machine.id)]
                active_vars.append(assignment)
                loop = model.NewBoolVar(f"self_{machine.id}_{index}")
                model.Add(loop == assignment.Not())
                arcs.append((index, index, loop))
                for other in indices:
                    if index == other:
                        continue
                    # Same-job precedence forbids a later operation from preceding an earlier one.
                    if (
                        operations[index].job_id == operations[other].job_id
                        and operations[index].sequence > operations[other].sequence
                    ):
                        continue
                    arc = model.NewBoolVar(f"arc_{machine.id}_{index}_{other}")
                    model.AddImplication(arc, assignment)
                    model.AddImplication(
                        arc,
                        assignments[(other, machine.id)],
                    )
                    gap = instance.setup_time(
                        operations[index].setup_family,
                        operations[other].setup_family,
                    )
                    model.Add(starts[other] >= ends[index] + gap).OnlyEnforceIf(arc)
                    arcs.append((index, other, arc))
                out_arc = model.NewBoolVar(f"out_{machine.id}_{index}")
                in_arc = model.NewBoolVar(f"in_{machine.id}_{index}")
                model.AddImplication(out_arc, assignment)
                model.AddImplication(in_arc, assignment)
                initial_gap = instance.setup_time(
                    machine.initial_family,
                    operations[index].setup_family,
                )
                model.Add(
                    starts[index] >= machine.available_from + initial_gap
                ).OnlyEnforceIf(out_arc)
                arcs.append((depot, index, out_arc))
                arcs.append((index, depot, in_arc))

            has_any = model.NewBoolVar(f"working_{machine.id}")
            model.AddMaxEquality(has_any, active_vars)
            depot_loop = model.NewBoolVar(f"depot_self_{machine.id}")
            model.Add(depot_loop == has_any.Not())
            arcs.append((depot, depot, depot_loop))
            model.AddCircuit(arcs)

    @staticmethod
    def _add_dispatch_hint(
        instance: Instance,
        operations: tuple[Operation, ...],
        model: cp_model.CpModel,
        starts: dict[int, cp_model.IntVar],
        ends: dict[int, cp_model.IntVar],
        assignments: dict[tuple[int, str], cp_model.IntVar],
        objective: Objective = Objective.MAKESPAN,
    ) -> None:
        try:
            encoding, _ = best_dispatch_encoding(instance, objective)
            schedule = decode(instance, encoding)
        except Exception:  # pragma: no cover - hints must never break solving
            return
        entries = schedule.entry_by_operation()
        for index, operation in enumerate(operations):
            entry = entries.get(operation.id)
            if entry is None:
                continue
            model.AddHint(starts[index], entry.start)
            model.AddHint(ends[index], entry.end)
            for machine_id in operation.eligible_machines:
                model.AddHint(
                    assignments[(index, machine_id)],
                    1 if entry.machine_id == machine_id else 0,
                )

    @staticmethod
    def _extract_schedule(
        instance: Instance,
        operations: tuple[Operation, ...],
        assignments: dict[tuple[int, str], cp_model.IntVar],
        starts: dict[int, cp_model.IntVar],
        ends: dict[int, cp_model.IntVar],
        solver: cp_model.CpSolver,
    ) -> Schedule:
        entries: list[ScheduleEntry] = []
        for index, operation in enumerate(operations):
            chosen = None
            for machine_id in operation.eligible_machines:
                if solver.Value(assignments[(index, machine_id)]) == 1:
                    chosen = machine_id
                    break
            if chosen is None:  # pragma: no cover - model enforces exactly one
                raise SolverError(f"工序 {operation.id} 没有机器分配。")
            start = int(round(solver.Value(starts[index])))
            end = int(round(solver.Value(ends[index])))
            entries.append(
                ScheduleEntry(
                    operation_id=operation.id,
                    job_id=operation.job_id,
                    machine_id=chosen,
                    start=start,
                    end=end,
                    processing_time=operation.processing_times[chosen],
                )
            )
        return Schedule(tuple(entries))
