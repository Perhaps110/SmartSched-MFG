from __future__ import annotations

import random

from smartsched.benchmark import load_benchmark
from smartsched.metrics import compute_metrics
from smartsched.models import (
    Instance,
    Job,
    Machine,
    Objective,
    Operation,
    UnavailableInterval,
)
from smartsched.scheduling.cpsat import CPSATScheduler
from smartsched.scheduling.encoding import (
    Encoding,
    FastEvaluator,
    decode,
    random_encoding,
)
from smartsched.scheduling.hybrid import HybridGATScheduler
from smartsched.scheduling.moves import critical_neighbors, extract_critical_path
from smartsched.scheduling.sa import SimulatedAnnealingScheduler
from smartsched.scheduling.ts import TabuSearchScheduler
from smartsched.validator import validate_schedule


def test_active_decoding_fills_idle_gap_with_setup_and_downtime() -> None:
    # M1 processes J1-00 at [0, 3], then J2-00 is delayed by M2 until t=8:
    # M1 has an idle gap [3, 8] where J3-00 (dur=2) can fit if active=True.
    instance = Instance(
        name="active-gap-test",
        jobs=(
            Job(
                id="J1",
                operations=(
                    Operation("J1-00", "J1", 0, "op", {"M1": 3}, setup_family="A"),
                    Operation("J1-01", "J1", 1, "op", {"M2": 5}, setup_family="A"),
                ),
            ),
            Job(
                id="J2",
                operations=(
                    Operation("J2-00", "J2", 0, "op", {"M2": 8}, setup_family="A"),
                    Operation("J2-01", "J2", 1, "op", {"M1": 3}, setup_family="B"),
                ),
            ),
            Job(
                id="J3",
                operations=(
                    Operation("J3-00", "J3", 0, "op", {"M1": 2}, setup_family="A"),
                ),
            ),
        ),
        machines=(
            Machine("M1", "M1", unavailable=(UnavailableInterval(4, 5, "check"),)),
            Machine("M2", "M2"),
        ),
        setup_times={("A", "B"): 1, ("B", "A"): 1},
    )
    # OS places J1-00, J2-00, J2-01, then J3-00 at the end.
    enc = Encoding(os=(0, 1, 1, 2, 0), machines=("M1", "M2", "M2", "M1", "M1"))
    semi = decode(instance, enc, active=False)
    active = decode(instance, enc, active=True)
    assert validate_schedule(instance, semi).is_feasible
    assert validate_schedule(instance, active).is_feasible
    # J3-00 in active schedule fits in M1 gap [5, 7] (after downtime [4,5)),
    # before J2-01 [8, 11], whereas semi-active appends J3-00 after J2-01.
    j3_semi = semi.entry_by_operation()["J3-00"]
    j3_active = active.entry_by_operation()["J3-00"]
    assert j3_active.end < j3_semi.end
    assert active.makespan <= semi.makespan


def test_fast_evaluator_matches_compute_metrics_across_all_objectives(case2) -> None:
    mk01 = load_benchmark("mk01")
    rng = random.Random(123)
    for inst in (case2, mk01):
        ev = FastEvaluator(inst)
        for _ in range(10):
            enc = random_encoding(inst, rng)
            for active in (True, False):
                sched = decode(inst, enc, active=active)
                assert validate_schedule(inst, sched).is_feasible
                metrics = compute_metrics(inst, sched)
                for obj in Objective:
                    assert ev.evaluate_objective(enc, obj, active=active) == metrics.objective_value(obj)
                multi = ev.evaluate_multi(
                    enc, (Objective.MAKESPAN, Objective.TOTAL_COMPLETION), active=active
                )
                assert multi == (float(metrics.makespan), float(metrics.total_completion_time))


def test_critical_path_and_neighbors_produce_valid_candidates(case2) -> None:
    ev = FastEvaluator(case2)
    enc = random_encoding(case2, random.Random(9))
    crit_ops, blocks, obj_val = extract_critical_path(ev, enc, Objective.MAKESPAN)
    assert crit_ops
    assert blocks
    assert obj_val == ev.evaluate_objective(enc, Objective.MAKESPAN)
    cands = critical_neighbors(ev, enc, Objective.MAKESPAN, max_moves=50)
    assert cands
    for cand_enc, _, _, _ in cands[:10]:
        assert validate_schedule(case2, decode(case2, cand_enc)).is_feasible


def test_upgraded_solvers_quality_and_reproducibility() -> None:
    mk01 = load_benchmark("mk01")
    ts = TabuSearchScheduler().solve(mk01, time_limit=2.0, seed=0)
    sa = SimulatedAnnealingScheduler().solve(mk01, time_limit=2.0, seed=42)
    hyb1 = HybridGATScheduler().solve(mk01, time_limit=2.0, seed=7)
    hyb2 = HybridGATScheduler().solve(mk01, time_limit=2.0, seed=7, generations=10, ts_iterations=10)
    hyb3 = HybridGATScheduler().solve(mk01, time_limit=2.0, seed=7, generations=10, ts_iterations=10)
    for res in (ts, sa, hyb1, hyb2):
        assert validate_schedule(mk01, res.schedule).is_feasible
    assert hyb2.schedule == hyb3.schedule
    # Multi-worker CP-SAT on ft10
    ft10 = load_benchmark("ft10")
    cp = CPSATScheduler().solve(ft10, time_limit=3.0, num_search_workers=4)
    assert validate_schedule(ft10, cp.schedule).is_feasible
    assert cp.metrics.makespan <= 1000
