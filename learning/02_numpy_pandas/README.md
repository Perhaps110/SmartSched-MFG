# 02 · NumPy / Pandas：把调度数据变成表格

**先看什么**  
先看 `02_pandas_case1.py` 里如何把 `JOBS` 展开成一行一道工序的 DataFrame，再看 `groupby` 统计设备负载和工件总工时，最后看用已知最优序列生成排程表。

**要掌握什么**

- 一行一道工序的“长表”结构，以及 `groupby(...).sum()`、透视表的基本用法。
- `np.array` 做总量、下界、最大值的计算。
- 把排程结果（job、op、machine、start、end）保存成 CSV，便于后续画图或分析。
- 如何从 `max(设备总负载, 最长工件工时)` 得到 makespan 下界。

**自己重写哪部分**  
试着自己从零构造工序表；再换一个已知序列（例如 `4` 开头的某个排列）重新解码，检查设备是否重叠、工件工序是否先后有序。

**如何验证掌握**

- 运行后断言：设备负载 `{'M1': 8, 'M2': 7, 'M3': 9}`，下界 9，给定最优序列 makespan 10。
- `outputs/case1_operations.csv` 有 9 行工序，`outputs/case1_schedule.csv` 有 9 行排程。
- 能读出每个工件的完工时间（J1=9、J2=10、J3=9）。

**如何运行**

```bash
python learning/02_numpy_pandas/02_pandas_case1.py
```
