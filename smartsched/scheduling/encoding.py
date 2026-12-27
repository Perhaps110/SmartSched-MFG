"""Encoding, decoding and constructive dispatching for shop scheduling.

Chromosome representation
-------------------------
``os`` (operation sequence)
    A permutation of job labels.  Job ``j`` occurs ``n_j`` times; the k-th
    occurrence means the k-th operation of that job.  Every such permutation is
    precedence-feasible.
``machines``
    One machine id per operation in canonical flattened order (jobs in input
    order, operations in route order).  Each value must be eligible.

This representation matches the standard operation-based FJSP encoding while
keeping the machine gene attached to the real operation rather than to a
positionslot.  That avoids the classic bug where a job-sequence crossover
assigns a machine that is ineligible for the new position.
"""

from __future__ import annotations

import math
import random
import time
from bisect import bisect_left
from dataclasses import dataclass
from typing import Iterable, Sequence

from ..exceptions import EncodingError
from ..metrics import Metrics, compute_metrics
from ..models import (
    Instance,
    Objective,
    Operation,
    Schedule,
    ScheduleEntry,
)

DISPATCH_RULES = ("FCFS", "SPT", "LPT", "EDD", "MWKR")


@dataclass(frozen=True)
class Encoding:
    """A precedence-feasible chromosome."""

    os: tuple[int, ...]
    machines: tuple[str, ...]


def flatten_operations(instance: Instance) -> tuple[Operation, ...]:
    return tuple(op for job in instance.jobs for op in job.operations)


def _layout(instance: Instance) -> tuple[tuple[int, ...], ...]:
    """Return global operation indices grouped by job."""
    groups: list[tuple[int, ...]] = []
    cursor = 0
    for job in instance.jobs:
        length = len(job.operations)
        groups.append(tuple(range(cursor, cursor + length)))
        cursor += length
    return tuple(groups)


def validate_encoding(instance: Instance, encoding: Encoding) -> None:
    total = instance.num_operations
    if len(encoding.os) != total or len(encoding.machines) != total:
        raise EncodingError(
            f"编码长度必须等于工序总数 {total}，实际为 "
            f"os={len(encoding.os)}, machines={len(encoding.machines)}。"
        )
    counts = [0] * instance.num_jobs
    for label in encoding.os:
        if not isinstance(label, int) or not 0 <= label < instance.num_jobs:
            raise EncodingError(f"非法工件标签 {label!r}。")
        counts[label] += 1
    expected_counts = [len(job.operations) for job in instance.jobs]
    if counts != expected_counts:
        raise EncodingError(
            f"工件标签出现次数与工艺路线不一致：{counts} != {expected_counts}。"
        )
    operations = flatten_operations(instance)
    for index, (operation, machine_id) in enumerate(
        zip(operations, encoding.machines)
    ):
        if machine_id not in operation.processing_times:
            raise EncodingError(
                f"机器选择基因 {index} 把工序 {operation.id} 分给了不具备加工能力的"
                f"设备 {machine_id!r}。"
            )


def find_start(
    earliest: int,
    duration: int,
    unavailable: Sequence[tuple[int, int]],
) -> int:
    """Earliest start >= ``earliest`` with no overlap with unavailable windows.

    Setup is a minimum separation gap, not a separately occupied processing
    interval.  Availability therefore blocks processing only; this rule is
    identical in the decoder, validator and CP-SAT model.
    """
    start = earliest
    for left, right in unavailable:
        if right <= start:
            continue
        if start + duration <= left:
            break
        start = right
    return start


