"""Uniform interface and capability checks for all scheduling algorithms."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from ..exceptions import InstanceError, UnsupportedConstraintError
from ..models import Constraint, Instance, Objective
from ..results import SolveResult


def check_objective(instance: Instance, objective: Objective, *, rule: str | None = None) -> None:
    """交期模型不能把数据缺失解释成按时交付。规则和目标共享同一检查。"""
    if not isinstance(objective, Objective):
        raise ValueError("请使用 Objective 枚举指定目标")
    if rule == "EDD" or objective in {Objective.TOTAL_TARDINESS, Objective.WEIGHTED_TARDINESS}:
        missing = [job.id for job in instance.jobs if job.due_date is None]
        if missing:
            raise InstanceError(
                "EDD 和拖期目标要求全部订单都有交期。缺少交期的订单共 "
                f"{len(missing)} 个，包含 {', '.join(missing[:5])}。"
            )


class BaseScheduler(ABC):
    """Base class for single-objective scheduling algorithms.

    Capabilities are a hard contract.  The runner calls
    :meth:`assert_supported` before solving, so an algorithm that cannot model
    sequence-dependent setup or downtime can never silently ignore it.
    """

    name: ClassVar[str] = "base"
    label_zh: ClassVar[str] = "基础算法"
    capabilities: ClassVar[frozenset[Constraint]] = frozenset()
    deterministic: ClassVar[bool] = True

    @classmethod
    def supports(cls, instance: Instance) -> bool:
        return instance.constraints <= cls.capabilities

    @classmethod
    def assert_supported(cls, instance: Instance) -> None:
        missing = instance.constraints - cls.capabilities
        if missing:
            readable = "、".join(sorted(item.value for item in missing))
            raise UnsupportedConstraintError(
                f"算法 {cls.name} 不支持实例 {instance.name} 的约束：{readable}。"
                " 请检查算法支持矩阵，或换用支持这些约束的算法。"
            )

    @abstractmethod
    def solve(
        self,
        instance: Instance,
        *,
        objective: Objective = Objective.MAKESPAN,
        time_limit: float = 10.0,
        seed: int | None = None,
        **parameters: Any,
    ) -> SolveResult:
        """Return a complete feasible result or raise a domain error."""


def capability_label(constraint: Constraint) -> str:
    return {
        Constraint.FLEXIBLE_MACHINES: "多机柔性选择",
        Constraint.SEQUENCE_DEPENDENT_SETUP: "顺序相关换型",
        Constraint.MACHINE_AVAILABILITY: "设备不可用/故障",
        Constraint.JOB_RELEASE_TIMES: "工件释放时间",
    }[constraint]
