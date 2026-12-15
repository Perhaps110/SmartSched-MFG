from __future__ import annotations

from smartsched.benchmark import load_benchmark
from smartsched.cases import case1_instance
from smartsched.models import Objective
from smartsched.scheduling.brute_force import brute_force
from smartsched.scheduling.cpsat import CPSATScheduler
from smartsched.scheduling.ga import GeneticAlgorithmScheduler
from smartsched.scheduling.hybrid import HybridGATScheduler
from smartsched.scheduling.nsga2 import NSGA2Scheduler
from smartsched.scheduling.registry import ALGORITHM_SPECS, create_algorithm
from smartsched.scheduling.sa import SimulatedAnnealingScheduler
from smartsched.scheduling.ts import TabuSearchScheduler
from smartsched.validator import validate_schedule


def test_registry_contains_required_algorithms() -> None:
    required = {
        "FCFS",
        "SPT",
        "LPT",
        "EDD",
        "MWKR",
        "CP-SAT",
        "GA",
        "SA",
        "TS",
        "NSGA-II",
        "Hybrid GA+TS",
    }
    assert required <= set(ALGORITHM_SPECS)
    assert create_algorithm("cpsat").name == "CP-SAT"


def test_cpsat_case1_optimum_matches_brute_force() -> None:
    instance = case1_instance()
    exact = CPSATScheduler().solve(instance, time_limit=10)
    exhaustive = brute_force(instance)
    assert exact.status == "optimal" and exact.proven_optimal
    assert exhaustive.best_value == 10
    assert exact.objective_value == exhaustive.best_value
    assert exact.schedule.makespan == 10
    assert validate_schedule(instance, exact.schedule).is_feasible


def test_brute_force_total_completion() -> None:
    instance = case1_instance()
    exhaustive = brute_force(instance, Objective.TOTAL_COMPLETION)
    assert exhaustive.best_value == 28
    cpsat = CPSATScheduler().solve(
        instance, objective=Objective.TOTAL_COMPLETION, time_limit=10
    )
    assert cpsat.status == "optimal"
    assert cpsat.objective_value == exhaustive.best_value


def test_cpsat_ft06_and_mk01_known_optima() -> None:
    for name, target in (("ft06", 55), ("mk01", 40)):
        instance = load_benchmark(name)
        result = CPSATScheduler().solve(instance, time_limit=20, seed=1)
        assert result.status == "optimal"
        assert result.metrics.makespan == target
        assert result.objective_value == target
        assert validate_schedule(instance, result.schedule).is_feasible


def test_cpsat_handles_setup_downtime_and_flexibility(case2) -> None:
    result = CPSATScheduler().solve(case2, time_limit=30, seed=1)
    assert result.status == "optimal"
    assert result.objective_value == 46
    assert validate_schedule(case2, result.schedule).is_feasible
    assert result.solver_metadata["has_setup"] is True


def test_cpsat_tardiness_objective() -> None:
    instance = case1_instance()
    result = CPSATScheduler().solve(
        instance, objective=Objective.TOTAL_TARDINESS, time_limit=10
    )
    assert result.status == "optimal"
    assert result.objective_value == 0
    assert validate_schedule(instance, result.schedule).is_feasible


def test_metaheuristics_are_feasible_and_seed_reproducible(case2) -> None:
    configs = [
        (GeneticAlgorithmScheduler(), {"population_size": 18, "generations": 8}),
        (SimulatedAnnealingScheduler(), {"iterations": 120}),
        (TabuSearchScheduler(), {"iterations": 8, "max_pair_swaps": 50}),
        (
            HybridGATScheduler(),
            {"population_size": 14, "generations": 5, "ts_iterations": 6},
        ),
    ]
    for scheduler, params in configs:
        first = scheduler.solve(case2, time_limit=30, seed=11, **params)
        second = scheduler.solve(case2, time_limit=30, seed=11, **params)
        assert validate_schedule(case2, first.schedule).is_feasible
        assert first.schedule == second.schedule, scheduler.name
        assert first.objective_value == second.objective_value


def test_ga_and_sa_with_setup_constraints(case2) -> None:
    for scheduler, params in (
        (GeneticAlgorithmScheduler(), {"population_size": 16, "generations": 5}),
        (SimulatedAnnealingScheduler(), {"iterations": 80}),
    ):
        result = scheduler.solve(case2, time_limit=20, seed=5, **params)
        assert validate_schedule(case2, result.schedule).is_feasible
        assert result.objective_value <= result.metrics.makespan


def test_ts_without_setup_and_hybrid(case1) -> None:
    ts = create_algorithm("TS").solve(
        case1, time_limit=5, seed=0, iterations=30, max_pair_swaps=100
    )
    assert ts.objective_value <= 11
    hybrid = create_algorithm("Hybrid GA+TS").solve(
        case1, time_limit=5, seed=0, population_size=14, generations=6
    )
    assert validate_schedule(case1, hybrid.schedule).is_feasible


def test_nsga2_returns_non_dominated_valid_front(case2) -> None:
    result = NSGA2Scheduler().solve(
        case2,
        time_limit=20,
        seed=4,
        population_size=16,
        generations=6,
    )
    assert len(result.front) >= 1
    assert validate_schedule(case2, result.front[0].schedule).is_feasible
    for left in result.front:
        assert len(left.objective_values) == 2
        for right in result.front:
            dominated = all(
                a <= b for a, b in zip(left.objective_values, right.objective_values)
            ) and any(
                a < b for a, b in zip(left.objective_values, right.objective_values)
            )
            assert not dominated
    assert result.history[-1].step >= 1
    assert result.front_summary()


def test_dispatch_rule_solves_are_feasible(case1) -> None:
    for name in ("FCFS", "SPT", "LPT", "EDD", "MWKR"):
        result = create_algorithm(name).solve(case1)
        assert validate_schedule(case1, result.schedule).is_feasible
        assert result.status == "feasible"


def test_unsupported_capability_is_not_silently_ignored(case2) -> None:
    class Restricted(GeneticAlgorithmScheduler):
        name = "Restricted"
        capabilities = frozenset()

    from smartsched.exceptions import UnsupportedConstraintError

    try:
        Restricted().solve(case2)
    except UnsupportedConstraintError as exc:
        assert "不支持" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("缺少能力声明的算法不应静默运行")
