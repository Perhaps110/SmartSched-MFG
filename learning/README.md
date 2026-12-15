# SmartSched 初学者学习目录

这个目录是**独立、可从零运行**的调度优化入门课程。它不依赖 Streamlit 页面，也不需要先读懂主项目；前 9 节都不依赖主项目的 `smartsched` 包（其中 06 节需要 OR-Tools，02/05 节使用 NumPy/Pandas/Plotly），第 10–12 节再对照主项目的真实接口。

贯穿全程的玩具实例是主项目的 **案例 1（3×3 Job Shop）**：

| 工件 | 工序路线（设备, 加工时间） | 交货期 |
|---|---|---|
| J1 | M1(3) → M2(2) → M3(4) | 12 |
| J2 | M2(2) → M1(3) → M3(1) | 10 |
| J3 | M3(4) → M1(2) → M2(3) | 15 |

- 3 台设备、3 个工件、每工件 3 道工序，共 9 道工序。
- 设备总负载：M1=8、M2=7、M3=9，所以 **makespan 下界 = 9**。
- 穷举全部 1680 个可行工件序列（或 CP-SAT）可证明 **最优 makespan = 10**。
- 本目录中所有随机算法示例都固定随机种子；所有脚本都用 `assert` 或打印值自检。

## 学习路线图

| 目录 | 先弄懂的核心问题 | 前置 | 建议时间 |
|---|---|---|---|
| `01_python_basics/` | 用字典描述路线，用函数解码，穷举 1680 个序列验证最优值 | Python 基本语法 | 30–45 分钟 |
| `02_numpy_pandas/` | 把工序变成表格，用 `groupby`/NumPy 算负载、下界与排程表 | 01 | 30–45 分钟 |
| `03_simple_scheduling/` | 串行调度生成（SGS）：优先级序列如何变成含开始/结束时间的排程 | 01、02 | 45–60 分钟 |
| `04_dispatching_rules/` | FCFS / SPT / LPT / EDD / MWKR 五种规则的直觉与代价 | 03 | 45–60 分钟 |
| `05_gantt_chart/` | 用 Plotly 画可缩放的甘特图，并保存 HTML | 02、03 | 30–45 分钟 |
| `06_ortools/` | 用 OR-Tools CP-SAT 写约束模型，并证明 3×3 最优值 10 | 03 | 45–60 分钟 |
| `07_genetic_algorithm/` | 最简 GA：选择、交叉、变异如何搜索工序序列 | 03 | 45–60 分钟 |
| `08_simulated_annealing/` | 最简 SA：邻域、Metropolis 接受准则、降温 | 03 | 45–60 分钟 |
| `09_tabu_search/` | 最简 TS：邻域、禁忌表、特赦准则 | 03 | 45–60 分钟 |
| `10_flexible_job_shop/` | 用主项目接口跑柔性作业车间案例 2，理解多机选择 | 03、04、主项目可导入 | 45–60 分钟 |
| `11_multi_objective/` | 用 NSGA-II 在案例 2 上求 makespan–拖期近似 Pareto 前沿 | 10 | 45–60 分钟 |
| `12_research_experiments/` | 读取公开基准 ft06，用统一实验接口比较 GA 与 SA | 07、08、10 | 45–60 分钟 |

> 第 10–12 节以及部分 Notebook 会 `import smartsched`，所以请在仓库根目录运行，或在已安装主项目依赖的 Python 环境中运行。脚本内部会自动把仓库根目录加入 `sys.path`，无需手动 `PYTHONPATH`。

## 30–60 分钟碎片化学习建议

- **30 分钟（看懂）**：读该节 `README.md` 和脚本开头的“先看什么”，运行脚本，对照打印结果和 `assert`。
- **45 分钟（改一改）**：在脚本里改一个参数（如交货期、加工时间、随机种子），先手算/预测再运行，观察 makespan 如何变化。
- **60 分钟（自己写）**：离开脚本，按 README 中“自己重写哪部分”从空白文件重写核心函数，再用同样的输入比较结果。
- **连续两周的节奏建议**：每次只推进 1 节，周内复习 2–3 次；算法三节（07–09）各花 45 分钟，最后用 Notebook 3 对照主项目实现。
- 碎片时间只看 `README.md` 的“要掌握什么”和 Notebook 的 Markdown 说明；有整块 45 分钟再敲代码。

## 如何运行

在仓库根目录（`SmartSched/`）执行：

