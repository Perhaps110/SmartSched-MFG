# Tasks

## 0.2.0 验收

- [x] 修正最优性判定、混合搜索历史、缺失交期和停机关键块。
- [x] 维修中断续做、逾期积压、验证器独立复算和可用产能指标。
- [x] 30 种子预算、检验与消融、归档逐条复核、工作台与学习材料。
- [ ] 覆盖更多真实产线事件、留出算例和多平台启动测试。

---

# 历史快照 · 0.1 系列（以下内容不代表当前版本）

## Completed in the current snapshot

- [x] Research 5+ real projects and datasets with verified licenses/links
- [x] Core models with validation and capabilities
- [x] Independent schedule validator and metric recomputation
- [x] Dispatch rules FCFS/SPT/LPT/EDD/MWKR
- [x] CP-SAT JSSP/FJSP with release, setup, downtime, objectives
- [x] GA, SA, TS, Hybrid GA+TS, NSGA-II
- [x] Small exhaustive verification and CP-SAT cross-check
- [x] Independent metrics and hand-calculated tests
- [x] JSON/CSV/Excel I/O and random instance generator
- [x] Built-in cases 1/2/3
- [x] 15 public benchmarks with manifest and CC-BY-SA license
- [x] Fixed-seed, repeated, validated comparison experiments
- [x] 120-run reported experiment (3 s, 3 seeds) with raw data
- [x] Non-preemptive dynamic rescheduling with freeze + breakdown + urgent order
- [x] Streamlit pages and Plotly charts
- [x] Linux/macOS one-click start verified locally
- [x] Data editor save logic extracted to pure, tested helpers with strict validation
- [x] Browser screenshots from the running app
- [x] README_CN, README, LICENSE, NOTICE, CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, CITATION, CHANGELOG, ROADMAP
- [x] pyproject, GitHub Actions workflow, start scripts
- [x] Chinese teaching docs (21 numbered chapters + plan + research)
- [x] learning/ scripts and 5 notebooks
- [x] pytest tests, coverage report, Streamlit AppTest

## Open / next

- [ ] Remote GitHub repository, first push and actual CI run (requires explicit user approval)
- [ ] Manual Windows run test for `start_windows.bat`
- [ ] More seeds and statistical tests (confidence intervals, paired tests) for research claims
- [ ] Systematic large-instance runtime/memory benchmark
- [ ] Notebook execution CI (currently structure checked, not run in GitHub Actions)
- [ ] Configurable dynamic policy and scenario editor; current UI demonstrates case 3
- [ ] Web experiment persistence / database and user authentication (not v0.1)
- [ ] Energy/carbon model with real power-data sources
- [ ] Worker skills, shifts, attendance and human–robot collaboration
- [ ] Multi-factory transport and cloud-manufacturing prototype
- [ ] RL/GNN environments and fair evaluation protocol
- [ ] Formal static typing and lint gate in CI
- [ ] Internationalized UI strings (current UI is Chinese-first with English technical labels)
- [ ] Private security reporting address once a real repository exists

## Quality gates for any next change

- [ ] `python -m pytest -q` passes
- [ ] `python -m ruff check smartsched tests examples app.py` passes
- [ ] New constraints are modelled in CP-SAT, decoder, validator, and capability declaration
- [ ] New algorithm has seed/repeat tests and a feasible-solution validator check
- [ ] No fabricated numbers in docs or screenshots
- [ ] License/provenance updated for new data
- [ ] [`docs/verification_report.md`](../verification_report.md) and screenshots refreshed if evidence changes
