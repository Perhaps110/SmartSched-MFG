# Progress

## 本地候选版 · 基于 36e755d

- 加强整数输入、续做片段和实验归档校验，补齐 GA、SA、Hybrid 参数，优化解码、指标计算和 NSGA-II 分层。
- Windows 11、Python 3.12.7 环境下 176 项测试通过，核心覆盖率 93%。复核原有 678 条实验结果，按固定评价预算复跑的 570 份排程逐条一致。记录及命令见[验证报告](../verification_report.md)。
- 原有实验档案、教学截图、模型和许可保留。其他操作系统、Python 版本和真实浏览器尚未按本次改动重测。

## 0.2.0 · SmartSched MFG

- 基于 Perhaps110/SmartSched-MFG 的 d0cff9b 增量开发。实验核心 c7e068a，复核数据与工作台 dd275c8。
- 已完成最优性、独立指标审计、交期、冻结与续做、搜索历史、预算和统计修正。128 项测试通过，排除 Web 层和 CLI 入口后的核心包语句覆盖率为 92%。浏览器完成 11 页检查，12 个脚本和 5 本 Notebook 已执行。
- 复核 5 份归档，共 678 次运行。命令与解释见 [docs/experiments_report.md](../experiments_report.md) 和 [docs/verification_report.md](../verification_report.md)。旧归档仅供历史追溯。
- 下一步按 [ROADMAP.md](../../ROADMAP.md) 开展独立测试集验证、随机多事件仿真和教学材料持续校验。维护时避免把剩余子问题上界当成完整计划的证明。
- 仓库地址为 https://github.com/Perhaps110/SmartSched-MFG 。项目、包名与工作台标识已更新，此前远端设置变更受集成权限限制。

---

# 历史快照 · 0.1 系列（以下内容不代表当前版本）

## Snapshot

- Date: 2026-12-15
- Stage: published research-teaching edition
- Version: `0.1.0`
- Location: `/root/workspace/SmartSched`
- Git: branch `main` is published at <https://github.com/Perhaps110/SmartSched-MFG>; the first SmartSched import commit is `f8a8380`, authored as `Perhaps110 <366919367+Perhaps110@users.noreply.github.com>`. The repository's original README is preserved as [`README_ORIGINAL.md`](README_ORIGINAL.md).
- Public status: published; no stars, users, contributors or releases are claimed. The first GitHub Actions run completed with success on Python 3.11 and 3.12.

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
- Reports: [`docs/experiments_report.md`](../experiments_report.md), [`docs/verification_report.md`](../verification_report.md).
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
- [`RESEARCH_ROADMAP.md`](../../RESEARCH_ROADMAP.md), [`ARCHITECTURE.md`](../../ARCHITECTURE.md), [`PLAN.md`](PLAN.md), [`TASKS.md`](TASKS.md), [`AGENTS.md`](../../AGENTS.md).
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
7. **Remote CI is now verified for the import commit** (run `49552251868`, Python 3.11/3.12). It runs the test suite and short smoke checks, not full benchmark performance evaluation; later commits need their own run.
8. **Windows `.bat` has not been run in a native Windows cmd/PowerShell session.** The Linux script was executed successfully; cross-platform CI tests only Python.
9. **Full docs/datasets are repository assets.** A non-editable wheel may not contain them; use the repository with `pip install -e .` as documented.
10. **Some core-adjacent coverage is below 90%** (benchmark/data I/O/experiment orchestration). Algorithm and validator targets are met, but future changes should increase error-path coverage.
11. **Not every external data license is bundled.** JSPLIB full data was intentionally not redistributed due unclear license in the audit; only parsers were added.
12. **No formal proof of the model or static type-checking gate.** Tests and cross-checks provide evidence, not proof.

## Next steps, in priority order

1. Decide whether to rename the repository from `111` to `SmartSched` and update its description/topics; this requires explicit approval.
2. Run `start_windows.bat` on a real Windows machine and record the result.
3. Add more seeds and statistical tests to the experiment report (paired tests, confidence intervals).
4. Decide if a configurable dynamic scenario editor and multi-event rolling horizon should be the next feature.
5. Improve error-path tests for `dataio.py`, `benchmark.py`, `experiments.py`.
6. Add a persistence layer (SQLite) for experiment history if the project becomes a maintained platform.
7. Only after the simulator/data protocol is stable, start an RL/GNN or energy research branch.

## Rules for resuming

- Read [`AGENTS.md`](../../AGENTS.md), [`TASKS.md`](TASKS.md), [`ARCHITECTURE.md`](../../ARCHITECTURE.md) first.
- Do not push new changes, rename the repository, buy services or change licenses without explicit approval.
- Do not delete failing tests or change the validator to make a bad schedule pass.
- Do not label heuristic results as optimal.
- Do not report results without rerunning after a model/code/budget change.
- Preserve raw experiment CSVs and the CC-BY-SA notices for benchmark data.
