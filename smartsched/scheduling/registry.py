"""Algorithm registry used by the CLI, experiments and web UI."""

from __future__ import annotations

from dataclasses import dataclass

from ..models import Constraint
from .base import BaseScheduler
from .brute_force import BruteForceScheduler
from .cpsat import CPSATScheduler
from .dispatch import DispatchRuleScheduler
from .ga import GeneticAlgorithmScheduler
from .hybrid import HybridGATScheduler
from .nsga2 import NSGA2Scheduler
from .sa import SimulatedAnnealingScheduler
from .ts import TabuSearchScheduler


@dataclass(frozen=True)
class AlgorithmSpec:
    name: str
    label_zh: str
    category: str
    factory: object
    capabilities: frozenset[Constraint]
    deterministic: bool
    multi_objective: bool = False


def _spec(name: str, category: str, factory: object, cls: object) -> AlgorithmSpec:
    return AlgorithmSpec(
        name=name,
        label_zh=getattr(cls, "label_zh", name),
        category=category,
        factory=factory,
        capabilities=frozenset(getattr(cls, "capabilities", ())),
        deterministic=bool(getattr(cls, "deterministic", True)),
        multi_objective=name == "NSGA-II",
    )


def _registry() -> dict[str, AlgorithmSpec]:
    specs = {}
    for rule in ("FCFS", "SPT", "LPT", "EDD", "MWKR"):
        specs[rule] = _spec(
            rule,
            "调度规则",
            lambda rule=rule: DispatchRuleScheduler(rule),
            DispatchRuleScheduler,
        )
    specs["CP-SAT"] = _spec("CP-SAT", "精确优化", CPSATScheduler, CPSATScheduler)
    specs["GA"] = _spec("GA", "智能优化", GeneticAlgorithmScheduler, GeneticAlgorithmScheduler)
    specs["SA"] = _spec("SA", "智能优化", SimulatedAnnealingScheduler, SimulatedAnnealingScheduler)
    specs["TS"] = _spec("TS", "智能优化", TabuSearchScheduler, TabuSearchScheduler)
    specs["Hybrid GA+TS"] = _spec(
        "Hybrid GA+TS",
        "智能优化",
        HybridGATScheduler,
        HybridGATScheduler,
    )
    specs["NSGA-II"] = _spec("NSGA-II", "多目标", NSGA2Scheduler, NSGA2Scheduler)
    specs["BruteForce"] = _spec("BruteForce", "验证", BruteForceScheduler, BruteForceScheduler)
    return specs


ALGORITHM_SPECS: dict[str, AlgorithmSpec] = _registry()


def create_algorithm(name: str) -> BaseScheduler:
    normalized = name.strip()
    if normalized.upper() == "CPSAT":
        normalized = "CP-SAT"
    for key, spec in ALGORITHM_SPECS.items():
        if key.lower() == normalized.lower():
            return spec.factory()  # type: ignore[operator,return-value]
    raise KeyError(
        f"未知算法 {name!r}，可选：{sorted(ALGORITHM_SPECS)}"
    )


def single_objective_names() -> list[str]:
    return [
        name for name, spec in ALGORITHM_SPECS.items() if not spec.multi_objective
    ]
