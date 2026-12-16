# Architecture

## Design priorities

1. Algorithm correctness before UI polish.
2. A schedule must pass an independent validator before it is trusted.
3. A constraint is either explicitly modelled or the algorithm refuses the instance.
4. Experiments must preserve raw runs, seeds, budgets, parameters and failures.
5. The scheduling core must work without Streamlit.

## Module map

```mermaid
flowchart TD
    subgraph Interface
        WEB[Streamlit web app]
        CLI[CLI]
    end

    subgraph Orchestration
        REG[Algorithm registry]
        EXP[Experiment runner]
        DYN[Dynamic rescheduling]
    end

    subgraph Algorithms
        RULES[Dispatch rules]
        CP[CP-SAT]
        META[GA / SA / TS / Hybrid / NSGA-II]
        BRUTE[Brute force, small instances]
    end

    subgraph Correctness
        ENC[Encoding and decoding]
        VAL[Independent validator]
        MET[Metrics]
    end

    subgraph Data
        MOD[Models]
        IO[JSON / CSV / Excel / random generator]
        BENCH[Public benchmarks]
        CASES[Built-in cases]
        EDIT[Validated editing helpers]
    end

    WEB --> REG
    WEB --> EXP
    WEB --> DYN
    CLI --> REG
    CLI --> EXP
    REG --> RULES
    REG --> CP
    REG --> META
    REG --> BRUTE
    RULES --> ENC
    CP --> MOD
    META --> ENC
    ENC --> MOD
    ENC --> MET
    VAL --> MOD
    VAL --> MET
    EXP --> VAL
    DYN --> VAL
    IO --> MOD
    BENCH --> MOD
    CASES --> MOD
    EDIT --> MOD
    WEB --> EDIT
```

No UI module is imported by `models.py`, `metrics.py`, `validator.py`, `dataio.py`, `dynamic.py`, `experiments.py` or any solver module. Plotly figures are in `visualization.py`; Streamlit pages are in `smartsched/web/`.

## Core model

| Object | Responsibility |
|---|---|
| `Operation` | ID, route position, eligible machines and processing time per machine, setup family |
| `Job` | Ordered operations, release time, due date, priority, name |
| `Machine` | Availability start, initial setup family, unavailable intervals |
| `Instance` | Jobs, machines, sequence-dependent setup matrix, provenance metadata, derived hard constraints |
| `ScheduleEntry` | One scheduled processing operation |
| `Schedule` | Complete set of entries; sorted for display, validated independently |
| `Metrics` | Recomputed industrial indicators |
| `SolveResult` | Algorithm, objective, schedule, metrics, status, runtime, history, parameters, solver metadata |

Time is an **integer** in user-chosen units (normally minutes), which keeps the CP-SAT model exact and all algorithms comparable.

## Constraint semantics

`Instance.constraints` derives the hard feature set:

- `FLEXIBLE_MACHINES`: an operation has more than one eligible machine;
- `SEQUENCE_DEPENDENT_SETUP`: at least one setup duration is positive;
- `MACHINE_AVAILABILITY`: a machine has a nonzero availability start or downtime;
- `JOB_RELEASE_TIMES`: at least one job has release time > 0.

Each algorithm class declares `capabilities`. `BaseScheduler.assert_supported()` compares the instance feature set with the declaration and raises `UnsupportedConstraintError` before solving. Current single-objective algorithms all support the full set. NSGA-II performs the same check in its own interface.

**Setup semantics:** sequencing requires a minimum gap between the end of the previous operation and the start of the next operation on a machine. It is not a separately occupied task. This convention is shared by decoding, the validator and the CP-SAT model. Downtime blocks processing intervals; a required setup gap can overlap an idle/downtime gap.

## Encoding and decoding

```text
os       = a permutation of job labels; k-th occurrence of job j is its k-th operation
machines = one machine choice for each operation in canonical flattened order
```

The machine gene is stored by **operation**, not by the position in `os`. This avoids assigning an ineligible machine after a sequence crossover.

The default active decoder inserts each operation into the earliest feasible gap. Both adjacent changeovers, machine windows and job readiness are checked. Pass `active=False` for append-only decoding. Exhaustive enumeration uses that mode to represent fixed machine orders.

## CP-SAT model

For every operation:

- integer `start`, `end`;
- one Boolean per eligible machine, exactly one selected;
- an optional interval per machine, and `end = start + processing_time`;
- precedence and release constraints.

