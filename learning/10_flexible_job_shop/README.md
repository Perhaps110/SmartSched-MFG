# 10 · 柔性作业车间：用主项目接口跑案例 2

**先看什么**  
先看 `10_case2_flexible.py` 中 `case2_instance()` 的打印信息（8 个订单、4 台设备、含换型族/释放时间/维修窗口），再看对 `MWKR` 规则和短预算 GA 的调用，最后看 `validate_schedule()`。

**要掌握什么**

- 柔性作业车间（FJSP）与 3×3 的区别：同一道工序可以选多台设备，且可能有顺序相关换型、释放时间、设备不可用。
- 主项目的统一接口：`create_algorithm(name).solve(instance, objective=..., time_limit=..., seed=..., **参数)`。
- 结果对象包含 `schedule`、`metrics`、`status`、`solver_metadata`；规则算法与元启发式使用同一个 Feasibility 验证器。
- `validate_schedule` 独立检查后，才能相信算法输出；`feasible` 不代表最优。
- 参数中的 `population_size/generations` 与 `time_limit` 共同限制运行时间；示例默认 1 秒，可用 `LEARNING_TIME_LIMIT` 调整。

**自己重写哪部分**  
把 `MWKR` 换成 `SPT`、`EDD` 对比；或者自己从 `case2_instance()` 中挑一个多机工序，把 GA 的机器基因改成一个固定选择，观察 makespan 变化。

**如何验证掌握**

- 运行后两个结果都通过 `validate_schedule`，工序数等于 `instance.num_operations`。
- 能解释为什么 GA 的 makespan 不会比初始的 MWKR 规则差（GA 初始种群包含五条规则的结果）。
- 能读懂 `outputs/case2_ga_schedule.csv` 的每一列。

**如何运行**

```bash
python learning/10_flexible_job_shop/10_case2_flexible.py

# 需要更快或给更多时间时
LEARNING_TIME_LIMIT=0.5 python learning/10_flexible_job_shop/10_case2_flexible.py
```
