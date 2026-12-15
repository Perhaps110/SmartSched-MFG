from __future__ import annotations

import pandas as pd
import pytest

from smartsched.cases import case2_instance
from smartsched.editing import (
    add_machine,
    apply_machine_edits,
    apply_order_edits,
    apply_setup_edits,
    apply_unavailability_edits,
    create_job,
    delete_job,
    remove_machine,
    replace_job_route,
)
from smartsched.exceptions import InstanceError
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.validator import validate_schedule


@pytest.fixture()
def instance():
    return case2_instance()


def job_frame(instance) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "job_id": job.id,
                "job_name": job.name,
                "release_time": job.release_time,
                "due_date": job.due_date,
                "priority": job.priority,
                "operation_count": len(job.operations),
            }
            for job in instance.jobs
        ]
    )


def test_apply_order_edits_preserves_operations(instance) -> None:
    frame = job_frame(instance)
    frame.loc[0, "job_name"] = "修改后的缸体"
    frame.loc[0, "due_date"] = 80
    frame.loc[1, "priority"] = 4
    updated = apply_order_edits(instance, frame)
    assert updated.job_index["J1"].name == "修改后的缸体"
    assert updated.job_index["J1"].due_date == 80
    assert updated.job_index["J1"].operations == instance.job_index["J1"].operations
    assert updated.job_index["J2"].priority == 4
    assert updated.machines == instance.machines


def test_apply_order_edits_rejects_malformed_frames(instance) -> None:
    frame = job_frame(instance)
    with pytest.raises(InstanceError, match="缺少列"):
        apply_order_edits(instance, frame.drop(columns=["priority"]))
    with pytest.raises(InstanceError, match="增删"):
        apply_order_edits(instance, frame.iloc[1:])
    with pytest.raises(InstanceError, match="重复"):
        apply_order_edits(
            instance,
            pd.concat([frame, frame.iloc[[0]]], ignore_index=True),
        )
    duplicate = frame.copy()
    duplicate["priority"] = duplicate["priority"].astype(object)
    duplicate.loc[0, "priority"] = 1.5
    with pytest.raises(InstanceError, match="整数"):
        apply_order_edits(instance, duplicate)
    bad_due = frame.copy()
    bad_due.loc[0, "release_time"] = 10
    bad_due.loc[0, "due_date"] = 1
    with pytest.raises(InstanceError, match="交货期"):
        apply_order_edits(instance, bad_due)
    missing_due = frame.copy()
    missing_due["due_date"] = missing_due["due_date"].astype(object)
    missing_due.loc[0, "due_date"] = None
    assert apply_order_edits(instance, missing_due).job_index["J1"].due_date is None


def test_create_and_delete_job(instance) -> None:
    updated = create_job(
        instance,
        job_id="NEW",
        name="试制件",
        release_time=5,
        due_date=70,
        priority=2,
        operation_name="试切",
        machine_id="L1",
        duration=4,
        setup_family="A",
    )
    job = updated.job_index["NEW"]
    assert job.operations[0].id == "NEW-00"
    assert job.operations[0].processing_times == {"L1": 4}
    assert updated.num_jobs == instance.num_jobs + 1
    with pytest.raises(InstanceError, match="已存在"):
        create_job(
            updated,
            job_id="NEW",
            name="",
            release_time=0,
            due_date=10,
            priority=1,
            operation_name="x",
            machine_id="L1",
            duration=1,
            setup_family="A",
        )
    with pytest.raises(InstanceError, match="不存在"):
        create_job(
            updated,
            job_id="NEW2",
            name="",
            release_time=0,
            due_date=10,
            priority=1,
            operation_name="x",
            machine_id="NOPE",
            duration=1,
            setup_family="A",
        )
    with pytest.raises(InstanceError, match="交货期|due_date"):
        create_job(
            updated,
            job_id="NEW3",
            name="",
            release_time=10,
            due_date=5,
            priority=1,
            operation_name="x",
            machine_id="L1",
            duration=1,
            setup_family="A",
        )
    removed = delete_job(updated, "NEW")
    assert "NEW" not in removed.job_index

    one = instance
    for job_id in ("J1", "J2", "J3", "J4", "J5", "J6", "J7"):
        one = delete_job(one, job_id)
    assert one.num_jobs == 1
    with pytest.raises(InstanceError, match="至少"):
        delete_job(one, one.jobs[0].id)
    with pytest.raises(InstanceError, match="不存在"):
        delete_job(one, "NO-SUCH-JOB")


def test_machine_edits_preserve_downtime(instance) -> None:
    frame = pd.DataFrame(
        [
            {
                "machine_id": machine.id,
                "machine_name": machine.name,
                "available_from": machine.available_from,
                "initial_family": machine.initial_family,
            }
            for machine in instance.machines
        ]
    )
    frame.loc[0, "machine_name"] = "新的车床"
    frame.loc[0, "available_from"] = 3
    updated = apply_machine_edits(instance, frame)
    assert updated.machine_index["L1"].name == "新的车床"
    assert updated.machine_index["L1"].available_from == 3
    assert updated.machine_index["G1"].unavailable == instance.machine_index["G1"].unavailable
    with pytest.raises(InstanceError, match="增删"):
        apply_machine_edits(instance, frame.iloc[:-1])
    with pytest.raises(InstanceError, match="缺少列"):
        apply_machine_edits(instance, frame.drop(columns=["initial_family"]))