def decode(
    instance: Instance,
    encoding: Encoding,
    *,
    verify: bool = True,
    active: bool = True,
) -> Schedule:
    """Decode into an active (left-shift) or semi-active list schedule.

    When ``active=True`` (default), each operation is inserted into the earliest
    feasible idle gap on its assigned machine that respects job precedence,
    release time, machine availability/downtime, and sequence-dependent setup
    gaps before and after the inserted operation.  ``active=False`` preserves
    the legacy append-only semi-active decoding.
    """
    if verify:
        validate_encoding(instance, encoding)
    groups = _layout(instance)
    flattened = flatten_operations(instance)
    next_operation = [0] * instance.num_jobs
    job_ready = [job.release_time for job in instance.jobs]
    machine_state: dict[str, dict[str, object]] = {
        machine.id: {
            "avail_from": machine.available_from,
            "init_family": machine.initial_family,
            "unavailable": machine.unavailable_times,
            "intervals": [],  # list of (start, end, setup_family) sorted by start
        }
        for machine in instance.machines
    }
    entries: list[ScheduleEntry] = []

    for label in encoding.os:
        job_index = label
        job = instance.jobs[job_index]
        occurrence = next_operation[job_index]
        if occurrence >= len(groups[job_index]):
            raise EncodingError(f"工件 {job.id} 的工序标签出现次数过多。")
        global_index = groups[job_index][occurrence]
        operation = flattened[global_index]
        machine_id = encoding.machines[global_index]
        state = machine_state.get(machine_id)
        if state is None:
            raise EncodingError(f"编码引用了未知设备 {machine_id}。")
        if machine_id not in operation.processing_times:
            raise EncodingError(
                f"工序 {operation.id} 不能在设备 {machine_id} 上加工。"
            )
        duration = operation.processing_times[machine_id]
        unavailable = state["unavailable"]  # type: ignore[assignment]
        intervals: list[tuple[int, int, str]] = state["intervals"]  # type: ignore[assignment]
        ready_j = job_ready[job_index]
        op_family = operation.setup_family

        if not active:
            if intervals:
                prev_end, prev_family = intervals[-1][1], intervals[-1][2]
            else:
                prev_end = int(state["avail_from"])  # type: ignore[arg-type]
                prev_family = str(state["init_family"])
            setup_gap = instance.setup_time(prev_family, op_family)
            earliest = max(ready_j, prev_end + setup_gap)
            start = find_start(earliest, duration, unavailable)  # type: ignore[arg-type]
            end = start + duration
            intervals.append((start, end, op_family))
        else:
            avail_from = int(state["avail_from"])  # type: ignore[arg-type]
            init_family = str(state["init_family"])
            inserted_pos = len(intervals)
            chosen_start = 0
            chosen_end = 0
            # 工件最早完工时刻晚于下一道工序开工时，前面的空档必定放不下。
            # 用单元素元组做下界，保留恰好能接上的空档。
            first_gap = bisect_left(intervals, (ready_j + duration,))
            for idx in range(first_gap, len(intervals) + 1):
                if idx == 0:
                    prev_end = avail_from
                    prev_family = init_family
                else:
                    prev_end = intervals[idx - 1][1]
                    prev_family = intervals[idx - 1][2]
                setup_before = instance.setup_time(prev_family, op_family)
                earliest = max(ready_j, prev_end + setup_before)
                cand_start = find_start(earliest, duration, unavailable)  # type: ignore[arg-type]
                cand_end = cand_start + duration
                if idx < len(intervals):
                    next_start, _, next_family = intervals[idx]
                    setup_after = instance.setup_time(op_family, next_family)
                    if cand_end + setup_after > next_start:
                        continue
                chosen_start = cand_start
                chosen_end = cand_end
                inserted_pos = idx
                break
            start = chosen_start
            end = chosen_end
            intervals.insert(inserted_pos, (start, end, op_family))

        entries.append(
            ScheduleEntry(
                operation_id=operation.id,
                job_id=job.id,
                machine_id=machine_id,
                start=start,
                end=end,
                processing_time=duration,
            )
        )
        next_operation[job_index] += 1
        job_ready[job_index] = end

    if sum(next_operation) != instance.num_operations:
        raise EncodingError("解码后仍有工序未排程。")
    return Schedule(tuple(entries))


@dataclass(frozen=True)
class DecodedLayout:
    """Lightweight decoded schedule arrays for fast evaluation and CP analysis."""

    starts: tuple[int, ...]
    ends: tuple[int, ...]
    machine_indices: tuple[int, ...]
    machine_sequences: tuple[tuple[int, ...], ...]
    job_completions: tuple[int, ...]
    makespan: int
    total_completion: int
    total_tardiness: int
    weighted_tardiness: int

    def objective_value(self, objective: Objective) -> float:
        if objective == Objective.MAKESPAN:
            return float(self.makespan)
        if objective == Objective.TOTAL_COMPLETION:
            return float(self.total_completion)
        if objective == Objective.TOTAL_TARDINESS:
            return float(self.total_tardiness)
        return float(self.weighted_tardiness)


