# 验证报告

> 记录时间：2026-12-15。以下数字来自当前工作副本的实际运行，不是从其他项目或论文抄录。运行环境是 Android 16 上的 Ubuntu 24.04 proot（aarch64、8 核）、Python 3.12.15。

## 1. 运行命令

```bash
cd /root/workspace/SmartSched
python3 -m pytest --cov=smartsched --cov-report=term-missing \
  --cov-report=xml:reports/coverage.xml
```

输出保存在 `reports/coverage.txt` 和 `reports/coverage.xml`。

## 2. 测试结果

```text
82 passed in 24.54s
```

全部测试通过，没有通过删除断言或跳过失败测试来“修复”。

`python -m ruff check smartsched tests examples app.py` 同时通过（配置规则为 `E4`、`E7`、`E9`、`F`、`I`）。

测试目录按功能划分：

| 文件 | 覆盖主题 |
|---|---|
| `tests/test_models.py` | 数据类、非法参数、设备/工序/作业约束 |
| `tests/test_metrics.py` | 手算指标、WIP、利用率时间桶、目标/指标一致性 |
| `tests/test_validator.py` | 缺工序、重复、先后、设备冲突、非法设备、停机、换型、冻结 |
| `tests/test_encoding.py` | 五种调度规则、编码/解码、固定随机编码、机器可用性 |
| `tests/test_algorithms.py` | 规则、CP-SAT、GA、SA、TS、Hybrid、NSGA-II、固定种子、已知最优 |
| `tests/test_dynamic.py` | 冻结、紧急插单、故障顺延、设备起始可用时间 |
| `tests/test_dataio.py` | JSON/CSV/Excel 往返、基准、文本格式 |
| `tests/test_experiments.py` | 实验聚合、参考类型、保存、错误组 |
| `tests/test_generator_cli.py` | 随机实例可复现、CLI 求解/校验/实验/Pareto |
| `tests/test_visualization.py` | 全部 Plotly 图形可序列化、回放帧 |
| `tests/test_web.py` | 全部页面的 Streamlit 渲染、跨页面配置保持、求解和动态按钮 |
| `tests/test_editing.py` | 订单/设备/停机/换型/工艺路线的纯函数编辑、非法字段与界面保存链路 |

## 3. 覆盖率

配置在 `pyproject.toml`：`source = ["smartsched"]`，排除 `smartsched/web/*`、`smartsched/cli.py`、`smartsched/__main__.py`（它们由专门测试与浏览器检查覆盖，但不纳入这条核心覆盖率统计）。

**核心包总覆盖率：91%**（2969 statements，256 missed）。

与算法正确性最相关的模块：

| 模块 | 语句数 | 覆盖率 |
|---|---:|---:|
| `scheduling/cpsat.py` | 206 | 95% |
| `scheduling/ga.py` | 132 | 95% |
| `scheduling/sa.py` | 81 | 91% |
| `scheduling/ts.py` | 106 | 91% |
| `scheduling/hybrid.py` | 42 | 95% |
| `scheduling/nsga2.py` | 198 | 96% |
| `scheduling/encoding.py` | 144 | 92% |
| `validator.py` | 144 | 97% |
| `metrics.py` | 183 | 93% |
| `dynamic.py` | 144 | 94% |
| `experiments.py` | 185 | 85% |
| `benchmark.py` | 181 | 83% |
| `dataio.py` | 208 | 84% |
| `editing.py` | 195 | 91% |

“覆盖率 91%”不等于“所有路径都测过”，也不等于“算法在任意实例上都正确”。未覆盖的部分主要是输入校验错误、文件解析异常分支和某些不常走的边界状态。核心算法与验证模块达到或超过 90% 是当前快照的结果，不应被写成永久保证。

## 4. 独立验证器的检查项

`smartsched/validator.py` 不调用调度解码器、规则、CP-SAT 或启发式搜索，只接收 `Instance` 和 `Schedule`。它检查：

1. 工序是否遗漏、重复、未知；
2. `job_id` 是否匹配；
3. 加工设备是否合法、是否具备能力；
4. `processing_time` 与工序/设备数据是否一致；
5. 每道工序的 `[start, end)` 是否与加工时间一致；
6. 工件释放时间与相邻工序的先后关系；
7. 同一设备上的重叠；
8. 设备起始可用时间和不可用区间；
9. 初始换型与相邻工序之间的换型最小间隔；
10. 目标值和指标摘要（由 `validate_result()` 重算）。

