# 05 · 用 Plotly 画可缩放甘特图

**先看什么**  
先看 `05_plotly_gantt.py` 里的排程表，再看 `go.Figure` / `go.Bar`：`base=start`、`x=duration`、`y=machine` 的横条图如何拼出甘特图；最后看 `write_html`。

**要掌握什么**

- 横条甘特图的最小要素：设备为 y 轴、开始时间为 `base`、加工时长为 `x`、颜色区分工件。
- 用 `barmode='overlay'` 让不同工件叠放到同一设备行。
- Plotly 默认支持缩放/平移；本示例还打开了 `rangeslider`。
- 把可交互图表保存为自包含 HTML（`include_plotlyjs=True`）。

**自己重写哪部分**  
换成一个不同的优先级序列重新跑；改颜色和 hover 文本；把 `rangeslider` 或横轴范围调成最清晰的状态。

**如何验证掌握**

- 运行后 `outputs/case1_gantt.html` 存在且非空。
- 用浏览器打开 HTML，能缩放、拖动，hover 能看到工件/工序/起止时间。
- 断言给定序列 makespan=10；图上 J1 最后一道工序在 9 结束、J2 最后一道工序在 10 结束。

**如何运行**

```bash
python learning/05_gantt_chart/05_plotly_gantt.py
```