class FastEvaluator:
    """Pre-indexed lightweight decoder and objective evaluator for an Instance.

    Eliminates repeated object creation and full IE-metric computation inside
    metaheuristic search loops while staying 100% consistent with ``decode``
    and ``compute_metrics``.
    """

    def __init__(self, instance: Instance) -> None:
        self.instance = instance
        self.num_jobs = instance.num_jobs
        self.num_machines = instance.num_machines
        self.num_operations = instance.num_operations

        self.machine_ids: tuple[str, ...] = tuple(m.id for m in instance.machines)
        self.machine_to_idx: dict[str, int] = {
            mid: idx for idx, mid in enumerate(self.machine_ids)
        }
        self.machine_avail_from: tuple[int, ...] = tuple(
            m.available_from for m in instance.machines
        )
        self.machine_unavail: tuple[tuple[tuple[int, int], ...], ...] = tuple(
            m.unavailable_times for m in instance.machines
        )

        # Build integer setup family table
        family_names: list[str] = []
        family_to_idx: dict[str, int] = {}

        def _reg_family(name: str) -> int:
            idx = family_to_idx.get(name)
            if idx is None:
                idx = len(family_names)
                family_names.append(name)
                family_to_idx[name] = idx
            return idx

        for m in instance.machines:
            _reg_family(m.initial_family)
        for job in instance.jobs:
            for op in job.operations:
                _reg_family(op.setup_family)
        for f1, f2 in instance.setup_times:
            _reg_family(f1)
            _reg_family(f2)

        n_fam = len(family_names)
        setup_mat = [[0] * n_fam for _ in range(n_fam)]
        for i, f1 in enumerate(family_names):
            for j, f2 in enumerate(family_names):
                setup_mat[i][j] = instance.setup_time(f1, f2)
        self.setup_matrix: tuple[tuple[int, ...], ...] = tuple(
            tuple(row) for row in setup_mat
        )
        self.has_setup: bool = any(
            v > 0 for row in self.setup_matrix for v in row
        )
        self.machine_init_family: tuple[int, ...] = tuple(
            family_to_idx[m.initial_family] for m in instance.machines
        )

        # Flatten jobs & operations
        job_ops: list[tuple[int, ...]] = []
        op_job: list[int] = []
        op_seq_in_job: list[int] = []
        op_family: list[int] = []
        op_durations: list[dict[int, int]] = []
        op_eligible: list[tuple[int, ...]] = []
        op_fastest_machine: list[str] = []

        cursor = 0
        for j_idx, job in enumerate(instance.jobs):
            group: list[int] = []
            for s_idx, op in enumerate(job.operations):
                group.append(cursor)
                op_job.append(j_idx)
                op_seq_in_job.append(s_idx)
                op_family.append(family_to_idx[op.setup_family])
                dmap = {
                    self.machine_to_idx[mid]: dur
                    for mid, dur in op.processing_times.items()
                }
                op_durations.append(dmap)
                op_eligible.append(tuple(self.machine_to_idx[m] for m in op.eligible_machines))
                op_fastest_machine.append(op.fastest_machine)
                cursor += 1
            job_ops.append(tuple(group))

        self.job_ops: tuple[tuple[int, ...], ...] = tuple(job_ops)
        self.job_release: tuple[int, ...] = tuple(j.release_time for j in instance.jobs)
        self.job_due: tuple[int | None, ...] = tuple(j.due_date for j in instance.jobs)
        self.job_priority: tuple[int, ...] = tuple(j.priority for j in instance.jobs)
        self.op_job: tuple[int, ...] = tuple(op_job)
        self.op_seq_in_job: tuple[int, ...] = tuple(op_seq_in_job)
        self.op_family: tuple[int, ...] = tuple(op_family)
        self.op_durations: tuple[dict[int, int], ...] = tuple(op_durations)
        self.op_eligible: tuple[tuple[int, ...], ...] = tuple(op_eligible)
        self.op_fastest_machine: tuple[str, ...] = tuple(op_fastest_machine)
        self.flexible_ops: tuple[int, ...] = tuple(
            i for i, elig in enumerate(op_eligible) if len(elig) > 1
        )

    def _decode_core(
        self, encoding: Encoding, *, active: bool = True
    ) -> tuple[
        list[int],
        list[int],
        list[int],
        list[list[tuple[int, int, int, int]]],
        list[int],
    ]:
        n_ops = self.num_operations
        n_jobs = self.num_jobs
        n_mach = self.num_machines

        starts = [0] * n_ops
        ends = [0] * n_ops
        mach_indices = [0] * n_ops
        next_op = [0] * n_jobs
        job_ready = list(self.job_release)
        # Per machine: list of (start, end, family_idx, global_op_idx)
        mach_intervals: list[list[tuple[int, int, int, int]]] = [
            [] for _ in range(n_mach)
        ]

        job_ops = self.job_ops
        op_durations = self.op_durations
        op_family = self.op_family
        m_to_idx = self.machine_to_idx
        avail_from = self.machine_avail_from
        init_fam = self.machine_init_family
        unavail_all = self.machine_unavail
        setup_mat = self.setup_matrix
        has_setup = self.has_setup
        machines_gene = encoding.machines

        for j_idx in encoding.os:
            occ = next_op[j_idx]
            g_idx = job_ops[j_idx][occ]
            m_idx = m_to_idx[machines_gene[g_idx]]
            dur = op_durations[g_idx][m_idx]
            fam = op_family[g_idx]
            ready_j = job_ready[j_idx]
            intervals = mach_intervals[m_idx]
            unavail = unavail_all[m_idx]

            if not active:
                if intervals:
                    prev_end = intervals[-1][1]
                    prev_fam = intervals[-1][2]
                else:
                    prev_end = avail_from[m_idx]
                    prev_fam = init_fam[m_idx]
                gap = setup_mat[prev_fam][fam] if has_setup else 0
                earliest = ready_j if ready_j >= prev_end + gap else prev_end + gap
                if unavail:
                    start = find_start(earliest, dur, unavail)
                else:
                    start = earliest
                end = start + dur
                intervals.append((start, end, fam, g_idx))
            else:
                m_avail = avail_from[m_idx]
                m_init_fam = init_fam[m_idx]
                n_int = len(intervals)
                ins_pos = n_int
                c_start = 0
                c_end = 0
                # 与 decode 使用同一完工下界，后续仍逐个检查换型和停机。
                first_gap = bisect_left(intervals, (ready_j + dur,))
                for idx in range(first_gap, n_int + 1):
                    if idx == 0:
                        prev_end = m_avail
                        prev_fam = m_init_fam
                    else:
                        prev_end = intervals[idx - 1][1]
                        prev_fam = intervals[idx - 1][2]
                    gap_before = setup_mat[prev_fam][fam] if has_setup else 0
                    earliest = ready_j if ready_j >= prev_end + gap_before else prev_end + gap_before
                    if unavail:
                        cand_start = find_start(earliest, dur, unavail)
                    else:
                        cand_start = earliest
                    cand_end = cand_start + dur
                    if idx < n_int:
                        next_start, _, next_fam, _ = intervals[idx]
                        gap_after = setup_mat[fam][next_fam] if has_setup else 0
                        if cand_end + gap_after > next_start:
                            continue
                    c_start = cand_start
                    c_end = cand_end
                    ins_pos = idx
                    break
                start = c_start
                end = c_end
                intervals.insert(ins_pos, (start, end, fam, g_idx))

            starts[g_idx] = start
            ends[g_idx] = end
            mach_indices[g_idx] = m_idx
            next_op[j_idx] = occ + 1
            job_ready[j_idx] = end

        return starts, ends, mach_indices, mach_intervals, job_ready

    def evaluate_objective(
        self,
        encoding: Encoding,
        objective: Objective,
        *,
        active: bool = True,
    ) -> float:
        _, _, _, _, job_comp = self._decode_core(encoding, active=active)
        if objective == Objective.MAKESPAN:
            return float(max(job_comp) if job_comp else 0)
        if objective == Objective.TOTAL_COMPLETION:
            return float(sum(job_comp))
        if objective == Objective.TOTAL_TARDINESS:
            total = 0
            for comp, due in zip(job_comp, self.job_due):
                if due is not None and comp > due:
                    total += comp - due
            return float(total)
        # WEIGHTED_TARDINESS
        total = 0
        for comp, due, prio in zip(job_comp, self.job_due, self.job_priority):
            if due is not None and comp > due:
                total += (comp - due) * prio
        return float(total)

    def evaluate_multi(
        self,
        encoding: Encoding,
        objectives: Sequence[Objective],
        *,
        active: bool = True,
    ) -> tuple[float, ...]:
        _, _, _, _, job_comp = self._decode_core(encoding, active=active)
        makespan = float(max(job_comp) if job_comp else 0)
        total_comp = float(sum(job_comp))
        res: list[float] = []
        for obj in objectives:
            if obj == Objective.MAKESPAN:
                res.append(makespan)
            elif obj == Objective.TOTAL_COMPLETION:
                res.append(total_comp)
            elif obj == Objective.TOTAL_TARDINESS:
                t = 0
                for comp, due in zip(job_comp, self.job_due):
                    if due is not None and comp > due:
                        t += comp - due
                res.append(float(t))
            else:
                t = 0
                for comp, due, prio in zip(job_comp, self.job_due, self.job_priority):
                    if due is not None and comp > due:
                        t += (comp - due) * prio
                res.append(float(t))
        return tuple(res)

    def decode_detailed(
        self,
        encoding: Encoding,
        *,
        active: bool = True,
    ) -> DecodedLayout:
        starts, ends, mach_indices, mach_intervals, job_comp = self._decode_core(
            encoding, active=active
        )
        makespan = max(job_comp) if job_comp else 0
        total_comp = sum(job_comp)
        total_tardy = 0
        weighted_tardy = 0
        for comp, due, prio in zip(job_comp, self.job_due, self.job_priority):
            if due is not None and comp > due:
                t = comp - due
                total_tardy += t
                weighted_tardy += t * prio
        mach_seqs = tuple(
            tuple(item[3] for item in intervals) for intervals in mach_intervals
        )
        return DecodedLayout(
            starts=tuple(starts),
            ends=tuple(ends),
            machine_indices=tuple(mach_indices),
            machine_sequences=mach_seqs,
            job_completions=tuple(job_comp),
            makespan=makespan,
            total_completion=total_comp,
            total_tardiness=total_tardy,
            weighted_tardiness=weighted_tardy,
        )