For capacity and downtime:

- optional intervals and `AddNoOverlap` per machine;
- fixed intervals for initial availability and downtime.

For sequence-dependent setup (when needed):

- a per-machine circuit with a depot;
- real arcs impose `start[j] >= end[i] + setup(family_i, family_j)`;
- depot arcs impose initial setup;
- self-loops represent operations not assigned to that machine.

The objective is one of makespan, sum of job completion times, total tardiness or weighted tardiness. The solver records OR-Tools status, proved bound, relative gap, branches/conflicts and a real solution history. The public optimal label requires raw OPTIMAL, equality of incumbent and bound, and an integer objective below 2^53. A feasible solution stops at `status="feasible"`; a missing solution raises `SolverError`.

## Validation independence

`validator.validate_schedule(instance, schedule)` uses only the instance and schedule. It does not call the decoder or any algorithm. It checks:

1. duplicate, unknown and missing operations;
2. job identity;
3. machine existence and eligibility;
4. processing time and interval consistency;
5. job release and precedence;
6. machine overlap;
7. initial availability and planned/breakdown downtime;
8. initial and between-operation setup gaps;
9. dynamic frozen operations (via `frozen_violations`);
10. claimed objective and metric summary (via `validate_result`, using an independent recomputation path).

## Dynamic rescheduling

The API retains `shift` for deferred maintenance. The case-3 UI defaults to `resume`. It preserves processed prefixes, splits interrupted work around downtime and reserves the original machine until all fragments finish. `DynamicResult.fragments` maps each logical task to its segments. Pass the effective instance and merged schedule into the next event. For unfinished orders the residual release date may exceed the original due date. Only the residual problem can inherit its solver certificate.

## Experiment provenance

`run_experiment()` runs each dataset × algorithm × seed under a time cap or fixed candidate-evaluation count. It stores:

- raw rows with status, objective, metrics, runtime, seed and validation result;
- summary rows with best, worst, mean, sample std, runtime and relative deviation;
- reference type (`known_optimum`, `best_known` or `best_found_in_experiment`);
- hardware, OS, Python, package versions and optional Git commit;
- parameters and a config copy.

When `validate=True`, each returned schedule is checked by `validate_result()`; failures are recorded rather than silently dropped.

`verify_archive` checks hashes, revalidates stored schedules and recomputes the summary. `statistics.py` performs paired comparisons. `validation_status=not_run` never contributes to verified averages.

## UI architecture

- `smartsched/web/app.py` owns page configuration, navigation, durable `config`, and sidebar context.
- Algorithm and objective settings are stored in `st.session_state["config"]`, not in transient widget keys, so they survive page navigation.
- Streamlit pages are thin: `params.py`, `run.py`, `results.py`, `experiments_view.py`, `dynamic.py`, `data_io.py`, `data_edit.py`, `learning.py`.
- The dynamic page explicitly switches its sidebar context to case 3, since it does not operate on the currently loaded instance.
- Plotly figures never import Streamlit.

## Data and licensing

- Original code: MIT.
- Benchmark files: ScheduleOpt, CC-BY-SA-4.0; manifest records source commit and BKS values.
- Original cases: `case1`, `case2`, `case3_base` created for this project.
- CSV is a flat operation table; JSON/Excel preserve downtime and setup matrices.

## Extension points

1. New constraints: add to models/validator/decoding and CP-SAT, then update capability declarations and docs.
2. New single-objective algorithm: implement `BaseScheduler.solve()`, return `SolveResult`, declare `capabilities`, register it, test it, then expose UI parameters.
3. New data format: add parser in `dataio.py` with explicit error handling and license/provenance handling.
4. New dynamic policy: replace or parameterize `dynamic.reschedule()`; always validate frozen history and the effective instance.
5. New research direction: first define state/action/objective/evaluation; do not start by adding a page.

## Known architectural limits

- Time is integer; batch, transport, worker skills and calendars are not modeled.
- Setup is a gap, not a resource-consuming task.
- NSGA-II has a separate interface and supports exactly two objectives.
- No persistent database or authentication; the web app stores session data in memory.
- No large-scale distributed solver or asynchronous job runner.
- The core package and the full repository are different distributions: docs/datasets are available in the repository; the wheel bundles docs and benchmark files under smartsched/resources.