def test_unavailability_edits_reject_partial_rows_and_overlap(instance) -> None:
    frame = pd.DataFrame(
        [
            {
                "machine_id": "MC1",
                "start": 20,
                "end": 25,
                "reason": "换刀",
            },
            {"machine_id": None, "start": None, "end": None, "reason": None},
        ]
    )
    updated = apply_unavailability_edits(instance, frame)
    assert updated.machine_index["MC1"].unavailable[0].start == 20
    assert updated.machine_index["G1"].unavailable == ()
    partial = pd.DataFrame(
        [{"machine_id": "MC1", "start": 5, "end": None, "reason": ""}]
    )
    with pytest.raises(InstanceError, match="end"):
        apply_unavailability_edits(instance, partial)
    unknown = pd.DataFrame(
        [{"machine_id": "NOPE", "start": 5, "end": 8, "reason": ""}]
    )
    with pytest.raises(InstanceError, match="未知设备"):
        apply_unavailability_edits(instance, unknown)
    overlap = pd.DataFrame(
        [
            {"machine_id": "MC1", "start": 5, "end": 10, "reason": ""},
            {"machine_id": "MC1", "start": 8, "end": 12, "reason": ""},
        ]
    )
    with pytest.raises(InstanceError, match="重叠"):
        apply_unavailability_edits(instance, overlap)


def test_setup_edits(instance) -> None:
    frame = pd.DataFrame(
        [
            {"from_family": "A", "to_family": "B", "duration": 5},
            {"from_family": None, "to_family": None, "duration": None},
        ]
    )
    updated = apply_setup_edits(instance, frame)
    assert dict(updated.setup_times) == {("A", "B"): 5}
    duplicate = pd.DataFrame(
        [
            {"from_family": "A", "to_family": "B", "duration": 1},
            {"from_family": "A", "to_family": "B", "duration": 2},
        ]
    )
    with pytest.raises(InstanceError, match="重复"):
        apply_setup_edits(instance, duplicate)
    missing = pd.DataFrame(
        [{"from_family": "A", "to_family": None, "duration": 2}]
    )
    with pytest.raises(InstanceError, match="后一族"):
        apply_setup_edits(instance, missing)
    negative = pd.DataFrame(
        [{"from_family": "A", "to_family": "B", "duration": -1}]
    )
    with pytest.raises(InstanceError, match="负数"):
        apply_setup_edits(instance, negative)


def test_add_and_remove_machine(instance) -> None:
    with_new = add_machine(
        instance,
        machine_id="M-NEW",
        name="备用设备",
        available_from=4,
        initial_family="A",
    )
    assert with_new.machine_index["M-NEW"].available_from == 4
    with pytest.raises(InstanceError, match="已存在"):
        add_machine(
            with_new,
            machine_id="M-NEW",
            name="",
            available_from=0,
            initial_family="",
        )
    removed = remove_machine(with_new, "M-NEW")
    assert "M-NEW" not in removed.machine_index
    with pytest.raises(InstanceError, match="仍被工序引用"):
        remove_machine(instance, "L1")


def test_route_edits_update_and_add_operations(instance) -> None:
    job = instance.job_index["J1"]
    machine_ids = [machine.id for machine in instance.machines]
    rows = []
    for operation in job.operations:
        row = {
            "operation_id": operation.id,
            "operation_name": operation.name,
            "sequence": operation.sequence,
            "setup_family": operation.setup_family,
        }
        for machine_id in machine_ids:
            row[machine_id] = operation.processing_times.get(machine_id)
        rows.append(row)
    rows[0]["L1"] = 9
    rows.append(
        {
            "operation_id": None,
            "operation_name": "新增清洗",
            "sequence": None,
            "setup_family": "",
            "L1": None,
            "MC1": 1,
            "MC2": None,
            "G1": None,
        }
    )
    frame = pd.DataFrame(rows, columns=["operation_id", "operation_name", "sequence", "setup_family", *machine_ids])
    updated = replace_job_route(instance, "J1", frame)
    new_job = updated.job_index["J1"]
    assert new_job.operations[0].processing_times["L1"] == 9
    assert len(new_job.operations) == len(job.operations) + 1
    assert new_job.operations[-1].sequence == len(job.operations)
    assert new_job.operations[-1].id == f"J1-{len(job.operations):02d}"
    assert new_job.operations[-1].setup_family == "default"
    schedule = DispatchRuleScheduler("MWKR").solve(updated).schedule
    assert validate_schedule(updated, schedule).is_feasible


def test_route_edits_reject_invalid_data(instance) -> None:
    job = instance.job_index["J1"]
    machine_ids = [machine.id for machine in instance.machines]
    rows = []
    for operation in job.operations:
        row = {
            "operation_id": operation.id,
            "operation_name": operation.name,
            "sequence": operation.sequence,
            "setup_family": operation.setup_family,
        }
        for machine_id in machine_ids:
            row[machine_id] = operation.processing_times.get(machine_id)
        rows.append(row)
    frame = pd.DataFrame(rows, columns=["operation_id", "operation_name", "sequence", "setup_family", *machine_ids])
    gap = frame.copy()
    gap.loc[0, "sequence"] = 9
    with pytest.raises(InstanceError, match="连续"):
        replace_job_route(instance, "J1", gap)
    no_machine = frame.copy()
    no_machine.loc[0, machine_ids] = None
    with pytest.raises(InstanceError, match="没有填写"):
        replace_job_route(instance, "J1", no_machine)
    duplicate = frame.copy()
    duplicate.loc[1, "operation_id"] = duplicate.loc[0, "operation_id"]
    with pytest.raises(InstanceError, match="重复"):
        replace_job_route(instance, "J1", duplicate)
    with pytest.raises(InstanceError, match="至少"):
        replace_job_route(instance, "J1", frame.iloc[0:0])
    with pytest.raises(InstanceError, match="不存在"):
        replace_job_route(instance, "NO-SUCH-JOB", frame)
    with pytest.raises(InstanceError, match="缺少列"):
        replace_job_route(instance, "J1", frame.drop(columns=["setup_family"]))