def evaluate(
    instance: Instance, encoding: Encoding, objective: Objective
) -> tuple[Schedule, Metrics, float]:
    schedule = decode(instance, encoding)
    metrics = compute_metrics(instance, schedule)
    return schedule, metrics, metrics.objective_value(objective)


def dispatch_rules(instance: Instance) -> tuple[str, ...]:
    """不在无交期的基准上用隐式平局代替 EDD。"""
    return tuple(r for r in DISPATCH_RULES if r != "EDD" or instance.due_dates_present)


def dispatch_encoding(instance: Instance, rule: str) -> Encoding:
    """Build a priority-list chromosome for one of the classic rules.

    For FJSP the rule chooses the fastest eligible machine for the current
    operation and the job priority is based on that fastest duration.  This is
    a transparent, reproducible v1 interpretation; it is *not* a claim that
    the rule uses machine congestion when ranking jobs.
    """
    if rule == "EDD" and not instance.due_dates_present:
        raise ValueError("EDD 需要所有订单都有交期。")
    if rule not in DISPATCH_RULES:
        raise ValueError(f"未知调度规则 {rule!r}，可选 {DISPATCH_RULES}。")
    machines = tuple(op.fastest_machine for op in flatten_operations(instance))
    next_operation = [0] * instance.num_jobs
    os_labels: list[int] = []
    remaining_work = [
        sum(op.min_duration for op in job.operations) for job in instance.jobs
    ]

    for _ in range(instance.num_operations):
        candidates: list[tuple[tuple[float, ...], int]] = []
        for job_index, job in enumerate(instance.jobs):
            if next_operation[job_index] >= len(job.operations):
                continue
            operation = job.operations[next_operation[job_index]]
            duration = operation.min_duration
            due = float(job.due_date) if job.due_date is not None else math.inf
            priority_tie = -float(job.priority)
            if rule == "FCFS":
                key: tuple[float, ...] = (
                    float(job.release_time),
                    priority_tie,
                    float(job_index),
                )
            elif rule == "SPT":
                key = (float(duration), priority_tie, due, float(job_index))
            elif rule == "LPT":
                key = (-float(duration), priority_tie, due, float(job_index))
            elif rule == "EDD":
                key = (due, priority_tie, float(job.release_time), float(job_index))
            else:  # MWKR
                key = (
                    -float(remaining_work[job_index]),
                    due,
                    priority_tie,
                    float(job_index),
                )
            key = key + (float(job_index),)
            candidates.append((key, job_index))
        _, chosen = min(candidates, key=lambda item: item[0])
        operation = instance.jobs[chosen].operations[next_operation[chosen]]
        os_labels.append(chosen)
        next_operation[chosen] += 1
        remaining_work[chosen] -= operation.min_duration

    return Encoding(os=tuple(os_labels), machines=machines)


