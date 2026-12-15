# 11 · 多目标：案例 2 的 NSGA-II 小实验

**先看什么**  
先看 `11_nsga2_case2.py` 中的两个目标 `MAKESPAN` 与 `TOTAL_TARDINESS`，再看 `NSGA2Scheduler().solve(...)` 的返回对象 `res.front` 和 `res.front_summary()`。

**要掌握什么**

- 多目标里通常不存在一个“唯一最好”的解，而是一组互不支配的解（Pareto 前沿）。
- 支配（dominance）：两个目标都不差、且至少一个更好。
- NSGA-II 用非支配排序 + 拥挤距离在种群中保留多样化的前沿解。
- 两个目标在这里可能冲突：缩短 makespan 有时需要推迟某些订单，从而增加总拖期。
- Pareto 前沿是启发式近似，不是完整、已证明的前沿。

**自己重写哪部分**  
把目标换成“总完工时间 vs makespan”；或者改变 `population_size/generations/time_limit`，观察前沿点是否移动、变多。

**如何验证掌握**

- 运行后断言前沿非空、每个前沿解都通过 `validate_schedule`、并检查输出 CSV。
- 能解释一行前沿行的两个目标值（`objective_makespan`、`objective_total_tardiness`）。
- 能用“A 支配 B”的定义检查两个前沿解为什么都保留下来。

**如何运行**

```bash
python learning/11_multi_objective/11_nsga2_case2.py
```
