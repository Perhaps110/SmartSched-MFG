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


def decode(instance: Instance, encoding: Encoding, *, verify: bool = True) -> Schedule:
    """Decode into an append-only (semi-active) list schedule.

    Each operation is placed after the current job-ready time and the current
    machine-ready time.  The decoder does not insert an operation into an
    earlier idle gap, so the label "active schedule" would be too strong.
    """
    if verify:
        validate_encoding(instance, encoding)
    groups = _layout(instance)
    flattened = flatten_operations(instance)
    next_operation = [0] * instance.num_jobs
    job_ready = [job.release_time for job in instance.jobs]
    machine_state = {
        machine.id: {
            "ready": machine.available_from,
            "family": machine.initial_family,
            "unavailable": machine.unavailable_times,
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
        setup_gap = instance.setup_time(state["family"], operation.setup_family)
        earliest = max(
            job_ready[job_index],
            int(state["ready"]) + setup_gap,
        )
        start = find_start(earliest, duration, state["unavailable"])
        end = start + duration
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
        state["ready"] = end
        state["family"] = operation.setup_family

    if sum(next_operation) != instance.num_operations:
        raise EncodingError("解码后仍有工序未排程。")
    return Schedule(tuple(entries))


def evaluate(
    instance: Instance, encoding: Encoding, objective: Objective
) -> tuple[Schedule, Metrics, float]:
    schedule = decode(instance, encoding)
    metrics = compute_metrics(instance, schedule)
    return schedule, metrics, metrics.objective_value(objective)


def dispatch_encoding(instance: Instance, rule: str) -> Encoding:
    """Build a priority-list chromosome for one of the classic rules.

    For FJSP the rule chooses the fastest eligible machine for the current
    operation and the job priority is based on that fastest duration.  This is
    a transparent, reproducible v1 interpretation; it is *not* a claim that
    the rule uses machine congestion when ranking jobs.
    """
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


def best_dispatch_encoding(
    instance: Instance, objective: Objective
) -> tuple[Encoding, float]:
    """Evaluate all classic rules and return the best constructive start.

    This is a standard multi-start initialisation, not a hard-coded solution:
    every candidate is decoded and measured by the same evaluator.
    """
    best_encoding: Encoding | None = None
    best_value = math.inf
    for rule in DISPATCH_RULES:
        encoding = dispatch_encoding(instance, rule)
        schedule = decode(instance, encoding)
        value = compute_metrics(instance, schedule).objective_value(objective)
        if value < best_value:
            best_value = value
            best_encoding = encoding
    if best_encoding is None:  # pragma: no cover
        raise EncodingError("没有可用的调度规则初始解。")
    return best_encoding, float(best_value)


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


def encoding_from_sequence(
    instance: Instance, os_labels: Iterable[int], machines: Iterable[str]
) -> Encoding:
    encoding = Encoding(tuple(os_labels), tuple(machines))
    validate_encoding(instance, encoding)
    return encoding
