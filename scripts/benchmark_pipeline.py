"""在当前目录的源码上复核排程，输出可比较的签名和各轮原始计时。"""

from __future__ import annotations

import hashlib
import json
import platform
import random
import statistics
import sys
import time
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from smartsched.benchmark import available_benchmarks, load_benchmark  # noqa: E402
from smartsched.cases import get_case  # noqa: E402
from smartsched.metrics import compute_metrics, setup_gap_before  # noqa: E402
from smartsched.models import (  # noqa: E402
    Instance,
    Job,
    Machine,
    Objective,
    Operation,
    Schedule,
    ScheduleEntry,
)
from smartsched.scheduling.encoding import FastEvaluator, decode, random_encoding  # noqa: E402
from smartsched.scheduling.nsga2 import NSGA2Scheduler  # noqa: E402
from smartsched.validator import validate_result  # noqa: E402


def signature(value):
    body = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


def rows(plan):
    return [(r.operation_id, r.job_id, r.machine_id, r.start, r.end) for r in plan.entries]


def check_decoding():
    cases = [get_case(k) for k in ("case1", "case2", "case3_base")]
    cases.extend(load_benchmark(entry["name"]) for entry in available_benchmarks())
    rng = random.Random(123)
    checked = []
    for case in cases:
        evaluator = FastEvaluator(case)
        for _ in range(10):
            code = random_encoding(case, rng)
            for active in (False, True):
                plan = decode(case, code, active=active)
                layout = evaluator.decode_detailed(code, active=active)
                entries = plan.entry_by_operation()
                assert all(
                    (entries[op.id].start, entries[op.id].end, entries[op.id].machine_id)
                    == (layout.starts[i], layout.ends[i], evaluator.machine_ids[layout.machine_indices[i]])
                    for i, op in enumerate(case.operations)
                )
                metrics = compute_metrics(case, plan)
                assert all(layout.objective_value(o) == metrics.objective_value(o) for o in Objective)
                audit = metrics.audit_values()
                validate_result(case, plan, metrics_summary=audit).raise_for_errors()
                checked.append((case.name, active, rows(plan), audit, setup_gap_before(case, plan)))
    return {"cases": len(cases), "plans": len(checked), "sha256": signature(checked)}


def measure(fn, loops):
    sample = fn()
    durations = []
    for _ in range(7):
        start = time.perf_counter_ns()
        for _ in range(loops):
            result = fn()
        durations.append((time.perf_counter_ns() - start) / loops / 1e6)
        assert result == sample
    return {
        "loops": loops, "samples_ms": durations, "median_ms": statistics.median(durations),
        "sha256": signature(sample),
    }


def main():
    rng = random.Random(123)
    case = load_benchmark("ta01js")
    evaluator = FastEvaluator(case)
    codes = [random_encoding(case, rng) for _ in range(30)]
    small = get_case("case2")

    def solve_front():
        result = NSGA2Scheduler().solve(small, generations=12, population_size=50, seed=7, time_limit=30)
        assert result.history[-1].step == 12
        return [(s.objective_values, rows(s.schedule)) for s in result.front]

    jobs = tuple(
        Job(str(i), (Operation(str(i), str(i), 0, "cut", {"M": 1}, f"F{i % 2}"),))
        for i in range(1000)
    )
    line = Instance("1000", jobs, (Machine("M"),), setup_times={("F0", "F1"): 1, ("F1", "F0"): 1})
    plan = Schedule(tuple(ScheduleEntry(j.id, j.id, "M", 2*i, 2*i + 1, 1) for i, j in enumerate(jobs)))
    claims = compute_metrics(line, plan).audit_values()
    validate_result(line, plan, metrics_summary=claims).raise_for_errors()
    report = {
        "python": platform.python_version(), "platform": platform.platform(), "cpu": platform.processor(),
        "packages": {p: version(p) for p in ("ortools", "numpy", "pandas", "streamlit")},
        "core_sha256": signature({
            p.as_posix(): p.read_text(encoding="utf8") for p in Path("smartsched").rglob("*.py")
        }),
        "checked": check_decoding(),
        "timings": {
            "ta01js_fast_30": measure(
                lambda: [evaluator.evaluate_objective(c, Objective.MAKESPAN) for c in codes], 5
            ),
            "ta01js_decode_30": measure(lambda: [decode(case, c).makespan for c in codes], 2),
            "case2_nsga2": measure(solve_front, 1),
            "metrics_1000": measure(lambda: compute_metrics(line, plan).audit_values(), 1),
            "audit_1000": measure(lambda: validate_result(line, plan, metrics_summary=claims).is_feasible, 1),
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
