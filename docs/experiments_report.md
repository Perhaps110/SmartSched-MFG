# SmartSched MFG 实验报告 · 0.2.0

实验核心提交 `c7e068a`。Linux x86-64，Xeon Platinum 8573C，容器限额 2 CPU、8 GiB，Python 3.12.14，OR-Tools 9.15.6755。运行时间受负载影响。各目录保留 UTC 时间、软硬件版本、源码摘要、实例摘要、参数、CSV 汇总与逐次排程。校验和用于发现意外改动，不提供数字签名。

## 一、固定评价预算

目标为最小化最大完工时间。4 个实例 × 4 个算法 × 30 个种子，共 480 次。种子 0 到 29。每次 300 次候选目标评价，关闭评价缓存，重复候选也计数。包括初始化、SA 试温、混合算法局部搜索。构造邻域、分析关键路径、验证与输出不折算为候选评价。30 秒为安全上限。全部达到预算，验证通过 480 次。TS 搜索过程确定，相同结果的 30 次记录仅作重复核对。下表为均值。

| 算法 | case1 | case2 | FT06 | MK01 |
|---|---:|---:|---:|---:|
| GA | 10.00 | 48.00 | 56.50 | 47.63 |
| SA | 10.00 | 49.77 | 55.83 | 44.80 |
| TS | 10.00 | 48.00 | 55.00 | 49.00 |
| Hybrid GA+TS | 10.00 | 48.63 | 56.53 | 47.63 |

[配置](../configs/experiment_30seeds.json) · [原始记录](../reports/experiments/fixed-evaluations-20261216-084009-343523/runs.csv) · [均值、极值、样本标准差、时间与偏差](../reports/experiments/fixed-evaluations-20261216-084009-343523/summary.csv) · [配对统计](../reports/paired.csv)

同一实例内按种子配对，Friedman 比较四列，六组双侧 Wilcoxon 检验剔除零差值，再按实例做 Holm 校正。全相同列间比较约定 p=1，效应为 0。秩二列相关以 A 减 B 为方向，正数意味着 A 的数值偏大。95% 区间按配对差值重抽 5000 次计算均值分位数，种子 0，区间未做多重校正。异构算法使用相同种子并不保证经历相同随机扰动。检验为实例内探索，不能把种子当成不同车间。

MK01 上 GA 减 SA 的均值为 2.83，区间 [1.83, 3.80]，秩二列相关约 0.852，校正 p 约 0.00038。混合算法与 GA 均值相同，离散程度不同。FT06 上 TS 达到 55，MK01 上为 49。不能从单个实例推出算法普遍优劣。

## 二、共同时间上限

共 108 次，9 个算法、4 个实例、种子 0/1/2。时间上限 3 秒，允许先达到内部迭代上限。规则为一次性构造。建模、最后一次解码和验算可能使实际运行时间超出搜索时限。FT06 与 MK01 缺少交期，为使用相同算法集合，四个实例均未纳入 EDD。下表为三次中的最好值，全部通过验证。

| 算法 | case1 | case2 | FT06 | MK01 |
|---|---:|---:|---:|---:|
| FCFS | 11 | 62 | 71 | 83 |
| SPT | 11 | 74 | 83 | 87 |
| LPT | 11 | 58 | 79 | 75 |
| MWKR | 10 | 61 | 67 | 73 |
| CP-SAT | 10 | 46 | 55 | 40 |
| GA | 10 | 47 | 55 | 42 |
| SA | 10 | 47 | 55 | 42 |
| TS | 10 | 47 | 55 | 44 |
| Hybrid GA+TS | 10 | 46 | 55 | 42 |

本批 CP-SAT 12 次均返回上下界闭合的最优解。若仅达到容差，平台按可行解报告。以参考值为分母的相对偏差和以当前解为分母的求解器 gap 分开记录。没有外部参考时只与本批最好可行解比较。

[配置](../configs/experiment_report.json) · [逐次记录](../reports/experiments/benchmark-report-20261216-084041-871710/runs.csv) · [完整汇总](../reports/experiments/benchmark-report-20261216-084041-871710/summary.csv) · [环境](../reports/experiments/benchmark-report-20261216-084041-871710/metadata.json)

## 三、SA 消融与敏感性

在 MK01 上固定评价数、迭代上限及种子，只改变尝试关键邻域的概率。沿用第一组 0.65 的 30 次数据，另跑 90 次，验证全部通过。该参数也影响试温，不能将效果单独归因于退火主循环。无合适关键邻居时仍可能使用普通扰动。

| 尝试概率 | 平均工期 | 样本标准差 | 最好 | 最差 |
|---:|---:|---:|---:|---:|
| 0 | 53.83 | 4.51 | 45 | 63 |
| 0.35 | 46.83 | 2.36 | 42 | 51 |
| 0.65 | 44.80 | 2.33 | 42 | 50 |
| 1 | 44.07 | 1.70 | 42 | 47 |

[配对差值与检验](../reports/sensitivity.csv)。0.65 减 1 的均值差为 0.73，区间 [−0.10, 1.57]，校正 p 约 0.058。当前证据不足以决定更换默认参数。后续应预先划分调参与测试实例，再在独立实例组复验。

## 复现与离线复核

```bash
uv sync --locked --extra dev
uv run --locked python -m smartsched experiment --config configs/experiment_report.json --output scratch
uv run --locked python -m smartsched experiment --config configs/experiment_30seeds.json --output scratch
uv run --locked python examples/04_research_audit.py reports/experiments/fixed-evaluations-20261216-084009-343523
```

最后一条命令复核固定预算归档，在 scratch/research 重做消融和统计。以下代码直接核对仓库的五份新归档，不用重新求解。

```python
from pathlib import Path
from smartsched.experiments import verify_archive

for folder in sorted(Path("reports/experiments").glob("*")):
    if (folder / "records.jsonl.gz").is_file():
        print(folder.name, verify_archive(folder))
```

[归档目录](../reports/experiments/) 中 20261215 的 120 行是早期版本记录，缺少逐条排程，且解码方式与交期处理已经变化。保留用于追溯，未纳入本报告。统计与实验流程见[第 15 章](15_算法对比与实验设计.md)。
