# Notebooks

这里提供 5 个可直接运行的 Jupyter Notebook。它们与各节的独立脚本内容对应，但更强调“看图/对比”。

仓库中的这 5 个 notebook 已经用 `nbclient` 在本地实际执行并通过 `nbformat` 校验；输出已保留在文件内。重新执行时数值可能随随机种子/预算变化。

| 文件 | 内容 | 是否依赖主项目 |
|---|---|---|
| `01_3x3_scheduling_basics.ipynb` | 案例 1 解码、穷举 1680 个序列、排程表 | 否 |
| `02_dispatching_rules_compare.ipynb` | 五种调度规则对比 + Plotly 柱状图 | 否 |
| `03_metaheuristics_case1.ipynb` | GA/SA/TS 结果对比 + 收敛曲线 | 是（需要 `smartsched` 可导入） |
| `04_ortools_cpsat_case1.ipynb` | OR-Tools CP-SAT 独立建模并证明最优 10 | 否（需要 `ortools`） |
| `05_flexible_nsga2_case2.ipynb` | 案例 2 柔性调度 + NSGA-II Pareto 前沿散点图 | 是 |

## 运行方式

在仓库根目录执行：

```bash
jupyter notebook learning/notebooks/
# 或者只执行某一个（输出到 /tmp，不覆盖原文件）
jupyter nbconvert --to notebook --execute learning/notebooks/01_3x3_scheduling_basics.ipynb --output /tmp/01.out.ipynb
```

如果环境没有安装 Jupyter，可以只运行对应目录下的 `.py` 脚本；脚本会打印同样的关键结果，部分脚本还会生成 CSV/HTML。

## 结构与代码检查

Notebook 使用标准 nbformat 4.4 结构（`cell_type`、`metadata`、`source`、`outputs`）。可以用下面命令检查 JSON 结构：

```bash
python - <<'PY'
import glob
import nbformat

for path in sorted(glob.glob('learning/notebooks/*.ipynb')):
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    print('OK', path, len(notebook.cells), 'cells')
PY
```

Notebook 03 和 05 会从当前目录向上寻找 `smartsched/`，所以请从仓库内启动 Jupyter；如果报找不到包，先确认 `ls smartsched` 能列出主包。