class SearchBudget:
    """统一记录候选评价次数。固定次数时关闭缓存，使重复候选同样消耗预算。"""

    def __init__(
        self,
        instance: Instance,
        objective: Objective,
        started: float,
        time_limit: float,
        max_evaluations: int | None,
    ) -> None:
        if max_evaluations is not None and (type(max_evaluations) is not int or max_evaluations < 1):
            raise ValueError("max_evaluations 必须是正整数。")
        if not time_limit > 0:
            raise ValueError("time_limit 必须为正数。")
        self.evaluator = FastEvaluator(instance)
        self.objective = objective
        self.deadline = started + time_limit
        self.limit = max_evaluations
        self.count = 0
        self.phase = "initial"
        self.phases: dict[str, int] = {}
        self.cache: dict[Encoding, float] = {}

    @property
    def stopped(self) -> bool:
        # 初次评价必须产出一个可行解。墙钟时限无法中断单次解码。
        return (self.limit is not None and self.count >= self.limit) or (
            self.count > 0 and time.perf_counter() >= self.deadline
        )

    def evaluate(self, encoding: Encoding) -> float:
        if self.limit is not None and self.count >= self.limit:
            raise RuntimeError("候选评价次数已达到上限")
        if encoding in self.cache:
            return self.cache[encoding]
        value = self.evaluator.evaluate_objective(encoding, self.objective)
        self.count += 1
        self.phases[self.phase] = self.phases.get(self.phase, 0) + 1
        if self.limit is None:
            self.cache[encoding] = value
        return value

    def metadata(self, fallback: str) -> dict:
        reason = fallback
        if self.limit is not None and self.count >= self.limit:
            reason = "max_evaluations"
        elif self.stopped:
            reason = "time_limit"
        return {
            "evaluations": self.count,
            "phase_evaluations": dict(self.phases),
            "max_evaluations": self.limit,
            "stop_reason": reason,
        }


