# 12 · 研究实验：公开基准 ft06 上比较 GA 与 SA

**先看什么**  
先看 `12_benchmark_compare.py` 如何用 `available_benchmarks()` 找到 ft06（manifest 标明 known optimum=55），再用统一的 `run_experiment()` 跑 GA/SA；最后看结果 CSV 和“同种子复跑”检查。

**要掌握什么**

- 公开基准的读取接口 `load_benchmark()` 与 manifest 中的 known optimum。
- 实验框架 `run_experiment()` 统一处理算法创建、种子、时间上限、验证和参考值列。
- 公平比较：相同实例、相同种子、相同时间预算；报告最好值、均值、运行时间、相对偏差。
- 可复现性：固定参数和种子时，同一算法的结果应可重复；若结果不同，先检查是否触发了时间上限或使用了新随机源。
- 时间预算默认 2 秒（每算法/次运行），可通过 `LEARNING_TIME_LIMIT` 调整；实际用时通常远低于上限。

**自己重写哪部分**  
把数据集换成 `la01` 或 `mk01`，把算法换成 `TS`，或在固定种子下重复多次观察方差。注意保持时间预算和实验条件一致。

**如何验证掌握**

- 运行后读到 ft06 的 known optimum=55；两组结果都 `validation_ok=True`、makespan ≥ 55。
- `run_experiment` 的 `runs`/`summary` 被写入 `outputs/ft06_comparison.csv`。
- 用固定种子重复两次，脚本断言 GA、SA 各自两次结果相同；能解释若被时间上限截断，这个断言可能失败以及如何处理（增加预算或减少迭代）。

**如何运行**

```bash
python learning/12_research_experiments/12_benchmark_compare.py

# 可用环境变量调整每次运行的时间上限
LEARNING_TIME_LIMIT=1.0 python learning/12_research_experiments/12_benchmark_compare.py
```
