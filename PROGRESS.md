# Progress

## Snapshot

- Date: 2026-12-15
- Stage: local release-candidate / research-teaching edition
- Version: `0.1.0`
- Location: `/root/workspace/SmartSched`
- Git: local repository initialized, branch `main`, files staged; **not committed, no remote, nothing pushed**. Author identity was not invented; configure `user.name`/`user.email` and make the first commit yourself.
- Public status: NOT published to GitHub; no stars/users/contributors/releases are claimed.

## What is complete

### Algorithms and models

- Integer-time JSSP/FJSP model with release time, due date, priority, flexible machines, sequence-dependent setup gaps, machine availability and downtime.
- FCFS, SPT, LPT, EDD, MWKR.
- OR-Tools CP-SAT with makespan, sum completion, total tardiness, weighted tardiness.
- GA, SA, TS, Hybrid GA+TS, NSGA-II.
- Small exhaustive enumeration (`brute_force`).
- Unified encoder/decoder and validated result objects.
- Explicit constraint capability checks.

### Correctness

- Independent feasibility validator checks completeness, duplicates, identity, eligibility, processing time, precedence, release, overlap, downtime, setup, and objective/metric claims.
- Dynamic frozen-operation validation.
- 82 pytest tests passed locally.
- Coverage: 91% for the core package, validator 97%, CP-SAT 95%, GA 95%, SA 91%, TS 91%, NSGA-II 96%.
- Ruff lint passes for `smartsched`, `tests`, `examples`, `app.py`.
- FT06 (known optimum 55) and MK01 (known optimum 40) cross-checked with CP-SAT.
- Case 1 exhaustive optimum 10 vs CP-SAT 10.

### Data and experiments

- Three original cases; 15 public benchmarks with CC-BY-SA-4.0 license and manifest.
- JSON/CSV/Excel I/O; reproducible random generator.
- Actual experiment: 120 runs, 0 failures, 3 s budget, 3 seeds, 4 datasets, 10 algorithms; raw files in `reports/experiments/benchmark-report-20261215-203410/`.
- Reports: `docs/experiments_report.md`, `docs/verification_report.md`.
- Note: experiment metadata has `git_commit: null` because the repo was not initialized at execution time. Do not fabricate a commit for it.

### Interface

- Streamlit app checked in Chromium:
  - overview, parameters, CP-SAT run, results, dynamic scheduling, playback, experiments.
- Real screenshots in `screenshots/` (8 PNGs).
- Streamlit AppTest covers all pages, cross-page algorithm configuration, one real CP-SAT run and one dynamic run.
- Deploy button hidden; responsive style; restrained industrial visual language.
- Durable configuration moved out of transient widget keys after a real bug was found.
- Dynamic page clearly switches sidebar context to case 3.

### Teaching and engineering

- 21 numbered teaching chapters, research notes, 12-week plan, verification and experiment reports under `docs/`.
- 12 standalone learning scripts run successfully; 5 notebooks validated and executed with `nbclient` and kept with their real outputs.
- `RESEARCH_ROADMAP.md`, `ARCHITECTURE.md`, `PLAN.md`, `TASKS.md`, `AGENTS.md`.
- README/README_CN, LICENSE, NOTICE, CITATION, CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, CHANGELOG, ROADMAP.
- pyproject with console script, optional dev/notebooks dependencies, pytest/coverage config, Ruff rules.
- CI workflow for Python 3.11/3.12 (not yet executed remotely).
- Linux/macOS one-click script was actually run in this environment: it created `.venv`, installed the project, and served the app on port 8501.

## Commands used for the final verification

```bash
python3 -m ruff check smartsched tests examples app.py
python3 -m pytest --cov=smartsched --cov-report=term-missing \
  --cov-report=xml:reports/coverage.xml
python3 examples/01_solve_case1.py
python3 examples/02_benchmark_ft06.py
python3 examples/03_dynamic_breakdown.py
python3 examples/04_fair_experiment.py
```

All 12 learning scripts were run; all 5 notebooks were executed. The Streamlit app was started with:

```bash
python3 -m streamlit run app.py --server.headless true \
  --server.address 127.0.0.1 --server.port 8501
```

and checked with Chromium. A local service may still be running on port 8501 for this session; this is not required for the repository.

## Current known limitations / problems

1. **Dynamic demo is fixed to case 3.** It does not operate on the currently loaded instance. It is non-preemptive and deterministic; no stochastic failure simulation, rework, material shortage, or multi-event policy engine.
2. **No energy/carbon, workers, shifts, multi-factory, cloud manufacturing, RL or GNN.** These are only research roadmap entries.
3. **No database, authentication, multi-user deployment, REST API or MES/SCADA interface.** Streamlit state is session-local.
4. **CSV loses setup matrix and downtime.** JSON/Excel are required for lossless exchange.
5. **Dispatch rules are simple list schedulers**, not an online event-driven dispatcher.
6. **Experiment scope is limited:** one hardware/software setting, 3 seeds, no formal significance tests or confidence intervals yet. Best-of-seed tables are not means.
7. **CI only exists as a local workflow file.** There is no remote run badge and no actual push.
8. **Windows `.bat` has not been run in a native Windows cmd/PowerShell session.** The Linux script was executed successfully; cross-platform CI tests only Python.
9. **Full docs/datasets are repository assets.** A non-editable wheel may not contain them; use the repository with `pip install -e .` as documented.
10. **Some core-adjacent coverage is below 90%** (benchmark/data I/O/experiment orchestration). Algorithm and validator targets are met, but future changes should increase error-path coverage.
11. **Not every external data license is bundled.** JSPLIB full data was intentionally not redistributed due unclear license in the audit; only parsers were added.
12. **No formal proof of the model or static type-checking gate.** Tests and cross-checks provide evidence, not proof.

## Next steps, in priority order

1. Set your real Git author identity and make the first local commit; inspect `git diff --cached` if staging looks wrong.
2. Create an empty GitHub repository and push **only after you approve**; then verify the CI run.
3. Run `start_windows.bat` on a real Windows machine and record the result.
4. Add more seeds and statistical tests to the experiment report (paired tests, confidence intervals).
5. Decide if a configurable dynamic scenario editor and multi-event rolling horizon should be the next feature.
6. Improve error-path tests for `dataio.py`, `benchmark.py`, `experiments.py`.
7. Add a persistence layer (SQLite) for experiment history if the project becomes a maintained platform.
8. Only after the simulator/data protocol is stable, start an RL/GNN or energy research branch.

## Rules for resuming

- Read `AGENTS.md`, `TASKS.md`, `ARCHITECTURE.md` first.
- Do not push, publish, buy services or change licenses without explicit approval.
- Do not delete failing tests or change the validator to make a bad schedule pass.
- Do not label heuristic results as optimal.
- Do not report results without rerunning after a model/code/budget change.
- Preserve raw experiment CSVs and the CC-BY-SA notices for benchmark data.
