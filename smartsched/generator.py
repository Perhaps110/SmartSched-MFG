"""Reproducible random instance generator for teaching and experiments."""

from __future__ import annotations

import random

from .models import (
    INITIAL_SETUP_FAMILY,
    Instance,
    Job,
    Machine,
    Operation,
    UnavailableInterval,
)


def random_instance(
    *,
    name: str = "random-instance",
    jobs: int = 10,
    machines: int = 5,
    min_operations: int = 2,
    max_operations: int = 4,
    flexibility: float = 1.5,
    processing_time_range: tuple[int, int] = (1, 10),
    setup_families: int = 3,
    release_times: bool = False,
    downtime_probability: float = 0.0,
    seed: int | None = None,
) -> Instance:
    """Generate a feasible instance with a fixed seed.

    Parameters are documented in the web UI and in the data guide.  All
    durations are integers.  The generator never pastes a benchmark solution.
    """
    if jobs < 1 or machines < 1:
        raise ValueError("jobs 和 machines 必须为正整数。")
    if not 1 <= min_operations <= max_operations:
        raise ValueError("工序数范围无效。")
    if not 1 <= processing_time_range[0] <= processing_time_range[1]:
        raise ValueError("加工时间范围无效。")
    if flexibility < 1:
        raise ValueError("flexibility 必须不小于 1。")
    if setup_families < 1:
        raise ValueError("setup_families 必须不小于 1。")
    if not 0 <= downtime_probability <= 1:
        raise ValueError("downtime_probability 必须在 [0, 1] 内。")
    rng = random.Random(seed if seed is not None else 0)
    machine_ids = [f"M{i + 1}" for i in range(machines)]
    families = [chr(ord("A") + index) for index in range(setup_families)]

    machine_availability: dict[str, tuple[int, tuple[UnavailableInterval, ...]]] = {}
    for machine_id in machine_ids:
        available_from = rng.randint(0, 2) if release_times else 0
        unavailable: list[UnavailableInterval] = []
        if downtime_probability and rng.random() < downtime_probability:
            start = rng.randint(8, max(9, 4 * max_operations * processing_time_range[1]))
            duration = rng.randint(1, max(2, processing_time_range[1]))
            unavailable.append(
                UnavailableInterval(start, start + duration, "随机计划外停机")
            )
        machine_availability[machine_id] = (available_from, tuple(unavailable))
    machines_tuple = tuple(
        Machine(
            machine_id,
            f"设备 {machine_id}",
            available_from=machine_availability[machine_id][0],
            initial_family=INITIAL_SETUP_FAMILY,
            unavailable=machine_availability[machine_id][1],
        )
        for machine_id in machine_ids
    )

    average_processing = (processing_time_range[0] + processing_time_range[1]) / 2
    base_due = max(
        5,
        round(
            average_processing
            * max_operations
            * jobs
            / machines
            * 1.25
        ),
    )
    job_rows: list[Job] = []
    for job_index in range(jobs):
        operation_count = rng.randint(min_operations, max_operations)
        release = rng.randint(0, 4) if release_times else 0
        operations: list[Operation] = []
        for sequence in range(operation_count):
            eligible_count = max(1, min(machines, round(flexibility)))
            selected_machines = rng.sample(machine_ids, k=eligible_count)
            processing = {
                machine_id: rng.randint(*processing_time_range)
                for machine_id in selected_machines
            }
            operations.append(
                Operation(
                    id=f"J{job_index + 1}-{sequence:02d}",
                    job_id=f"J{job_index + 1}",
                    sequence=sequence,
                    name=f"工序{sequence + 1}",
                    processing_times=processing,
                    setup_family=rng.choice(families),
                )
            )
        jitter = rng.randint(-max(1, base_due // 5), max(1, base_due // 5))
        due = max(release + 1, base_due + jitter)
        job_rows.append(
            Job(
                id=f"J{job_index + 1}",
                operations=tuple(operations),
                name=f"随机订单 {job_index + 1}",
                release_time=release,
                due_date=due,
                priority=rng.choice([1, 1, 2, 2, 3]),
            )
        )
    setup_times: dict[tuple[str, str], int] = {}
    if setup_families > 1:
        for source in [INITIAL_SETUP_FAMILY, *families]:
            for target in families:
                if source != target:
                    setup_times[(source, target)] = rng.randint(0, 3)
    return Instance(
        name=name,
        jobs=tuple(job_rows),
        machines=machines_tuple,
        setup_times=setup_times,
        description=(
            f"SmartSched 随机生成：{jobs} 订单 × {machines} 设备，"
            f"每订单 {min_operations}-{max_operations} 道工序，"
            f"固定种子 {seed if seed is not None else 0}。"
        ),
        metadata={
            "generator": "smartsched.generator.random_instance",
            "seed": seed if seed is not None else 0,
            "jobs": jobs,
            "machines": machines,
            "flexibility": flexibility,
            "source": "generated",
        },
    )
