# 06 · OR-Tools：用 CP-SAT 精确求解 3×3

**先看什么**  
先看 `06_cpsat_3x3.py` 里为每道工序创建的 `start/end/IntervalVar`，再看两类约束：工件内 `start >= previous_end`、设备上 `AddNoOverlap`；最后看 `Minimize(makespan)`。

**要掌握什么**

- 约束规划建模三要素：决策变量（每道工序开始时间）、约束（先后关系、设备不重叠）、目标（最小化 makespan）。
- `NewIntervalVar` 与 `AddNoOverlap` 如何表达“同一台设备同一时刻只能加工一道工序”。
- CP-SAT 返回 `OPTIMAL` 时，求解器已经证明了最优性；这与 GA/SA/TS 的 “feasible” 有本质区别。
- 固定 `num_search_workers=1` 和 `random_seed=0` 便于复现。

**自己重写哪部分**  
去掉工件内的先后约束，观察最优值怎样变化（会变成一个平凡问题）；或者加一个 3×3 的柔性版本，让某道工序可在两台设备中选择（需要可选区间）。

**如何验证掌握**

- 运行后脚本断言状态为 `OPTIMAL`，makespan=10。
- 能解释 28 是总加工时间（这里只是 horizon 的取值，不是下界）。
- 能说出为什么此模型不需要显式建立“每台设备上的工序先后变量”：`NoOverlap` 已经处理了重叠。

**如何运行**

```bash
python learning/06_ortools/06_cpsat_3x3.py
```
