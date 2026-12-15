# 算法对比实验报告

> 记录时间：2026-12-15。数据来自真实运行，不是预设结果。完整原始文件位于 `reports/experiments/benchmark-report-20261215-203410/`。

## 1. 实验问题与设计

**问题**：在相同实例、相同目标、相同时间预算和相同独立重复次数下，这些算法的真实表现如何？哪些结果有最优性证明？哪些只是实验内最好可行解？

- 目标：makespan（最小化）；
- 数据集：`case1`、`case2`、`ft06`、`mk01`；
- 算法：FCFS、SPT、LPT、EDD、MWKR、CP-SAT、GA、SA、TS、Hybrid GA+TS；
- 每个运行时间预算：**3.0 秒**；
- seeds：`0, 1, 2`，每个算法/实例 3 次运行；
- 运行总数：4 × 10 × 3 = **120**；
- 全部运行都启用独立验证（包括指标重算）；
- 参数：
  - GA：population_size=40，generations=200；
  - SA：iterations=1500；
  - TS：iterations=100；
  - Hybrid GA+TS：population_size=30，generations=80，ts_iterations=50。

## 2. 环境

| 项目 | 值 |
|---|---|
| 平台 | Android 16 上的 Ubuntu 24.04 proot，aarch64 |
| CPU 核数 | 8 |
| Python | 3.12.15 |
| OR-Tools | 9.15.6755 |
| NumPy / Pandas | 2.5.5 / 3.1.2 |
| Streamlit / Plotly | 1.68.0 / 7.2.0 |
| 总墙钟时间 | 90.36 秒 |
| 失败运行 | 0 |
| 有效运行 | 120 |

实验元数据中的 `git_commit` 为 `null`，因为运行时尚未初始化本地 Git 仓库；这是事实记录，不能事后伪造为某个 commit。代码版本为 `0.1.0`。

## 3. 统计口径

- best：该组 3 次运行的最小目标值；
- worst：最大目标值；
- mean、std：对 3 个值计算；std 为样本标准差（ddof=1）；单次或恒定时为 0；
- mean runtime：算法自己返回的 `runtime_seconds` 均值；
- `reference_type`：
  - `known_optimum`：公开/案例元数据给出的已知最优；
  - `best_found_in_experiment`：实验内最佳可行解；它**不是**外部最优证明；
- relative deviation =（best − reference）/ reference × 100%。

注意：FCFS 等规则以及当前 TS 是确定性算法。它们在不同 seed 下重复运行得到相同数值，`std=0` 只说明确定性，不说明统计独立。

## 4. 结果

### 4.1 case1：3×3 入门实例

已知最优 makespan=10（穷举与 CP-SAT 一致）。

| 算法 | best | worst | mean | std | mean runtime (s) | 参考 | best 相对偏差 |
|---|---:|---:|---:|---:|---:|---|---:|
| FCFS | 20 | 20 | 20 | 0.000 | 0.0003 | known_optimum | 100.00% |
| SPT | 20 | 20 | 20 | 0.000 | 0.0002 | known_optimum | 100.00% |
| LPT | 15 | 15 | 15 | 0.000 | 0.0001 | known_optimum | 50.00% |
| EDD | 23 | 23 | 23 | 0.000 | 0.0001 | known_optimum | 130.00% |
| MWKR | 10 | 10 | 10 | 0.000 | 0.0002 | known_optimum | 0.00% |
| CP-SAT | 10 | 10 | 10 | 0.000 | 0.0035 | known_optimum | 0.00% |
| GA | 10 | 10 | 10 | 0.000 | 0.2860 | known_optimum | 0.00% |
| SA | 10 | 10 | 10 | 0.000 | 0.0243 | known_optimum | 0.00% |
| TS | 10 | 10 | 10 | 0.000 | 0.0201 | known_optimum | 0.00% |
| Hybrid GA+TS | 10 | 10 | 10 | 0.000 | 0.1204 | known_optimum | 0.00% |

