"""Uniform interface and capability checks for all scheduling algorithms."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from ..exceptions import UnsupportedConstraintError
from ..models import Constraint, Instance, Objective
from ..results import SolveResult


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
