# SmartSched

**Intelligent Manufacturing Scheduling & Optimization Platform**  
*A validated, reproducible, teachable workbench for production scheduling*

English | [中文](README_CN.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-0f5e56.svg)](LICENSE)
[![Benchmark data: CC-BY-SA-4.0](https://img.shields.io/badge/Data-CC--BY--SA--4.0-c27a3a.svg)](datasets/benchmarks/README.md)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-17211f.svg)](pyproject.toml)
[![CI](https://github.com/Perhaps110/111/actions/workflows/ci.yml/badge.svg)](https://github.com/Perhaps110/111/actions/workflows/ci.yml)

**Repository:** <https://github.com/Perhaps110/111>

<img src="assets/cover.png" alt="SmartSched cover" width="100%">

SmartSched is an open-source project for learning and researching **job-shop scheduling (JSSP / FJSP)**. It combines an optimisation core, an independent validator, classic dispatch rules, OR-Tools CP-SAT, metaheuristics, multi-objective optimisation, reproducible experiments, public benchmarks, a restrained Streamlit workbench, and Chinese teaching materials in one runnable repository.

**In one minute:** if you want to understand whether a schedule is feasible, whether its objective and industrial-engineering metrics are correct, and whether an “optimal” label has a proof behind it, this project is for you. It is also a foundation for a personal open-source portfolio in industrial engineering and intelligent manufacturing.

> It is **not** a replacement for a commercial APS/MES. It has no real-time shop-floor connection, authentication, multi-tenancy, finance or inventory. Those features are not claimed.

## Why this project exists

1. **Learn algorithms with real code**: FCFS, SPT, LPT, EDD, MWKR, CP-SAT, GA, SA, TS, Hybrid GA+TS and NSGA-II.
2. **Verify before comparing**: a validator independent of the solvers checks completeness, precedence, capacity, eligibility, processing times, downtime, changeover gaps and objective/metric claims.
3. **Reproduce experiments**: fixed seeds, repeated runs, one shared time budget, raw CSV records, environment and parameter metadata.
4. **Learn industrial engineering**: processing, waiting, flow, completion and tardiness are distinguished, as are utilisation, load balance and OEE.

**Implemented problem features:** JSSP/FJSP; precedence and machine capability constraints; release times, due dates and priorities; machine availability and planned/breakdown downtime; sequence-dependent changeover gaps; and non-preemptive rolling rescheduling after a breakdown and an urgent order.

## Core features

- A solver-independent core (`Instance`, `Schedule`, `SolveResult`).
- An independent feasibility validator.
- Explicit algorithm **capability declarations**: an algorithm may not silently ignore a constraint.
- Dispatch rules, exact CP-SAT, GA, SA, TS, hybrid GA+TS and NSGA-II.
- Metrics: makespan, total completion, average flow, waiting, tardiness, weighted tardiness, on-time rate, machine utilisation, idle time, load balance, bottleneck, WIP and relative deviation.
- JSON / CSV / Excel import-export, reproducible random instances, three original cases and public benchmarks.
- Streamlit pages: overview, orders, machines, routes, parameters, run, results, experiments, dynamic scheduling, data and learning centre.
- Interactive Plotly Gantt charts, utilisation heatmap, load, delivery, WIP, convergence, Pareto front and browser-side playback.
- Chinese teaching documents, `learning/` examples and a 12-week study plan.

## Algorithm support matrix

All single-objective algorithms explicitly support all four hard constraints. This is enforced by the runner; the interface never exposes a constraint while the solver ignores it.

| Algorithm | Flexible machines | Sequence setup | Downtime | Release times | Multi-objective | Status semantics |
|---|---:|---:|---:|---:|---:|---|
| FCFS / SPT / LPT / EDD / MWKR | ✓ | ✓ | ✓ | ✓ | — | feasible, no optimality proof |
| CP-SAT | ✓ | ✓ | ✓ | ✓ | — | `optimal` or `feasible` |
| GA | ✓ | ✓ | ✓ | ✓ | — | heuristic feasible |
| SA | ✓ | ✓ | ✓ | ✓ | — | heuristic feasible |
| TS | ✓ | ✓ | ✓ | ✓ | — | deterministic heuristic feasible |
| Hybrid GA+TS | ✓ | ✓ | ✓ | ✓ | — | heuristic feasible |
| NSGA-II | ✓ | ✓ | ✓ | ✓ | ✓ | approximate Pareto front |

The dispatch rules create a feasible priority-list schedule; `time_limit` does not change their result. TS is deterministic and records `seed` without using it for search. NSGA-II uses a separate `NSGAResult` interface.

## Screenshots

These are real screenshots of the local Streamlit app, captured in Chromium at a 1440 px desktop viewport.

### Overview

![SmartSched overview](screenshots/01_overview.png)

### Results

![SmartSched results](screenshots/04_results.png)

### Dynamic failure + urgent order

![SmartSched dynamic](screenshots/05_dynamic.png)

Additional images: `screenshots/02_parameters.png`, `screenshots/03_algorithm_run.png`, `screenshots/06_playback.png`, `screenshots/07_experiment.png`, `screenshots/08_experiment_chart.png`.

## Architecture

```mermaid
flowchart LR
    UI[Streamlit UI] --> EXP[Experiments / runner]
    CLI[CLI] --> EXP
    EXP --> ALG[Scheduling algorithms]
    ALG --> ENC[Encoding / decoding]
    ALG --> VAL[Independent validator]
    EXP --> VAL
    ENC --> CORE[Models / metrics]
    DATA[JSON / CSV / Excel / benchmarks] --> CORE
    UI --> VIZ[Plotly visualisations]
    VIZ --> CORE
```

The core package does not import Streamlit. Data, scheduling logic, validation, experiments and visualisation live in separate modules:

```text
smartsched/
├── models.py            instance, jobs, operations, machines, schedules, constraints
├── metrics.py           industrial-engineering indicators
├── validator.py         independent feasibility validation
├── scheduling/          rules, CP-SAT, GA, SA, TS, NSGA-II, hybrid
├── dynamic.py           rolling, non-preemptive rescheduling
├── dataio.py            JSON / CSV / Excel
├── benchmark.py         public benchmark loaders
├── experiments.py       fair comparison experiments
├── visualization.py     Plotly figures
├── web/                 Streamlit pages
└── cli.py               command line
```

## Quick start

Requirements: Python **3.10+** (verified on 3.12), a virtual environment recommended, and network access only for dependency installation.

```bash
git clone https://github.com/Perhaps110/111.git SmartSched
cd SmartSched
python -m venv .venv
source .venv/bin/activate       # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest -q
```

Start the app:

```bash
python -m streamlit run app.py
```

Open the local URL printed by Streamlit (default `http://localhost:8501`).

Windows one-click: double-click [`start_windows.bat`](start_windows.bat). It creates/activates `.venv`, performs an editable install, and starts Streamlit. Linux/macOS: `chmod +x start_linux_mac.sh && ./start_linux_mac.sh`.

Details, including Windows PowerShell/cmd and troubleshooting, are in [`docs/02_项目环境与运行.md`](docs/02_项目环境与运行.md) (Chinese).

### CLI

```bash
smartsched list-cases
smartsched list-benchmarks
smartsched solve --instance case1 --algorithm CP-SAT --time-limit 5
smartsched solve --instance ft06 --algorithm CP-SAT --time-limit 10
smartsched experiment --config configs/experiment_smoke.json --output reports/experiments
```

## Using the workbench

1. **Overview**: inspect orders, machines, bottleneck, WIP and the EDD baseline.
2. **Orders / Machines / Routes**: edit order properties, machine availability, downtime, changeover matrix and operation routes.
3. **Parameters**: choose algorithm, objective, time budget, seed and algorithm parameters; the capability check runs before solving.
4. **Run**: solve and immediately validate the returned schedule.
5. **Results**: compare before/after, inspect the Gantt chart, load, utilisation heatmap, convergence, delivery performance and WIP.
6. **Experiments**: compare algorithms with multiple seeds and datasets; download raw results.
7. **Dynamic**: case 3 freezes already-started operations, adds a breakdown and an urgent order, and reschedules.
8. **Data**: import/export JSON/CSV/Excel, load benchmarks, generate reproducible random instances.
9. **Learning centre**: read the supplied teaching documents and plan.

Start with [`docs/00_项目导读.md`](docs/00_项目导读.md) and follow the links to the algorithm chapters.

## Data and benchmarks

Original cases:

- `case1`: 3 orders × 3 machines, known optimum makespan 10; verifiable by hand or exhaustive enumeration.
- `case2`: 8 orders × 4 machines, flexible routing, A/B/C changeovers, release dates and a maintenance window.
- `case3_base`: 6 orders × 3 machines for the dynamic breakdown + urgent-order scenario.

Bundled public benchmarks come from ScheduleOpt (CC-BY-SA-4.0):

- JSSP: `ft06`, `ft10`, `ft20`, `la01`–`la05`, `ta01js`–`ta03js`;
- FJSP: `mk01`–`mk04`.

The manifest records source commit, source URL, license, known optimum/best-known status and BKS. FT06 (55) and MK01 (40) are cross-checked by the test suite with CP-SAT. The full JSPLIB data was not bundled because its repository lacked a clear top-level license at audit time; parsers for JSPLIB/FJSPLIB text are provided.

## Mathematical model

Time is integral and measured in minutes. For operation $i$, the model has start $S_i$, end $E_i$ and machine-choice booleans $y_{im}$.

$$
\min C_{\max}
$$

$$
\sum_{m\in M_i} y_{im}=1,\qquad E_i=S_i+\sum_{m\in M_i}p_{im}y_{im}
$$

$$
S_j \ge E_i \quad \text{for every job precedence } i\to j
$$

Machine capacity is modelled with optional intervals and `NoOverlap`; downtime is a fixed interval on the same machine; sequence-dependent changeover is propagated through a per-machine circuit:

$$
S_j \ge E_i + s_{f(i),f(j)} \quad \text{if arc } i\to j \text{ is selected}.
$$

The changeover is a minimum gap, not a separate resource-consuming task. The full model, objectives and CP-SAT status handling are in [`docs/04_数学模型与运筹学.md`](docs/04_数学模型与运筹学.md) and [`docs/07_约束规划与ORTools.md`](docs/07_约束规划与ORTools.md).

## Real experiments

The following values are from actual local runs. Configuration: makespan objective, **3 s time budget per run**, seeds `[0, 1, 2]`, 10 algorithms × 4 datasets = **120 runs, 0 failures**; all valid runs passed the independent validator.

The table reports the best of 3 seeds. Means, sample standard deviations, runtimes and relative deviation are in [`docs/experiments_report.md`](docs/experiments_report.md) and the raw CSVs.

| Algorithm | case1 | case2 | FT06 | MK01 |
|---|---:|---:|---:|---:|
| FCFS | 20 | 66 | 152 | 119 |
| SPT | 20 | 82 | 109 | 113 |
| LPT | 15 | 69 | 129 | 106 |
| EDD | 23 | 67 | 152 | 119 |
| MWKR | **10** | 65 | 74 | 73 |
| CP-SAT | **10** | **46** | **55** | **40** |
| GA | **10** | 50 | **55** | 44 |
| SA | **10** | 48 | **55** | 50 |
| TS | **10** | 47 | **55** | 53 |
| Hybrid GA+TS | **10** | **46** | **55** | 42 |

Reference values: case1 optimum 10; FT06 known optimum 55; MK01 known optimum 40; case2 uses the best feasible value found in the experiment (46), while the longer-budget test can prove 46 optimal.

**Do not over-interpret this table.** It is one hardware/software setting (8-core aarch64, Python 3.12.15, OR-Tools 9.15.6755, 3 s budget). GA/SA are stochastic; best-of-3 is not a mean. CP-SAT is optimal only when its status is `optimal`. Repetition of deterministic rules does not create independent statistical samples.

Raw experiment directory: `reports/experiments/benchmark-report-20261215-203410/` (`runs.csv`, `summary.csv`, `metadata.json`, `config.json`).

![Algorithm comparison](screenshots/08_experiment_chart.png)

## Verification and tests

Current local snapshot:

- **82 pytest tests passed**;
- **Ruff lint passes** for the configured rules;
- **91% statement coverage** for the core package (`--cov=smartsched`; Web/CLI excluded by `pyproject.toml`);
- CP-SAT 95%, GA 95%, SA 91%, TS 91%, NSGA-II 96%, independent validator 97%.

The tests cover feasible/invalid inputs, hand-calculated metrics, every validator violation class, fixed-seed reproducibility, NSGA-II non-dominance, dynamic freezing and downtime shifting, data import/export round trips, the CLI, Streamlit pages and figures.

Cross-checks:

- case1: exhaustive enumeration of 1,680 sequences and CP-SAT both return makespan 10;
- FT06: CP-SAT reaches the public optimum 55;
- MK01: CP-SAT reaches the public optimum 40;
- case2: CP-SAT reaches `optimal` 46 with a longer budget.

See [`docs/verification_report.md`](docs/verification_report.md), [`reports/coverage.txt`](reports/coverage.txt) and `reports/coverage.xml`. Coverage is not a proof of algorithm optimality.

## Learning resources

- 21 numbered Chinese chapters in `docs/`, plus the 12-week plan and research notes;
- `learning/01_python_basics` through `learning/12_research_experiments`, plus 5 notebooks;
- 12-week plan: [`docs/learning_plan_12weeks.md`](docs/learning_plan_12weeks.md);
- research roadmap: [`RESEARCH_ROADMAP.md`](RESEARCH_ROADMAP.md).

The central 3×3 case is reused across chapters so the differences between algorithms are visible. Every algorithm chapter includes theory, equations, pseudocode, a hand example, code walkthrough, complexity, common bugs, trade-offs, improvements and exercises with answers.

## Known limitations

- Dynamic scheduling is a fixed case-3 demonstration of deterministic, non-preemptive rolling rescheduling; it is not a real-time digital twin. In-progress operations are not split, and a repair window is shifted if it conflicts with frozen work.
- Time is integral; changeover is a minimum gap, not a separately occupied machine task.
- No energy/carbon model, worker skills/shifts, multi-factory transport, cloud manufacturing, RL or GNN.
- No database, authentication, multi-tenancy, MES/SCADA interface or production deployment.
- CSV loses the changeover matrix and downtime windows; use JSON/Excel for a complete round trip.
- Dispatch rules are static priority-list constructions, not full online event-driven dispatching.
- CP-SAT on large benchmarks may not finish within a budget.
- NSGA-II supports exactly two objectives and returns an approximate front, not a proven complete Pareto set.

## Roadmap

See [`ROADMAP.md`](ROADMAP.md) for the engineering plan and [`RESEARCH_ROADMAP.md`](RESEARCH_ROADMAP.md) for research directions: improved GA/local search, failure-aware dynamic scheduling, green manufacturing, digital twins, multi-factory scheduling, RL, GNNs, human–robot collaboration and cloud manufacturing. None of those research directions is implemented or presented as completed.

## Contributing, citation and license

- [CONTRIBUTING.md](CONTRIBUTING.md)
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- [SECURITY.md](SECURITY.md)
- [CITATION.cff](CITATION.cff)

Code: **MIT**. Benchmark data: **CC-BY-SA-4.0**; see [NOTICE](NOTICE) and [datasets/benchmarks/README.md](datasets/benchmarks/README.md). The data files are not relicensed as MIT.

The repository's original README is preserved at [README_ORIGINAL.md](README_ORIGINAL.md).

## References

- Fisher & Thompson (1963), *Probabilistic learning combinations of local job-shop scheduling rules*.
- Garey, Johnson & Sethi (1976), *The complexity of flowshop and jobshop scheduling*.
- Lawrence (1984), *Resource Constrained Project Scheduling*.
- Taillard (1993), *Benchmarks for basic scheduling problems*.
- Brandimarte (1993), *Routing and scheduling in a flexible job shop by tabu search*.
- Kirkpatrick, Gelatt & Vecchi (1983), *Optimization by simulated annealing*.
- Glover (1989), *Tabu search — Part I*.
- Deb et al. (2002), *A fast and elitist multiobjective genetic algorithm: NSGA-II*.
- Google OR-Tools CP-SAT: <https://developers.google.com/optimization/cp/cp_solver>
- PyJobShop: <https://github.com/PyJobShop/PyJobShop>
- ScheduleOpt benchmarks: <https://github.com/ScheduleOpt/benchmarks>

---

The best next step after reading is not adding more pages; it is to **rewrite one algorithm yourself and make it pass the independent validator**.