结论仅限该小实例：MWKR 与所有元启发式都达到了 10；EDD 在 makespan 目标下表现差，但在拖期目标下可能不同。这个实例不能区分 GA、SA、TS 的好坏。

### 4.2 FT06：公开 JSSP

已知最优 makespan=55（ScheduleOpt BKS；测试中 CP-SAT 验证）。

| 算法 | best | worst | mean | std | mean runtime (s) | 参考 | best 相对偏差 |
|---|---:|---:|---:|---:|---:|---|---:|
| FCFS | 152 | 152 | 152 | 0.000 | 0.0006 | known_optimum | 176.36% |
| SPT | 109 | 109 | 109 | 0.000 | 0.0006 | known_optimum | 98.18% |
| LPT | 129 | 129 | 129 | 0.000 | 0.0006 | known_optimum | 134.55% |
| EDD | 152 | 152 | 152 | 0.000 | 0.0006 | known_optimum | 176.36% |
| MWKR | 74 | 74 | 74 | 0.000 | 0.0006 | known_optimum | 34.55% |
| CP-SAT | 55 | 55 | 55 | 0.000 | 0.0121 | known_optimum | 0.00% |
| GA | 55 | 59 | 56.33 | 2.309 | 2.7330 | known_optimum | 0.00% |
| SA | 55 | 58 | 56.67 | 1.528 | 0.1291 | known_optimum | 0.00% |
| TS | 55 | 55 | 55 | 0.000 | 3.0007 | known_optimum | 0.00% |
| Hybrid GA+TS | 55 | 58 | 56.67 | 1.528 | 3.0014 | known_optimum | 0.00% |

CP-SAT 在毫秒级得到并证明 55；GA/SA/Hybrid 在 3 个种子中至少一次达到 55，但均值高于 55；TS 在本实例上达到 55。规则离最优较远。不能由此推出“TS 在所有 FJSP 上都优于 SA/GA”。

### 4.3 MK01：公开 FJSP

已知最优 makespan=40（ScheduleOpt BKS）。

| 算法 | best | worst | mean | std | mean runtime (s) | 参考 | best 相对偏差 |
|---|---:|---:|---:|---:|---:|---|---:|
| FCFS | 119 | 119 | 119 | 0.000 | 0.0012 | known_optimum | 197.50% |
| SPT | 113 | 113 | 113 | 0.000 | 0.0012 | known_optimum | 182.50% |
| LPT | 106 | 106 | 106 | 0.000 | 0.0012 | known_optimum | 165.00% |
| EDD | 119 | 119 | 119 | 0.000 | 0.0011 | known_optimum | 197.50% |
| MWKR | 73 | 73 | 73 | 0.000 | 0.0013 | known_optimum | 82.50% |
| CP-SAT | 40 | 40 | 40 | 0.000 | 0.1441 | known_optimum | 0.00% |
| GA | 44 | 47 | 45.67 | 1.528 | 3.0218 | known_optimum | 10.00% |
| SA | 50 | 55 | 52.00 | 2.646 | 0.2558 | known_optimum | 25.00% |
| TS | 53 | 53 | 53 | 0.000 | 3.0024 | known_optimum | 32.50% |
| Hybrid GA+TS | 42 | 46 | 43.67 | 2.082 | 3.0027 | known_optimum | 5.00% |

CP-SAT 0.14 秒内得到并证明 40；Hybrid 最好达到 42，GA 44，SA 50，TS 53。说明同一算法在不同实例上的排序可以反转：TS 在 FT06 上很好，在 MK01 上不如 GA/Hybrid。这是研究应跨实例验证的直接例子。

### 4.4 case2：带换型、停机、柔性和释放时间的自主案例

该实例没有内置于 manifest 的外部 BKS；本实验以实验内最佳可行值 46 作为 `best_found_in_experiment` 参考。项目测试在 30 秒预算、seed=1 下用 CP-SAT 证明 46 最优；3 秒实验不等同于该证明。

