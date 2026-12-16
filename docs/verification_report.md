# 0.2.0 正确性与验证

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