def best_dispatch_encoding(
    instance: Instance,
    objective: Objective,
    *,
    budget: SearchBudget | None = None,
) -> tuple[Encoding, float]:
    """逐一评价可用派工规则，初始化开销计入搜索预算。"""
    search = budget or SearchBudget(instance, objective, time.perf_counter(), math.inf, None)
    options = []
    for rule in dispatch_rules(instance):
        if search.stopped:
            break
        encoding = dispatch_encoding(instance, rule)
        options.append((encoding, search.evaluate(encoding)))
    return min(options, key=lambda x: x[1])


def initial_population(
    instance: Instance, rng: random.Random, size: int, budget: SearchBudget
) -> list[tuple[Encoding, float]]:
    """以规则和随机编码混合初始化。极小预算也能返回已评过的候选。"""
    population = []
    for rule in dispatch_rules(instance):
        if budget.stopped:
            break
        candidate = dispatch_encoding(instance, rule)
        population.append((candidate, budget.evaluate(candidate)))
    while len(population) < size and not budget.stopped:
        generator = smart_random_encoding if len(population) % 2 == 0 else random_encoding
        candidate = generator(instance, rng)
        population.append((candidate, budget.evaluate(candidate)))
    return sorted(population, key=lambda x: x[1])[:size]


def random_encoding(instance: Instance, rng: random.Random) -> Encoding:
    """Uniformly shuffled job sequence with random eligible machine genes."""
    labels: list[int] = []
    for job_index, job in enumerate(instance.jobs):
        labels.extend([job_index] * len(job.operations))
    rng.shuffle(labels)
    operations = flatten_operations(instance)
    machines = tuple(
        rng.choice(operation.eligible_machines) for operation in operations
    )
    return Encoding(os=tuple(labels), machines=machines)


def smart_random_encoding(
    instance: Instance, rng: random.Random, *, bias_fast: float = 0.6
) -> Encoding:
    """FJSP-aware random encoding that favours faster eligible machines."""
    labels: list[int] = []
    for job_index, job in enumerate(instance.jobs):
        labels.extend([job_index] * len(job.operations))
    rng.shuffle(labels)
    operations = flatten_operations(instance)
    machines: list[str] = []
    for op in operations:
        if len(op.eligible_machines) == 1 or rng.random() >= bias_fast:
            machines.append(rng.choice(op.eligible_machines))
        else:
            # Prefer fastest or near-fastest machine with slight tie randomization
            ranked = sorted(
                op.eligible_machines, key=lambda m: (op.processing_times[m], m)
            )
            top_k = ranked[: min(2, len(ranked))]
            machines.append(top_k[0] if len(top_k) == 1 or rng.random() < 0.7 else top_k[1])
    return Encoding(os=tuple(labels), machines=tuple(machines))


def encoding_from_sequence(
    instance: Instance, os_labels: Iterable[int], machines: Iterable[str]
) -> Encoding:
    encoding = Encoding(tuple(os_labels), tuple(machines))
    validate_encoding(instance, encoding)
    return encoding
