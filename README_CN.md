# SmartSched

**智能制造生产调度与优化平台**  
*Intelligent Manufacturing Scheduling & Optimization Platform*

[English](README.md) | 中文

[![License: MIT](https://img.shields.io/badge/License-MIT-0f5e56.svg)](LICENSE)
[![Benchmark data: CC-BY-SA-4.0](https://img.shields.io/badge/Data-CC--BY--SA--4.0-c27a3a.svg)](datasets/benchmarks/README.md)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-17211f.svg)](pyproject.toml)
[![CI](https://github.com/Perhaps110/111/actions/workflows/ci.yml/badge.svg)](https://github.com/Perhaps110/111/actions/workflows/ci.yml)

**仓库：** <https://github.com/Perhaps110/111>

<img src="assets/cover.png" alt="SmartSched cover" width="100%">

SmartSched 是一个面向 **JSSP / FJSP 学习、科研复现和工程入门** 的开源工作台。它把调度问题、约束规划、经典规则、元启发式、多目标优化、独立验证、可复现实作、公开基准和一个克制的 Web 界面放在同一个可运行项目中。

**60 秒判断它是否适合你**

- 你想真正理解生产调度，而不是只看一张漂亮甘特图；
- 你需要一个能检查“结果是否可行、目标是否算对、是否真的证明最优”的平台；
- 你希望从几十行代码开始，逐渐读懂 CP-SAT、GA、SA、TS、NSGA-II；
- 你需要可以继续扩展成论文/复试/实习作品的研究骨架。

> 它不是企业级 APS/MES 的替代品：没有真实设备接入、用户权限、多租户、财务库存，也没有把这些包装成已完成的功能。

## 目录

- [项目解决什么问题](#项目解决什么问题)
- [核心特性](#核心特性)
- [实际运行截图](#实际运行截图)
- [算法支持矩阵](#算法支持矩阵)
- [架构](#架构)
- [快速开始](#快速开始)
- [使用教程](#使用教程)
- [数据与基准](#数据与基准)
- [数学模型](#数学模型)
- [真实实验结果](#真实实验结果)
- [验证与测试](#验证与测试)
- [中文学习体系](#中文学习体系)
- [已知限制](#已知限制)
- [未来路线](#未来路线)
- [贡献、引用与许可](#贡献引用与许可)
- [参考文献](#参考文献)

## 项目解决什么问题

这个项目同时服务四个目标：

1. **算法学习**：从 FCFS 到 CP-SAT，再到 GA/SA/TS/NSGA-II，每个算法都有真实实现、编码说明和可运行例子；
2. **研究复现**：统一实例格式、固定种子、多重复实验、原始结果 CSV、环境/参数记录；
3. **正确性验证**：独立于求解器的验证器检查遗漏/重复工序、先后顺序、设备冲突、非法设备、加工时间、停机、换型和指标；
4. **工业工程理解**：明确区分加工、等待、流动、完工、拖期，以及利用率、负载平衡和 OEE。

支持的问题目前覆盖：

- 多机工况下的 JSSP 与 FJSP；
- 工序先后约束、设备能力约束；
- 订单释放时间、交货期、优先级；
- 设备起始可用时间、计划停机/维修窗口；
- 顺序相关换型时间；
- 订单插入与设备故障下的非抢占式滚动重调度。

## 核心特性

- **统一调度核心**：`Instance`、`Schedule`、`SolveResult`，算法不依赖 Streamlit；
- **独立验证器**：`validator.py` 不调用解码器或求解器，避免“算法错、验证也错”；
- **能力声明**：算法必须显式声明支持哪些 `Constraint`，不能悄悄忽略；
- **5 类调度规则 + 精确 CP-SAT + GA/SA/TS + 混合 GA+TS + NSGA-II**；
- **指标完整**：makespan、总完工、平均流动、总等待、拖期/加权拖期、准时率、设备利用率、空闲、负载平衡、瓶颈、WIP、相对偏差；
- **可复现实作**：同一实例、同一目标、同一时间预算、固定种子、多次独立重复；
- **公开基准**：FT、LA、Taillard、Brandimarte MK 的代表实例，含许可证和来源清单；
- **数据工程**：JSON/CSV/Excel 导入导出、可复现随机实例、三个自主设计案例；
- **Web 界面**：生产概览、订单、设备、工艺路线、参数、运行、结果、对比、动态、导入导出、学习中心；
- **图形**：交互甘特图、利用率热力图、负载图、交付图、WIP、收敛曲线、Pareto 前沿、浏览器端过程回放；
- **中文教学**：`docs/` 21 篇编号教学文档，另有 12 周学习计划与调研记录、`learning/` 独立脚本与 notebooks。

## 实际运行截图

以下截图来自本项目真实启动的 Streamlit 页面（1440px 桌面视口），不是设计稿或示意图片。

### 生产概览

![SmartSched overview](screenshots/01_overview.png)

### 优化结果分析

![SmartSched results](screenshots/04_results.png)

### 动态故障与插单

![SmartSched dynamic](screenshots/05_dynamic.png)

更多截图：`screenshots/02_parameters.png`、`screenshots/03_algorithm_run.png`、`screenshots/06_playback.png`、`screenshots/07_experiment.png`、`screenshots/08_experiment_chart.png`。

## 算法支持矩阵

✓ 表示在模型/解码器中显式处理；**所有单目标算法都声明支持四类硬约束**，能力检查会在求解前强制执行。没有“界面提供、算法忽略”的约束。

| 算法 | 多机柔性 | 顺序换型 | 设备停机 | 释放时间 | 多目标 | 最优性状态 |
|---|---:|---:|---:|---:|---:|---|
| FCFS | ✓ | ✓ | ✓ | ✓ | — | 可行解，不证明最优 |
| SPT | ✓ | ✓ | ✓ | ✓ | — | 可行解，不证明最优 |
| LPT | ✓ | ✓ | ✓ | ✓ | — | 可行解，不证明最优 |
| EDD | ✓ | ✓ | ✓ | ✓ | — | 可行解，不证明最优 |
| MWKR | ✓ | ✓ | ✓ | ✓ | — | 可行解，不证明最优 |
| CP-SAT | ✓ | ✓ | ✓ | ✓ | — | `optimal` / `feasible`，取决于求解证明 |
| GA | ✓ | ✓ | ✓ | ✓ | — | 启发式可行解 |
| SA | ✓ | ✓ | ✓ | ✓ | — | 启发式可行解 |
| TS | ✓ | ✓ | ✓ | ✓ | — | 确定性启发式可行解 |
| Hybrid GA+TS | ✓ | ✓ | ✓ | ✓ | — | 启发式可行解 |
| NSGA-II | ✓ | ✓ | ✓ | ✓ | ✓ | 近似 Pareto 前沿 |

说明：

- 调度规则只生成一个可行解，`time_limit` 不改变规则结果；
- CP-SAT 使用单线程工作器以提高可复现性；
- TS 是确定性搜索，seed 仅记录；GA/SA/NSGA-II 使用 seed；
- NSGA-II 使用独立的 `NSGAResult` 接口，不进入单目标对比实验。

## 架构

```mermaid
flowchart LR
    UI[Streamlit UI<br/>smartsched/web] --> EXP[实验与运行入口<br/>experiments / registry]
    CLI[CLI<br/>cli.py] --> EXP
    EXP --> ALG[算法统一接口<br/>scheduling/*]
    ALG --> ENC[编码 / 解码<br/>encoding.py]
    ENC --> CORE[数据模型与指标<br/>models.py / metrics.py]
    ALG --> VAL[独立验证器<br/>validator.py]
    EXP --> VAL
    DATA[JSON / CSV / Excel / 生成器 / Benchmark] --> CORE
    UI --> VIZ[Plotly 可视化<br/>visualization.py]
    VIZ --> CORE
```

主要目录：

```text
smartsched/               核心包（不依赖 Streamlit）
├── models.py             实例、工序、设备、排程、约束
├── metrics.py            工业工程指标
├── validator.py          独立可行性验证
├── scheduling/           调度规则、CP-SAT、GA、SA、TS、NSGA-II、混合算法
├── dynamic.py            非抢占式滚动重调度
├── dataio.py             JSON / CSV / Excel
├── benchmark.py          公开基准与文本格式
├── experiments.py        公平对比实验
├── generator.py          可复现随机实例
├── visualization.py      Plotly 图形
├── web/                  Streamlit 页面
├── cli.py                命令行
docs/                     中文教学文档
learning/                 独立学习脚本与 notebooks
datasets/benchmarks/      CC-BY-SA-4.0 公开基准与来源
tests/                    pytest 测试
```

## 快速开始

### 前置

- Python **3.10+**（验证环境为 3.12）；
- 推荐在虚拟环境中运行；
- 只有下载依赖时需要网络。

### 1) 进入仓库根目录

```bash
git clone https://github.com/Perhaps110/111.git SmartSched
cd SmartSched
```

仓库实际地址为 <https://github.com/Perhaps110/111>；克隆到 `SmartSched` 目录。

### 2) 安装

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 3) 运行测试

```bash
python -m pytest -q
```

### 4) 启动界面

```bash
python -m streamlit run app.py
```

打开终端提示的本地地址（默认 `http://localhost:8501`）。

### 5) 命令行

```bash
smartsched list-cases
smartsched solve --instance case1 --algorithm CP-SAT --time-limit 5
smartsched solve --instance ft06 --algorithm CP-SAT --time-limit 10
smartsched experiment --config configs/experiment_smoke.json --output reports/experiments
```

### Windows 一键启动

双击仓库根目录的 [`start_windows.bat`](start_windows.bat)。脚本创建/激活 `.venv`、执行 editable 安装并启动 Streamlit。

Linux/macOS：

```bash
chmod +x start_linux_mac.sh
./start_linux_mac.sh
```

详细环境说明见 [`docs/02_项目环境与运行.md`](docs/02_项目环境与运行.md)。

## 使用教程

1. **生产概览**：查看当前实例的订单、设备、瓶颈、WIP 和基线排程；
2. **订单管理 / 设备管理 / 工艺路线**：手工维护订单属性、设备、停机、换型矩阵和工序路线；
3. **调度参数**：选择算法、目标、时间预算、seed 和算法参数；能力矩阵会在求解前检查；
4. **算法运行**：启动求解；结果立即由独立验证器复核；
5. **结果分析**：观察优化前后差异、甘特图、负载、利用率热力图、收敛曲线、交付与 WIP；
6. **对比实验**：多算法 × 多 seed × 多数据集，保存原始记录和汇总；
7. **动态调度**：内置案例3，在 t=12 冻结已开工工序，插入 MC1 故障和紧急订单，再滚动重排；
8. **数据导入导出**：JSON/CSV/Excel；可生成固定 seed 随机实例；
9. **学习中心**：直接阅读中文文档和学习计划。

更多教程、公式推导和练习题从 [`docs/00_项目导读.md`](docs/00_项目导读.md) 开始。

## 数据与基准

### 自主案例

- `case1`：3 订单 × 3 设备入门 JSSP，已知最优 makespan=10，可手算/穷举；
- `case2`：8 订单 × 4 设备液压零部件柔性加工车间，含 A/B/C 换型、释放时间、G1 保养；
- `case3_base`：6 订单 × 3 设备动态调度基线，用于故障与紧急插单实验。

### 公开基准

内置 15 个 ScheduleOpt 基准（JSSP：FT06/FT10/FT20、LA01–05、TA01–03；FJSP：MK01–04）。来源、commit、许可证、是否已知最优与 BKS 记录在 [`datasets/benchmarks/manifest.json`](datasets/benchmarks/manifest.json)。

- 数据许可证：**CC-BY-SA-4.0**，与项目代码的 MIT 许可证分开；
- FT06 已知最优 55，MK01 已知最优 40，项目测试用 CP-SAT 交叉验证；
- 未内置全部 JSPLIB 实例，因为审计时其仓库缺少清晰顶层许可证；本项目只提供解析器；
- 外部文本格式支持 JSPLIB/FJSPLIB，见 `smartsched/benchmark.py`。

## 数学模型

时间单位为整数分钟。关键决策是工序开始时间 $S_i$、结束时间 $E_i$ 和机器选择 $y_{im}$。

$$
\min\ C_{\max}
$$

约束：

$$
\sum_{m \in M_i} y_{im}=1,\qquad
E_i=S_i+\sum_{m\in M_i}p_{im}y_{im}
$$

同一工件的先后工序：

$$
S_j \ge E_i \quad\text{for every precedence }i\to j
$$

机器容量通过 optional interval + `NoOverlap` 表达；停机是同一机器上的固定区间；顺序换型通过每台机器的 circuit 弧传播：

$$
S_j \ge E_i + s_{f(i),f(j)} \quad\text{if arc }i\to j\text{ is selected}
$$

换型是最小间隔，不是独立占用任务。完整的变量、约束、电路建模、目标和求解状态说明见 [`docs/04_数学模型与运筹学.md`](docs/04_数学模型与运筹学.md) 与 [`docs/07_约束规划与ORTools.md`](docs/07_约束规划与ORTools.md)。

## 真实实验结果

以下数字来自实际运行，不是预设或从论文抄来的结果。配置：makespan 目标、**每个运行 3 秒预算**、seeds `[0, 1, 2]`、10 个算法、4 个数据集，共 **120 次运行，0 次失败**；所有结果通过独立验证。

表中是 3 个 seed 的 **best**；均值、样本标准差、运行时间和相对偏差在 [`docs/experiments_report.md`](docs/experiments_report.md) 与原始 CSV 中。

| 算法 | case1 | case2 | FT06 | MK01 |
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

参考值：case1 最优 10（穷举+CP-SAT），FT06 最优 55，MK01 最优 40（已知最优）；case2 本次实验以“实验内最佳可行值 46”为参考，项目测试在更长预算下可证明 46 最优。

**解读边界**：

- 这只是本机、8 核 aarch64、Python 3.12.15、OR-Tools 9.15.6755、3 秒预算下的结果；不能外推为跨硬件通用排名；
- GA/SA 是随机启发式，表里的 best 不是均值，稳定性要看标准差；
- CP-SAT 只有在状态为 `optimal` 时才证明最优；3 秒预算下 case2 的某些 seed 可能只返回 `feasible`；
- TS 在本版本是确定性搜索；调度规则没有随机性，重复 seed 只说明可复现，不说明统计独立。

原始实验目录：`reports/experiments/benchmark-report-20261215-203410/`（含 `runs.csv`、`summary.csv`、`metadata.json`、`config.json`）。

![Algorithm comparison](screenshots/08_experiment_chart.png)

## 验证与测试

本地验证结果（当前仓库快照）：

- **82 个 pytest 测试全部通过**；
- **Ruff 静态检查通过**（配置的 E/F/I 规则）；
- **核心包语句覆盖率 91%**（`--cov=smartsched`，按 `pyproject.toml` 排除 Web/CLI），其中：
  - CP-SAT 95%、GA 95%、SA 91%、TS 91%、NSGA-II 96%；
  - 独立验证器 97%；
- 测试覆盖：可行/异常输入、指标手算、验证器各违规分支、固定种子复现、NSGA-II 非支配性、动态冻结与故障顺延、数据导入导出往返、CLI、Streamlit 页面和图表。

已交叉验证：

- case1：穷举 1,680 个序列与 CP-SAT 均给出 makespan 10；
- FT06：CP-SAT 得到公开最优 55；
- MK01：CP-SAT 得到公开最优 40；
- case2：CP-SAT 在较长预算下得到 `optimal` 46。

完整记录见 [`docs/verification_report.md`](docs/verification_report.md)、[`reports/coverage.txt`](reports/coverage.txt)；原始 XML 为 `reports/coverage.xml`。不能把测试覆盖率当作算法最优性证明。

## 中文学习体系

- 教学文档：`docs/00`–`docs/20`，涵盖 Python、工业工程、数学模型、JSSP/FJSP、调度规则、CP-SAT、GA/SA/TS、NSGA-II、动态调度、可视化、实验、软件工程、Git、研究方法、未来方向；
- 独立示例：`learning/01_python_basics`–`learning/12_research_experiments`，尽量保持少封装、几十行起步；
- Notebooks：`learning/notebooks/` 共 5 个；
- 12 周碎片化计划：[`docs/learning_plan_12weeks.md`](docs/learning_plan_12weeks.md)；
- 研究扩展：[`RESEARCH_ROADMAP.md`](RESEARCH_ROADMAP.md) 与 [`docs/20_未来研究方向.md`](docs/20_未来研究方向.md)。

推荐路径：先读 `docs/03`、`04`，再运行 `learning/03_simple_scheduling`；然后按规则 → CP-SAT → GA/SA/TS → FJSP/多目标 → 动态/实验逐步推进。每个算法文档都包含原理、公式、伪代码、手算、代码、复杂度、常见错误、优缺点、改进方向、练习和参考答案。

## 已知限制

请在使用前了解这些边界：

- 动态调度目前固定演示 `case3`，是非抢占的确定性离线重排，不是实时数字孪生；已在制工序不拆分，故障窗口与冻结工序冲突时维修顺延；
- 只支持整数时间；换型是最小间隔语义，不是占用设备的独立任务；
- 无能耗/碳排、工人技能/班次、多工厂运输、云制造、RL/GNN；
- 无数据库、用户认证、云端多租户、MES/SCADA 接口；
- CSV 只保存扁平工序表，不能保留换型矩阵或停机窗口，完整数据请用 JSON/Excel；
- 调度规则是静态优先级列表 + 串行解码，不等价于完整的在线事件驱动派工系统；
- 没有 GPU 训练或大规模并行；大规模 CP-SAT 可能超出预算；
- NSGA-II 只支持恰好两个目标；它是启发式，不能保证完整 Pareto 集。

## 未来路线

短期工程计划见 [`ROADMAP.md`](ROADMAP.md)；研究方向见 [`RESEARCH_ROADMAP.md`](RESEARCH_ROADMAP.md)，包括改进 GA/局部搜索、设备故障动态调度、低碳/能耗、数字孪生、多工厂、RL、GNN、人机协同和云制造。

这些方向目前都**没有**被实现，也不会在界面中被冒充为已完成。

## 贡献、引用与许可

- 贡献指南：[`CONTRIBUTING.md`](CONTRIBUTING.md)
- 行为准则：[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)
- 安全说明：[`SECURITY.md`](SECURITY.md)
- 引用：见 [`CITATION.cff`](CITATION.cff)
- 项目代码：**MIT**；基准数据：**CC-BY-SA-4.0**（见 [`NOTICE`](NOTICE)、[`datasets/benchmarks/README.md`](datasets/benchmarks/README.md)）

选择 MIT 的原因：算法和教学代码希望被广泛学习、修改和复用；MIT 简单、与当前依赖兼容。基准数据沿用上游 CC-BY-SA-4.0，不能重新标成 MIT；两者在文件级明确区分。

本仓库原有的 README 原文保留在 [`README_ORIGINAL.md`](README_ORIGINAL.md)。

## 参考文献

真正的实现和来源以仓库内文档与 `datasets/benchmarks/manifest.json` 为准。以下仅列可核实的研究入口：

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

如果你用这个项目学习，最有价值的下一步不是马上加更多页面，而是**自己重写一个小算法，并让它通过独立验证器**。
