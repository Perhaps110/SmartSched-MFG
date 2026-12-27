# 调度结果与性能复核

本次对照使用 [36e755d](https://github.com/Perhaps110/SmartSched-MFG/commit/36e755d05e292d495e776704ee8c53f8070be473) 和本地优化版。Windows 11、Python 3.12.7、OR-Tools 9.15.6755，依赖来自同一份 `uv.lock`。

**原版 128 项测试通过。优化版 176 项测试通过，Ruff 检查通过。** 按项目原有范围排除 Web 和 CLI 入口后，核心包语句覆盖率为 93%，独立验证器为 99%。见[本次覆盖率](../reports/optimization/coverage-windows.txt)。项目的 5 项 Streamlit AppTest 均执行成功。测试运行时有两条模块导入阶段的弃用警告，涉及布尔值的按位取反。

## 哪些数据会影响排程

- **导入整数。** 三种输入格式都会拒绝带小数部分的工时和布尔型时间。工时 `3.0` 可按整数读取，`3.9` 会报错。若原表以分钟记录小数，可先把工时、交期、释放和停机时刻统一换成整数秒。CSV 同一工件或同一工序的多行属性需一致。JSON 换型时间建议使用 `[{"from":"A","to":"B","duration":2}]`。详见[输入回归测试](../tests/test_import_integrity.py)。
- **维修后续做。** 如果实例声明了 `resume_groups`，校验器会核对同工件、连续工序、原设备，以及相邻的维修窗口结束后是否立即恢复。详见[续做测试](../tests/test_resume_validation.py)。
- **参数重放。** 对 GA 保存停滞阈值，对 SA 保留自动试温标记，对 Hybrid 保存末段禁忌搜索迭代上限和禁忌长度。在同一实例上沿用原始种子和固定评价预算，并把保存的目标字符串转回 `Objective`，具体做法见[重放测试](../tests/test_parameter_replay.py)。
- **实验结果。** 同时核对运行组合、目标、预算、验证状态和 CSV 中的七项指标。即使排程本身可行，未用满规定评价次数的实验也按失败处理。见[边界与归档测试](../tests/test_scheduling_integrity.py)。

## 结果是否一致

| 范围 | 验证动作 | 结果 |
|---|---|---|
| 3 个案例和 15 个公开基准 | 每例 10 组编码，分别采用主动插空和末尾追加。逐工序比对两种解码器，独立校验指标，再对照两版结果 | 360 份排程、指标和换型间隔摘要一致 |
| 5 份包含完整记录的历史归档 | 验证摘要、原始记录与排程，重建统计表 | 678 次通过 |
| 480 次固定预算实验和 90 次 SA 消融实验 | 用原始配置重新运行，比对完整工序记录、目标、种子、状态及评价次数 | 570 次均一致 |
| 108 次限时历史实验 | 复核原始记录的可行性与统计 | 未按墙钟时间重跑，机器负载会影响搜索次数 |
| `configs/experiment_smoke.json` | 3 组数据、7 种算法、3 个种子，重新运行并复核新归档 | 63 次通过，0 次失败 |
| CP-SAT | 对照 FT06、MK01 的最优值和下界 | 分别为 55、40，求解器证明最优 |

[归档核验记录](../reports/optimization/archive-checks.json)保留了各组计数。固定评价次数的结论以本次环境和实例为限。历史性能数据沿用原记录。

## 相同工作量的本机计时

每个项目先预热，再测量 7 轮。表中为各轮单次耗时的中位数。加速比为原版中位数除以优化版中位数，不能将单个环节的加速比套用到整个工作台。

| 测量对象 | 原版 / ms | 优化版 / ms | 加速比 |
|---|---:|---:|---:|
| TA01JS 快速评价 30 组编码 | 10.27 | 3.91 | 2.63× |
| TA01JS 完整解码 30 组编码 | 33.53 | 16.07 | 2.09× |
| 案例 2，NSGA-II 固定种群 50、12 代、种子 7 | 200.83 | 43.01 | 4.67× |
| 1,000 道工序的指标计算 | 152.40 | 1.14 | 133.74× |
| 同一批工序的可行性与指标审计 | 75.54 | 3.34 | 22.62× |

最后两项使用单机、1,000 个单工序订单、交替换型的合成算例。原先每道工序都会重建全量工序索引，优化后每次计算只构建一次。主动插空用二分查找跳过放不下的空档，保留刚好能接上的边界。NSGA-II 对两个最小化目标的每对个体只比较一次，保留相同目标值的个体。原始数据见[原版](../reports/optimization/original.json)、[优化版](../reports/optimization/optimized.json)和[逐轮 CSV](../reports/optimization/timings.csv)。

## 复核方法

在项目根目录使用已安装开发依赖的环境执行以下命令。对照原版时，在原版根目录调用同一份 `benchmark_pipeline.py` 的完整路径。计时脚本只从当前工作目录读取项目代码，在终端输出 JSON。

```bash
python -m ruff check smartsched tests examples scripts app.py
python -m pytest -q --cov=smartsched --cov-report=term-missing --tb=short
python scripts/benchmark_pipeline.py
python scripts/check_archives.py
python -m smartsched experiment --config configs/experiment_smoke.json --output reports/experiments
```

本次没有启动桌面浏览器、运行其他 Python 版本或验证跨平台安装。以下记录来自此前的 Linux 版本，保留其原始环境和测试范围。

---

## 0.2.0 历史验证记录

Linux x86-64，Python 3.12.14。本地 128 项测试通过，Ruff 通过。[覆盖率原始输出](../reports/coverage.txt)包含未覆盖行。排除 Web 层和 CLI 入口后的核心包语句覆盖率为 92%，独立验证器 99%，动态调度 93%，GA 93%，SA 99%，CP-SAT 95%。沿用项目原配置，覆盖率排除 Web、CLI 和入口。覆盖率只能说明执行范围。

```bash
python -m ruff check smartsched tests examples app.py
python -m pytest -q --cov=smartsched --cov-report=term-missing --tb=short
python -m smartsched solve --instance ft06 --algorithm CP-SAT --time-limit 5 --seed 0
```

| 风险 | 可复核证据 |
|---|---|
| 可行性及指标错误 | [验证器测试](../tests/test_validator.py)和[独立指标审计](../tests/test_metrics_audit.py)核对设备、顺序、时长、停机、换型、工单与设备字典、非有限数。验证器按排程独立计算，不调用求解器打分。 |
| 小算例误判 | [算法测试](../tests/test_algorithms.py)对照穷举与 CP-SAT。3×3 的 1680 个工件标签序列最优为 10。FT06 为 55，MK01 为 40，案例 2 为 46。 |
| 误报最优 | [回归测试](../tests/test_regressions.py)覆盖原始 OPTIMAL 但目标 67、下界 47 的情形，并调用真实的 FT06 求解。核对导出文件只能检查声明自洽，无法仅凭文件证明全局最优。 |
| 动态故障 | 在加工、维修、再次加工三阶段触发事件，核对历史前缀、原机、累计时长与换型。验证逾期积压任务仍可重排。 |
| 搜索与实验 | 检查 Hybrid 历史没有提前使用未来的最优值，停机阻断关键块，未验证的运行不计入汇总，文件改动会触发摘要错误。新归档 678 次均独立复核，[详见报告](experiments_report.md)。 |
| 界面 | [AppTest](../tests/test_web.py)覆盖页面导航、数据编辑、动态求解和无交期实例切换。Chromium 在 1536×1000 下遍历 11 页并实际运行 CP-SAT、重排和对比实验，见[截图](../screenshots/)。 |

12 个学习脚本和 5 本 Notebook 已在 Linux 执行。未在真实 Windows、macOS 或生产设备上验证。大实例搜索超时、极端数值及额外工业约束仍需针对性测试。
