# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的基本风格，版本号采用语义化版本。

## [Unreleased]

- Validate integer input and reject conflicting job, machine, operation and setup records in JSON, CSV and Excel imports.
- Check uninterrupted resumption on the original machine after repairs and cross-check experiment rows against their protocol and recorded schedules.
- Preserve GA stagnation settings, SA temperature calibration and Hybrid tabu settings for deterministic replay under a fixed evaluation budget.
- Skip impossible insertion gaps, compare each NSGA-II pair once and reuse operation indexes during metric calculation and validation. See the [local verification results](docs/verification_report.md).

## [0.2.0]

- SmartSched MFG branding, local workbench, bundled benchmark and teaching resources.
- Corrected proof status, missing due dates, historical search traces and critical-block gaps.
- Added independent KPI checks, interruption and resumption, archived schedules and paired analysis.
- Refreshed experiment results, screenshots, Chinese teaching material and regression tests.

## [0.1.0] - 2026-12-15

首个可由本地运行的研究/教学版本。

### Added

- JSSP/FJSP 数据模型：工序、工件、设备、释放时间、交期、优先级、换型族、设备不可用区间；
- 顺序相关换型、机器停机、柔性设备选择的建模与独立的可行性验证器；
- FCFS、SPT、LPT、EDD、MWKR 调度规则；
- 基于 OR-Tools CP-SAT 的 JSSP/FJSP 约束规划模型与最优性状态记录；
- GA、SA、TS、Hybrid GA+TS 与 NSGA-II；
- 工业工程指标：makespan、总完工、平均流动、总拖期/加权拖期、准时率、设备利用率、空闲、负载平衡、瓶颈、WIP、相对偏差；
- 小规模穷举辅助验证；
- 动态滚动重调度：冻结已开工工序、故障窗口、紧急插单、非抢占式处理；
- 标准基准读取与 15 个 ScheduleOpt 实例（CC-BY-SA-4.0）及来源清单；
- JSON/CSV/Excel 导入导出与可复现随机实例生成器；
- 订单、设备、停机、换型和工艺路线的保存逻辑抽为可测试的纯函数，部分填写行不再被静默丢弃；
- 固定种子、多算法、多重复实验，原始记录与环境信息保存；
- Streamlit 工业软件风格界面：概览、订单、设备、工艺路线、参数、运行、结果、对比实验、动态调度、导入导出、学习中心；
- 可交互 Plotly 甘特图、利用率热力图、收敛曲线、交付/负载/WIP 图、Pareto 前沿与浏览器端过程回放；
- 中文教学文档、独立 `learning/` 示例、12 周学习计划、研究路线图；
- Pytest 测试、覆盖率配置与 GitHub Actions 工作流。

### Known limitations

- 动态调度仅支持非抢占式的离散事件重排，不是实时数字孪生或随机过程仿真；
- 没有能耗/碳排放模型、人员/技能资源、多工厂协同、云制造或强化学习实现；
- CP-SAT 使用单线程可复现配置；大规模问题的精确求解可能超过预算；
- 调度规则为透明但简单的优先级列表实现，不等价于完整的在线事件驱动派工系统；
- CSV 不能保存停机窗口与换型矩阵，完整交换应使用 JSON 或 Excel；
- 界面为本地 Streamlit 单机版本，没有用户认证、数据库和多用户隔离。
