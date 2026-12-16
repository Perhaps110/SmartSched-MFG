# Contributing to SmartSched

感谢你考虑参与。这个项目同时服务算法学习、工程实践和后续研究，因此请把“正确、可复现、可解释”放在“功能数量”之前。

## 开始之前

1. 阅读 [README_CN.md](README_CN.md)、[ARCHITECTURE.md](ARCHITECTURE.md) 和 [PROGRESS.md](docs/project/PROGRESS.md)。
2. 确认你的改动是否涉及数据许可、算法建模假设或 UI 能力声明。
3. 如果新增算法，先说明它支持哪些硬约束；不支持时要有明确错误，不得静默忽略。

## 开发流程

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check smartsched tests examples app.py
```

建议提交前运行：

```bash
python -m pytest -q --cov=smartsched --cov-report=term-missing
python -m smartsched list-cases
python -m smartsched solve --instance case1 --algorithm CP-SAT --time-limit 5
```

## 代码约定

- Python 3.10+，所有公共函数尽量有类型注解和 Docstring。
- 不要把 Streamlit、Plotly 或 UI 状态导入核心算法模块；核心包要能脱离 UI 使用。
- 算法必须继承/实现统一接口，显式声明 `capabilities`，并返回带有指标和状态的 `SolveResult`。
- 新算法必须经过独立验证器，不接受“看起来可行”的输出。
- 算法求解器不能读取测试答案、硬编码基准最优值或用固定随机结果代替搜索。
- 读取外部文件时使用 `smartsched.dataio` 的异常处理，不要在核心层吞掉错误。
- 配置与实验种子要可记录；随机算法需支持固定 seed。

## 新增算法的检查清单

- [ ] 在 `smartsched/scheduling/` 增加实现并通过 `BaseScheduler` 接口；
- [ ] 声明 `capabilities`（`Constraint` 集合）；
- [ ] 记录状态、运行时间、目标值、收敛轨迹和参数；
- [ ] 在 `registry.py` 注册；
- [ ] 在 `web/views/params.py` 增加参数说明（如果允许网页运行）；
- [ ] 增加 `tests/`，覆盖可行性、固定种子、边界和与其他算法的交叉验证；
- [ ] 更新支持矩阵、算法文档和 CHANGELOG；
- [ ] 检查已有测试没有变慢到不可接受，且没有通过删除测试来“修复”问题。

## 测试与覆盖率

测试是正确性的组成部分：

- 不要为了通过测试而降低断言标准；
- 新增失败测试先查原因，不要直接删除；
- 算法正确性优先于界面美观；
- 覆盖率报告反映真实运行结果。

## 数据与许可证

- 项目代码使用 MIT；
- 公开基准数据按各自许可证分发（当前 ScheduleOpt 数据为 CC-BY-SA-4.0），不要重新标注为 MIT；
- 不要提交受限制的数据、私有生产数据、截图或第三方代码；
- 新增数据集需在 `datasets/` 中记录来源 URL、作者/机构、年份、许可和已知最优值，并区分 `known_optimum` / `best_known`。

## 文档

- 教学文档位于 `docs/`；
- 独立示例位于 `learning/`；
- 算法说明中的公式、变量含义和指标口径必须与代码一致；
- 数学公式使用 LaTeX，流程图可以使用 Mermaid；
- 未实现的研究方向标注为“计划/理论”，不能写成已完成。

## AI-assisted contributions / AI 辅助贡献

允许使用 AI 辅助贡献。使用 AI 的提交者必须在提交说明或 PR 描述中披露所用工具，并对提交内容的正确性、可复现性和许可证合规性负责。不得提交未经验证的 AI 输出。

## 提交与 PR

- 一个 PR 尽量只解决一个主题；
- 写清改动目的、影响的算法/页面、测试方法和已知限制；
- 不在 issue/PR 中粘贴密钥、真实个人数据或未脱敏诊断；
- 如果改动实验数据或性能结论，请提交原始 CSV、配置和运行环境。

## 行为

参与即表示同意遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。