```bash
python learning/01_python_basics/01_schedule_tour.py
python learning/02_numpy_pandas/02_pandas_case1.py
python learning/03_simple_scheduling/03_serial_sgs.py
python learning/04_dispatching_rules/04_dispatch_rules.py
python learning/05_gantt_chart/05_plotly_gantt.py
python learning/06_ortools/06_cpsat_3x3.py
python learning/07_genetic_algorithm/07_ga_jssp.py
python learning/08_simulated_annealing/08_sa_jssp.py
python learning/09_tabu_search/09_tabu_jssp.py
python learning/10_flexible_job_shop/10_case2_flexible.py
python learning/11_multi_objective/11_nsga2_case2.py
python learning/12_research_experiments/12_benchmark_compare.py
```

- 每个脚本都只写入自己目录下的 `outputs/`（若该节会生成文件）。
- 第 10–12 节的时间和迭代参数可通过环境变量覆盖，例如：

```bash
LEARNING_TIME_LIMIT=1.0 python learning/12_research_experiments/12_benchmark_compare.py
```

- 运行 Notebook（若环境装了 Jupyter）：

```bash
jupyter notebook learning/notebooks/
# 或只执行一个
jupyter nbconvert --to notebook --execute learning/notebooks/01_3x3_scheduling_basics.ipynb --output /tmp/01.out.ipynb
```

- 依赖：`numpy`、`pandas`、`plotly`、`ortools`（第 06 节及主项目）、`jupyter/nbformat`（仅运行 Notebook 时需要）。不需要安装额外的大型依赖。

## 如何验证自己掌握了

每一节 README 都有“如何验证掌握”；从整体上，能完成下面这些就算过关：

1. 能解释为什么案例 1 的 makespan 下界是 9，但最优值是 10（用 01 的穷举或 06 的 CP-SAT 证明）。
2. 不看脚本，能写出一个把工件序列解码为开始/结束时间的函数，并检查工序先后与设备不重叠。
3. 能说出 FCFS、SPT、LPT、EDD、MWKR 各自忽略或看重什么，以及为什么本案例中 MWKR 虽达到最优 10，规则方法仍没有最优性证明。
4. 能读懂一个 CP-SAT 小模型里的区间变量、`AddNoOverlap` 和 `Minimize`。
5. 能讲清 GA/SA/TS 的“搜索什么、怎么探索、怎么保留好解”的区别，并知道启发式结果不保证最优。
6. 能运行案例 2 的柔性调度和 NSGA-II 前沿，且能读懂一条前沿解的两个目标值。
7. 能复现公开基准 ft06 的对比实验，知道 `known optimum = 55` 与启发式结果之间的差距不是 bug。

## 目录与输出一览

| 目录 | 主文件 | 会保存的输出 |
|---|---|---|
| `01_python_basics/` | `01_schedule_tour.py` | 仅打印 |
| `02_numpy_pandas/` | `02_pandas_case1.py` | `outputs/case1_operations.csv`、`outputs/case1_schedule.csv` |
| `03_simple_scheduling/` | `03_serial_sgs.py` | 仅打印 |
| `04_dispatching_rules/` | `04_dispatch_rules.py` | 仅打印 |
| `05_gantt_chart/` | `05_plotly_gantt.py` | `outputs/case1_gantt.html`、`outputs/case1_schedule.csv` |
| `06_ortools/` | `06_cpsat_3x3.py` | 仅打印 |
| `07_genetic_algorithm/` | `07_ga_jssp.py` | 仅打印 |
| `08_simulated_annealing/` | `08_sa_jssp.py` | 仅打印 |
| `09_tabu_search/` | `09_tabu_jssp.py` | 仅打印 |
| `10_flexible_job_shop/` | `10_case2_flexible.py` | `outputs/case2_ga_schedule.csv` |
| `11_multi_objective/` | `11_nsga2_case2.py` | `outputs/case2_pareto_front.csv` |
| `12_research_experiments/` | `12_benchmark_compare.py` | `outputs/ft06_comparison.csv`、`outputs/ft06_summary.csv` |
| `notebooks/` | 5 个 `.ipynb` | 已附带真实执行输出与图 |

Notebook 列表：

1. `01_3x3_scheduling_basics.ipynb`：独立实现解码并穷举 1680 个序列。
2. `02_dispatching_rules_compare.ipynb`：五种规则对比 + Plotly 柱状图。
3. `03_metaheuristics_case1.ipynb`：调用主项目 GA/SA/TS，画结果对比与收敛曲线。
4. `04_ortools_cpsat_case1.ipynb`：用 OR-Tools 独立建模并证明最优 10。
5. `05_flexible_nsga2_case2.ipynb`：案例 2 柔性调度 + NSGA-II Pareto 前沿散点图。
