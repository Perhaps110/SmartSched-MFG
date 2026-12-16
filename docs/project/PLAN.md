# Development plan and decisions

## 0.2.0 增量路线

基于现有仓库，先建立反例与独立验证，再补故障策略与公平预算。完成工作台、归档复核、文档和发布检查。保留 Python 导入名和 CLI 名 smartsched，发布包名为 smartsched-mfg。

---

# 历史快照 · 0.1 系列（以下内容不代表当前版本）

## Goal

Build a high-quality open-source SmartSched platform that supports learning, research replication and extension, with algorithm correctness above UI polish.

## Phases and status

| Phase | Content | Status |
|---|---|---|
| 1 | Research, licensing, requirements | Done locally — [`docs/research.md`](../research.md) |
| 2 | Data model, metrics, constraint semantics | Done |
| 3 | Dispatch rules, encoding/decoding, independent validator | Done |
| 4 | CP-SAT, GA, SA, TS | Done |
| 5 | FJSP and setup/downtime/release constraints | Done |
| 6 | Streamlit UI and Plotly visualisations | Done locally; browser-checked |
| 7 | Dynamic rescheduling and multi-objective | Partial — non-preemptive rolling + NSGA-II; no stochastic process simulation |
| 8 | Benchmarks and experiments | Done for current snapshots; more seeds/statistics are future work |
| 9 | Chinese docs, learning scripts, notebooks | Done; maintain synchronously |
| 10 | Release preparation | Local artifacts done; remote repository/CI/Release not created |

## Key technical decisions

1. **Integer time.** Keeps CP-SAT exact and all algorithms comparable.
2. **Setup = minimum gap.** Not an independent resource-consuming task. Same semantics in decoder, validator and CP-SAT.
3. **Independent validator.** No call into decoder or solver.
4. **Explicit capabilities.** Constraint support is a code-level contract, not a UI claim.
5. **Separate NSGA-II interface.** Multi-objective result is a Pareto front, not a single `SolveResult`.
6. **No forced unknown model.** Missing features (energy, workers, RL) are listed as future research, not mocked.
7. **Local-first UI.** Streamlit avoids a heavy React/FastAPI stack for a beginner; core remains usable from Python/CLI.
8. **Licenses:** MIT for original code; ScheduleOpt data remains CC-BY-SA-4.0. JSPLIB full data was not bundled due license uncertainty.
9. **Benchmark reproducibility.** Source commit, path, license and BKS are recorded in a manifest; raw files are unmodified.
10. **Real result policy.** Heuristics are `feasible`; only solver-proved solutions are `optimal`.
11. **Durable UI config.** Algorithm/objective settings live in `st.session_state["config"]`, not transient widget keys.
12. **Dynamic policy documented.** Frozen `start < T`; in-progress finish; breakdown shifted; no preemption.

## Deliberate non-goals for v0.1.0

- Real-time SCADA/MES integration;
- energy/carbon optimization;
- worker/shift modeling;
- multi-factory/cloud manufacturing;
- RL/GNN;
- multi-user/web deployment;
- replacing commercial APS/MES.

## Open decisions for future versions

- whether setup should occupy a resource or include setup operators;
- whether time needs continuous/float precision;
- which multi-objective evaluation metric (hypervolume/IGD) to standardize;
- whether to add SQLite persistence for experiment history;
- whether to split `NSGA-II` into a formal multi-objective base interface;
- how to package docs and benchmark data for non-editable installs.