动态调度另外检查冻结工序的 `(machine, start, end)` 是否保持。`tests/test_validator.py` 为各违规类别提供了反例。

## 5. 正确性交叉验证

### 5.1 穷举

case1 有 9 道工序、3 个工件，每个工件 3 道工序。工件标签排列数为：

$$
\frac{9!}{3!3!3!}=1680.
$$

`brute_force()` 在当前实现中穷举这 1,680 个序列（case1 无柔性），得到最优 makespan 10；CP-SAT 在同一实例上得到 `optimal` 10。测试 `test_cpsat_case1_optimum_matches_brute_force` 对此断言。总完工目标的穷举与 CP-SAT 也一致（28）。

### 5.2 公开基准

- FT06：CP-SAT 返回 `optimal`、makespan 55（ScheduleOpt BKS 55）；
- MK01：CP-SAT 返回 `optimal`、makespan 40（BKS 40）；
- 基准解析后的作业数/设备数/工序数由测试检查。

这些结果证明的是：**在本项目定义的模型和实例上**，CP-SAT 与公开最优值一致；不证明项目支持所有未建模约束。

### 5.3 带换型、停机、柔性的 CP-SAT

`case2` 含 A/B/C 换型、G1 保养窗口、释放时间与多机选择。CP-SAT 测试在 30 秒预算、seed=1 下得到 `optimal`、makespan 46；结果通过独立验证器。该最优值仅对应当前数据与建模口径。

### 5.4 动态调度

测试覆盖：

- 冻结 `start < decision_time` 的已完成/在制工序；
- 合并后重新验证；
- 真正位于在制工序之后的故障窗口顺延（测试在 `t=13` 选中 MC1 上 `[12,15)` 的在制工序，维修窗口移动到 `[15,23)`）；
- 在决策时刻前机器尚未可用时保留原始 `available_from`；
- 插单编号冲突、未知设备等错误输入。

## 6. 界面实际检查

在真实 Chromium 中启动 `streamlit run app.py`，执行了：

- 首页加载与截图；
- 选择 CP-SAT、运行、得到 `optimal` 46、进入结果分析；
- 动态页运行滚动重调度并检查冻结表与回放；
- 检查侧栏、图表、按钮、表格渲染；
- 通过 Streamlit `AppTest` 自动遍历全部页面，并测试跨页面算法配置保持。

项目修复过程中发现并修改了两类真实问题：算法配置因 Streamlit widget key 生命周期而被重置；动态页侧栏显示与页面实际案例不一致。它们被作为实现缺陷修复，并在 `tests/test_web.py` 中覆盖配置保持和关键页面流程。

## 6.1 独立学习示例与 Notebook

- `learning/` 下 12 个脚本已实际运行；其中 01/04 的初始版本存在错误（总加工时间误写为 28、规则平局口径与主项目不一致），已修正并重新运行；
- 5 个 notebook 用 `nbformat` 校验、用 `nbclient` 实际执行，全部通过；输出已写入对应 `.ipynb`；
- 生成的排程 CSV / Gantt HTML 位于各节 `outputs/`（属于生成物，可重新生成）。

`learning/` 的作用是“从几十行开始理解”；它不替代主项目测试，也不作为生产代码。

## 7. 尚未验证或未达到工业级验证的事项

- 没有进行跨机器、跨架构的性能可移植性测试；
- 没有对 1,000+ 工序的大规模实例做系统性时间/内存测试；
- 没有形式化证明 CP-SAT 模型或验证器在所有输入上的正确性；
- 没有静态类型检查工具（如 mypy）作为 CI 门禁；
- 没有动态/多目标算法的公开最优值对照（NSGA-II 是启发式近似，不能声明完整最优前沿）；
- 没有在生产数据、用户权限或并发部署场景下验证；
- 首次远端 CI 已实际运行成功（GitHub Actions run `49552251868`，Python 3.11/3.12），随后每次提交仍应重新检查；这不等于完成大规模或生产验证。

## 8. 可复现记录

- 测试：`reports/coverage.txt`、`reports/coverage.xml`；
- 实验：`reports/experiments/benchmark-report-20261215-203410/`；
- 截图：`screenshots/`；
- 环境：Python 3.12.15、numpy 2.5.5、pandas 3.1.2、ortools 9.15.6755、plotly 7.2.0、streamlit 1.68.0；
- 硬件：aarch64、8 核、Android Ubuntu proot。

这些文件与命令共同构成当前验证证据。若修改算法、约束或实验预算，应重新运行并更新本报告，而不是沿用旧截图或旧数字。
