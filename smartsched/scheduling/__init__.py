"""Scheduling algorithms behind one uniform interface."""

from .base import BaseScheduler
from .brute_force import BruteForceScheduler, brute_force
from .cpsat import CPSATScheduler
from .dispatch import DispatchRuleScheduler
from .ga import GeneticAlgorithmScheduler
from .hybrid import HybridGATScheduler
from .nsga2 import NSGA2Scheduler, NSGAResult, ParetoSolution
from .registry import ALGORITHM_SPECS, create_algorithm
from .sa import SimulatedAnnealingScheduler
from .ts import TabuSearchScheduler

__all__ = [
    "ALGORITHM_SPECS",
    "BaseScheduler",
    "BruteForceScheduler",
    "CPSATScheduler",
    "DispatchRuleScheduler",
    "GeneticAlgorithmScheduler",
    "HybridGATScheduler",
    "NSGA2Scheduler",
    "NSGAResult",
    "ParetoSolution",
    "SimulatedAnnealingScheduler",
    "TabuSearchScheduler",
    "brute_force",
    "create_algorithm",
]