| 算法 | best | worst | mean | std | mean runtime (s) | 参考 | best 相对偏差 |
|---|---:|---:|---:|---:|---:|---|---:|
| FCFS | 66 | 66 | 66 | 0.000 | 0.0005 | best_found_in_experiment | 43.48% |
| SPT | 82 | 82 | 82 | 0.000 | 0.0005 | best_found_in_experiment | 78.26% |
| LPT | 69 | 69 | 69 | 0.000 | 0.0005 | best_found_in_experiment | 50.00% |
| EDD | 67 | 67 | 67 | 0.000 | 0.0004 | best_found_in_experiment | 45.65% |
| MWKR | 65 | 65 | 65 | 0.000 | 0.0005 | best_found_in_experiment | 41.30% |
| CP-SAT | 46 | 48 | 46.67 | 1.155 | 2.5802 | best_found_in_experiment | 0.00% |
| GA | 50 | 54 | 51.33 | 2.309 | 2.6258 | best_found_in_experiment | 8.70% |
| SA | 48 | 55 | 52.33 | 3.786 | 0.0946 | best_found_in_experiment | 4.35% |
| TS | 47 | 47 | 47 | 0.000 | 3.0009 | best_found_in_experiment | 2.17% |
| Hybrid GA+TS | 46 | 50 | 47.67 | 2.082 | 3.0018 | best_found_in_experiment | 0.00% |

CP-SAT 在 seed 0/1 下 2–3 秒内返回 `optimal` 46，在 seed 2 下 3 秒内只返回 `feasible` 48；这与“时间预算决定能否证明最优”一致。3 秒预算下 CP-SAT 的均值 46.67、std 1.155 也说明不能只用 CP-SAT 的最好值代表每次运行。

## 5. 直接结论

1. 这个项目中的调度规则在 JSSP/FJSP 上明显弱于元启发式与 CP-SAT；规则的价值是构造快、可解释、无随机性。
2. CP-SAT 在小中规模上有很强表现，但有时间预算时可以只给可行解；必须同时报告 `status` 和 `proven_optimal`。
3. GA/SA/TS/Hybrid 的质量依赖实例和预算；不存在从这四个实例就能推出的“永远更强”的算法。
4. 均值、标准差、最差值、相对偏差必须一起看；只看 best 或只看一张柱状图会产生误判。
5. 对 case1 这样的小实例，多个算法都能得到 10，说明它适合教学，不适合区分高级算法。

## 6. 统计与实验限制

- 每个算法/实例只有 3 个种子；没有做显著性检验，不能声称差异显著；
- 只有一台机器/一个软件环境；不同 CPU/负载下运行时间和 CP-SAT 的证明速度可能变化；
- 规则和 TS 是确定性的；“3 个种子”不产生 3 个独立随机样本；
- case2 的参考值是实验内最佳可行解；虽然项目测试在更长预算下证明 46 最优，这张表本身只按 `best_found_in_experiment` 记录；
- 本实验只比较 makespan，没有比较拖期、能耗和多目标；
- 实验没有使用独立 GPU、数据库或生产级并发。

## 7. 原始文件

- `reports/experiments/benchmark-report-20261215-203410/runs.csv`：120 行原始运行记录；
- `summary.csv`：按数据集/算法聚合；
- `metadata.json`：环境、时间预算、seed、参数、失败数；
- `config.json`：实验配置；
- `reports/experiment_run.log`：CLI 运行日志；
- `configs/experiment_report.json`：可重新运行的配置。

复现：

```bash
cd SmartSched
python -m smartsched --log-level INFO experiment \
  --config configs/experiment_report.json \
  --output reports/experiments
```

运行结果会因硬件、负载、依赖版本和随机路径而不同；请重新记录环境，不要拿旧 CSV 冒充新环境的结果。
