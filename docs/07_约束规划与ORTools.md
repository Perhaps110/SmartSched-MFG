# 07 约束规划与 OR-Tools CP-SAT

> **本文对应代码**：[`smartsched/scheduling/cpsat.py`](../smartsched/scheduling/cpsat.py)、[`smartsched/scheduling/encoding.py`](../smartsched/scheduling/encoding.py)、[`smartsched/models.py`](../smartsched/models.py)、[`smartsched/metrics.py`](../smartsched/metrics.py)、[`smartsched/validator.py`](../smartsched/validator.py)、[`smartsched/cases.py`](../smartsched/cases.py)、[`tests/test_algorithms.py`](../tests/test_algorithms.py)。  
> **求解器**：Google OR-Tools 的 CP-SAT（Constraint Programming + SAT 混合求解器）。  
> **时间口径**：所有加工时间、释放时间、交期、换型时间、停机窗口都用非负整数表示，区间为左闭右开 `[start, end)`。  
> **换型口径**：换型是同一设备上相邻工序之间的**最小间隔**，不是单独占用设备的加工任务。`decode`、`validator` 和 CP-SAT 模型三者使用同一口径。

---

## 1. 为什么需要 CP-SAT

传统调度规则（06 文档）和元启发式（08 文档）都能很快给出可行解，但它们：

- 不证明最优性；
- 难以保证在大规模组合空间中不遗漏关键排程；
- 在不同随机种子和参数下结果可能波动；
- 对“柔性设备 + 换型 + 停机 + 释放时间 + 交期”的组合约束，规则往往只能采用简化解释。

CP-SAT 适合回答两个问题：

1. **可行性**：给定这些硬约束，是否存在可行排程？
2. **最优性**：在给定时间限制内，能否找到并**证明**目标值最优（或证明可行解与下界之间的差距）？

它的建模方式也很透明：把“开始/结束时间、每道工序选哪台设备、同一设备上的先后顺序”直接写成整数变量和约束，把目标写成线性表达式。这样：

- 目标函数和约束的对应关系可以逐条对照检查；
- 求解结果可以交给完全独立的 `validate_schedule` 复核；
- 最优性、目标值下界和相对 gap 都能显式报告；
- 它对 JSSP、FJSP 和带换型/停机的扩展都可以统一建模。

本项目把它作为精确参考算法，用于小中规模验证和基准测试。需要清醒认识：CP-SAT 的最坏时间复杂度是指数级，规模变大或时间限制收紧时，状态可能是 `FEASIBLE`（找到可行解但没证明最优），甚至 `UNKNOWN`（没找到可用解且未证明不可行）。

---

## 2. 解决什么问题

`CPSATScheduler` 解决单目标的 JSSP/FJSP：

- 工件集合、设备集合；
- 每道工序在每台可选设备上有加工时间 `p_{o,m}`；
- 每道工序有换型族（setup family）；
- 工件有释放时间和可选交期；
- 每台设备有可用起始时间、初始换型族、计划停机窗口；
- 可选目标：
  - `Objective.MAKESPAN`（最大完工时间）；
  - `Objective.TOTAL_COMPLETION`（总完工时间）；
  - `Objective.TOTAL_TARDINESS`（总拖期）；
  - `Objective.WEIGHTED_TARDINESS`（加权总拖期，权重为 `job.priority`）；
- 硬约束：
  - 柔性设备选择；
  - 同一设备上顺序相关换型；
  - 设备可用性与停机；
  - 工件释放时间。

输出 `SolveResult` 中包含：排程、指标、目标值、求解状态、可行性、是否证明最优、下界、相对 gap、收敛历史、OR-Tools 版本和搜索统计。代码中 `CPSATScheduler.capabilities = frozenset(Constraint)`，声明 4 类约束全部支持。

### 2.1 可行性（feasibility）与最优性（optimality）

这两个词不能混用：

- **可行**：排程满足所有硬约束。验证器 `validate_schedule` 独立检查工序完整、顺序、机器容量、设备资格、换型间隔、停机等；它**不检查最优性**。
- **最优**：在模型的目标函数下，不存在目标值更小的可行排程，并且求解器给出了证明。

`CPSATScheduler.solve` 返回：

- `status="optimal"`：求解器状态为 `OPTIMAL`，表示已证明最优；
- `status="feasible"`：求解器状态为 `FEASIBLE`，只保证可行；
- 若状态为 `INFEASIBLE`、`MODEL_INVALID` 或 `UNKNOWN`，代码直接抛出 `SolverError`，而不是返回一个不完整的结果。

> `UNKNOWN` 可能只是“时间不够、还没找到解或还没证明”，并不等于实例不可行。当前实现选择抛出异常，调用方应把时间限制或模型检查列入排查。

---

## 3. 通俗原理

可以把 CP-SAT 模型想成一个严格的“排程账本”：

### 3.1 每道工序有两本账：开始和结束

每道工序 `o` 有整数变量 `S_o` 和 `C_o`，分别表示开始和结束时间。`C_o = S_o +` 在所选设备上的加工时间。选择不同设备时，加工时间不同，所以用布尔变量 `x_{o,m}` 表示“工序 `o` 是否在设备 `m` 上加工”，并用 `\sum_m x_{o,m}=1` 保证恰好选一台。

### 3.2 设备选择用“可选区间”

对于每台可选设备 `m`，建立区间：

$$[S_o,\ C_o),\quad \text{仅当 } x_{o,m}=1 \text{ 时存在}$$

这就是 CP-SAT 的 optional interval（可选区间）。同一台设备上所有可选区间加上停机固定区间，放入一个 `AddNoOverlap` 约束：任意两个“存在”的区间不能重叠。

### 3.3 工艺顺序

同一工件相邻工序满足：

$$S_{\text{后}} \ge C_{\text{前}}$$

首道工序满足：

$$S_{\text{首}} \ge r_j$$

释放时间只需约束首道工序；后续工序通过工艺先后约束自动不早于它。

### 3.4 换型与顺序：为什么要额外的 circuit

关键区别：

- `NoOverlap` 只能保证**加工区间**不重叠；
- 换型是相邻加工之间的**最小间隔**，不是占用设备的区间；
- 因此只在 `NoOverlap` 里建模，无法表达“同一设备上两道工序之间的换型间隔”。

为表达顺序相关换型，代码为每台有可用工序的设备建立一条流水线路：

- 工序节点 + 一个 depot（车场/起点终点）；
- 如果工序不被安排在这台设备上，就用自环表示“不访问该节点”；
- 如果工序 `o` 在本设备上且后继是 `o'`，就启用弧 `o\to o'`，并施加：
  $$S_{o'} \ge C_o + s(f_o, f_{o'})$$
- 如果工序 `o` 是本设备上的第一道，就启用 `depot\to o` 的弧，并施加：
  $$S_o \ge a_m + s(f_m^0, f_o)$$
  其中 `f_m^0` 是设备初始换型族；
- 最后一道启用 `o\to depot`；
- 每台设备一张 `AddCircuit`，保证每个“启用”的节点入度、出度各为 1，且不形成非法子环；设备上没有任何工序时，depot 走自环。

这就是为什么 07 的模型比“简单区间 + NoOverlap”多一些约束，但关系仍然清晰：**区间约束负责容量，circuit 负责顺序和换型，两者一起才完整。**

### 3.5 停机

每台设备的停机窗口是固定区间 `[u_l,u_r)`；可用起始时间 `a_m>0` 时，代表 `[0,a_m)` 的固定区间也会加入。固定区间和可选加工区间一起进入同一个 `NoOverlap`。

当前口径下，换型间隔可以与停机窗口重叠，因为换型不是加工任务；停机只要求加工区间不与停机重叠。这与 `find_start` 解码器一致。`_merge_intervals` 会先合并重叠的停机窗口/初始不可用区间，避免重复区间导致建模问题。

### 3.6 目标

- makespan：`Cmax` 取所有工件完工时间的最大值；
- 总完工时间：所有工件完工时间之和；
- 总拖期：每个有交期工件的 $\max(0,C_j-d_j)$ 之和；
- 加权总拖期：每个有交期工件的 $\pi_j\max(0,C_j-d_j)$ 之和，其中 `job.priority` 作为权重。

### 3.7 初始提示（hint）

代码默认用 EDD 规则生成一个可行排程，调用 `decode` 后，把每道工序的 `start`、`end` 和设备选择作为 hint 加入模型。hint 只是“建议起点”，不是约束；CP-SAT 可以在搜索中忽略它。其作用是加速找到好解，尤其在时间限制较短时。

---

## 4. 数学知识与公式

### 4.1 集合与参数

- 工件集合 `J`，工件 `j` 的工序序列为 $O_j=(o_{j,1},\ldots,o_{j,n_j})$，所有工序集合为 `O`，总工序数 $N=\sum_j n_j$。
- 设备集合 `M`，工序 `o` 的可选设备集合 $M_o\subseteq M$。
- 加工时间 $p_{o,m}$（$m\in M_o$）。
- 设备参数：
  - 可用起始时间 $a_m$；
  - 初始换型族 $f_m^0$；
  - 停机区间集合 $U_m=\{[u_{m,l},u_{m,r})\}$；
  - 换型时间 $s(f,f')\ge 0$。
- 工件参数：释放时间 $r_j$，交期 $d_j$（可能缺失），优先级 $\pi_j$；优先级只在加权拖期中作为权重使用。
- 工序换型族 $f_o$。

### 4.2 决策变量

对每道工序 $o\in O$：

$$
S_o,\ C_o \in \{0,1,\ldots,H\}
$$

对每台可选设备 $m\in M_o$：

$$
x_{o,m}\in\{0,1\}
$$

另有目标相关的变量（如 makespan、拖期）和顺序弧变量，见下文。

### 4.3 基本约束

**恰好选一台设备：**

$$
\sum_{m\in M_o} x_{o,m}=1 \qquad \forall o\in O
$$

**结束时间与所选设备加工时间一致：**

$$
C_o = S_o + \sum_{m\in M_o} p_{o,m}\,x_{o,m} \qquad \forall o\in O
$$

**首道工序不早于释放时间：**

$$
S_{o_{j,1}} \ge r_j \qquad \forall j\in J
$$

**同一工件的工序先后关系：**

$$
S_{o_{j,k+1}} \ge C_{o_{j,k}} \qquad \forall j,\ k=1,\ldots,n_j-1
$$

**设备容量与停机：**

为每台设备 `m` 建立可选区间：

$$
I_{o,m}=[S_o,\ C_o)\ \text{with presence } x_{o,m},\qquad m\in M_o
$$

以及固定停机区间：

$$
D_{m,l}=[u_{m,l},u_{m,r})\ \text{fixed}
$$

同一台设备上的所有 `I_{o,m}` 与 `D_{m,l}` 必须满足：

$$
\operatorname{NoOverlap}\Big(\{I_{o,m}:m\in M_o\}\cup\{D_{m,l}\}\Big)
$$

若 $a_m>0$，还要加入固定区间 `[0, a_m)`。代码先合并 `[0,a_m)` 与 `U_m`，再为每个合并区间建立固定大小区间。

### 4.4 顺序相关换型：per-machine circuit

对每台设备 `m`，令 $O^m=\{o\in O:m\in M_o\}$。若 $O^m\neq\emptyset$，引入节点集合 $O^m\cup\{\text{depot}\}$ 和弧变量：

- 自环 $y_{o,o}=1-x_{o,m}$；
- 工序间弧 $y_{o,o'}$（$o\neq o'$）：若启用，则
  $$
  S_{o'}\ge C_o+s(f_o,f_{o'})
  $$
- 起点弧 $y_{\text{depot},o}$：若启用，则
  $$
  S_o\ge a_m+s(f_m^0,f_o)
  $$
- 终点弧 $y_{o,\text{depot}}$；
- $y_{\text{depot},\text{depot}}=1-\mathbf{1}\{O^m\text{ 中有工序被排到本设备}\}$，即本设备完全没有被使用时的自环。

`AddCircuit` 要求每个节点入度、出度各为 1，并对真实节点禁用非法子环。结合“不活动工序只能走自环”和“启用弧蕴含相应 `x`”这些约束，最终效果是：

- 在设备上真正被安排的工序构成一条从 depot 出发再回到 depot 的序列；
- 相邻工序的换型间隔由 $S_{o'}\ge C_o+s(f_o,f_{o'})$ 强制；
- 第一道工序的初始换型由起点弧强制；
- 设备空闲时允许 depot 自环。

> 实现中 `has_setup = any(value > 0 for value in instance.setup_times.values())`；只有存在正换型时间时才调用 `_add_setup_circuits`。若所有换型时间都为 0，则没有换型间隔需要强制，不需要建 circuit。

代码中每台设备各自建 circuit；`depot` 的索引是 `len(operations)+1`，不同设备的 circuit 相互独立。

### 4.5 目标函数

记工件完成时间 $C_j = C_{o_{j,n_j}}$，工件集合中交期非空的集合为 $J_d$。

**最大完工时间（makespan）：**

$$
C_{\max}\ge C_j\quad\forall j\in J,\qquad
\min C_{\max}
$$

**总完工时间：**

$$
\min \sum_{j\in J} C_j
$$

**总拖期：**

$$
T_j \ge C_j-d_j,\quad T_j\ge 0\quad (j\in J_d),\qquad
\min \sum_{j\in J_d} T_j
$$

**加权总拖期：**

$$
T_j \ge C_j-d_j,\quad T_j\ge 0\quad (j\in J_d),\qquad
\min \sum_{j\in J_d} \pi_j T_j
$$

代码用 `AddMaxEquality` 把 `T_j` 精确设为 $\max(0, C_j-d_j)$；没有交期的工件不建立拖期项。如果 $J_d=\emptyset$，拖期目标求和为空，代码将目标设为 0。

### 4.6 时间上界（horizon）

代码 `_safe_horizon` 计算：

$$
H = \max_j r_j + \max_m a_m + \max_{m,l} u_{m,r}
    + \sum_{o\in O}\max_{m\in M_o} p_{o,m}
    + (N+1)\max s + 1
$$

其中没有换型时 $\max s=0$，没有停机时最后一项取默认值 0。它是为了给所有 `S_o,C_o` 一个足够的整数上界，**不是紧界**；更大的 `H` 会增加变量域宽度和搜索难度。`start` 和 `end` 的域都设为 `[0,H]`。

### 4.7 状态与最优性差距

设求解器返回的状态是 `status`，解的指标目标值为 $z$，求解器给出的下界为 $B$。

- 如果 `status == OPTIMAL`，认为已经证明最优，代码令相对 gap 为 0；
- 否则：

$$
\text{gap} = \max\left(0,\ \frac{z-B}{\max(1,|z|)}\right)
$$

代码在 `not optimal` 时按上式写入 `solver_metadata["relative_gap"]`。它是一个**相对差距**，不是百分比文本；例如 0.05 表示 5%。如果 $z$ 为非负目标值，通常 $z\ge B$；代码用 `max(0, ...)` 防止数值异常。`best_bound` 同时写入 `solver_metadata`。

注意：

- 只有 `OPTIMAL` 才有完整的最优性证明；`FEASIBLE` 时即使 `gap` 很小，也不能说已经证明最优（除非另做分析）。
- 验证器只能检查可行性，不能检查最优性。
- `time_limit` 到期、搜索提前碰到 `relative_gap_limit` 等都可能让状态停在 `FEASIBLE`；通过 `relative_gap_limit` 设的阈值属于求解器的停止条件，不是最优性证明的替代物。

---

## 5. 流程图

```mermaid
flowchart TD
    A[Instance / objective / time_limit] --> B[assert_supported]
    B --> C[flatten_operations 与 horizon H]
    C --> D["每道工序: start/end IntVar<br/>每台可选设备: BoolVar + OptionalIntervalVar"]
    D --> E[AddExactlyOne 与 end 方程]
    E --> F[释放时间与工艺先后约束]
    F --> G["设备: 合并 0 到 available_from 与停机<br/>固定区间 + AddNoOverlap"]
    G --> H{存在正换型时间?}
    H -- 是 --> I["_add_setup_circuits<br/>每台有可用工序的设备一张 circuit"]
    H -- 否 --> J[建立目标并 Minimize]
    I --> J
    J --> K{use_hint 为真?}
    K -- 是 --> L["EDD 规则解码并 AddHint"]
    K -- 否 --> M[设置 CpSolver 参数与 seed]
    L --> M
    M --> N[Solve + _SolutionCollector]
    N --> O{求解状态}
    O -- INFEASIBLE / MODEL_INVALID / UNKNOWN --> P[raise SolverError]
    O -- OPTIMAL / FEASIBLE --> Q[提取机器分配与 start/end]
    Q --> R[compute_metrics 重算目标值]
    R --> S["计算 status / bound / gap / history"]
    S --> T[返回 SolveResult]
```

---

## 6. 伪代码

### 6.1 主导流程

```text
function CPSAT_SOLVE(instance, objective, time_limit, seed, parameters):
    if time_limit <= 0:
        raise ValueError
    model ← CpModel()
    operations ← flatten_operations(instance)
    H ← SAFE_HORIZON(instance)

    for every operation o:
        S[o] ← NewIntVar(0, H)
        C[o] ← NewIntVar(0, H)
        for every m in o.eligible_machines:
            x[o,m] ← NewBoolVar()
            interval[o,m] ← NewOptionalIntervalVar(
                S[o], p[o,m], C[o], x[o,m])
            machine_intervals[m].append(interval[o,m])
        AddExactlyOne([x[o,m] for m in o.eligible_machines])
        Add(C[o] == S[o] + sum(p[o,m] * x[o,m]))

    for every job j:
        Add(S[first(j)] >= release[j])
        for consecutive (prev, cur):
            Add(S[cur] >= C[prev])

    for every machine m:
        blocking ← [(0, m.available_from)] if available_from > 0 else []
        blocking ← blocking + m.unavailable_times
        for each merged (l, r) in MERGE_INTERVALS(blocking):
            machine_intervals[m].append(NewFixedSizeIntervalVar(l, r-l))
        if machine_intervals[m] non-empty:
            AddNoOverlap(machine_intervals[m])

    if any setup_time > 0:
        ADD_SETUP_CIRCUITS(model, instance, operations, S, C, x)

    DEFINE_OBJECTIVE(model, objective, job_completions)
    if use_hint:
        ADD_DISPATCH_HINT(model, instance, S, C, x)

    solver ← CpSolver()
    set max_time_in_seconds, num_search_workers, random_seed,
        log_search_progress, optional relative_gap_limit
    status ← solver.Solve(model, collector)
    if status in {INFEASIBLE, MODEL_INVALID, UNKNOWN}:
        raise SolverError
    if status not in {OPTIMAL, FEASIBLE}:
        raise SolverError

    schedule ← EXTRACT(model, solver, x, S, C)
    metrics ← COMPUTE_METRICS(instance, schedule)
    result.status ← "optimal" if status == OPTIMAL else "feasible"
    result.objective_value ← metrics.objective_value(objective)
    result.solver_metadata.best_bound ← solver.BestObjectiveBound()
    result.solver_metadata.relative_gap ←
        0 if OPTIMAL else max(0, (obj - bound) / max(1, |obj|))
    return result
```

### 6.2 per-machine circuit 的伪代码

```text
function ADD_SETUP_CIRCUITS(model, instance, operations, S, C, x):
    by_machine ← group every operation o by each m in o.eligible_machines
    for every machine m:
        if by_machine[m] is empty: continue
        depot ← len(operations) + 1
        arcs ← []
        active ← []
        for index in by_machine[m]:
            # 不活动时走自环
            loop ← NewBoolVar()
            Add(loop == Not(x[index, m]))
            arcs.append((index, index, loop))
            active.append(x[index, m])

            # 工序之间的真实先后弧
            for other in by_machine[m] where other != index:
                arc ← NewBoolVar()
                AddImplication(arc, x[index, m])
                AddImplication(arc, x[other, m])
                Add(S[other] >= C[index] +
                    setup_time(family[index], family[other]))
                    .OnlyEnforceIf(arc)
                arcs.append((index, other, arc))

            # depot → 第一道工序 / 最后一道 → depot
            out_arc ← NewBoolVar(); in_arc ← NewBoolVar()
            AddImplication(out_arc, x[index, m])
            AddImplication(in_arc, x[index, m])
            Add(S[index] >= available_from[m] +
                setup_time(initial_family[m], family[index]))
                .OnlyEnforceIf(out_arc)
            arcs.append((depot, index, out_arc))
            arcs.append((index, depot, in_arc))

        # 本设备完全空时 depot 自环
        working ← NewBoolVar()
        AddMaxEquality(working, active)
        depot_loop ← NewBoolVar()
        Add(depot_loop == Not(working))
        arcs.append((depot, depot, depot_loop))
        AddCircuit(arcs)
```

### 6.3 目标设置

```text
function DEFINE_OBJECTIVE(model, objective, job_completions):
    if objective == MAKESPAN:
        makespan ← NewIntVar(0, H)
        AddMaxEquality(makespan, job_completions)
        Minimize(makespan)
    else if objective == TOTAL_COMPLETION:
        Minimize(sum(job_completions))
    else if objective in {TOTAL_TARDINESS, WEIGHTED_TARDINESS}:
        terms ← []
        for (job, completion) in zip(jobs, job_completions):
            if job.due_date is None: continue
            tardy ← NewIntVar(0, max(0, H - job.due_date))
            AddMaxEquality(tardy, [completion - job.due_date, 0])
            if objective == WEIGHTED_TARDINESS:
                terms.append(tardy * job.priority)
            else:
                terms.append(tardy)
        Minimize(sum(terms) if terms non-empty else 0)
```

---

## 7. 小规模手算案例

### 7.1 用 case1 看模型规模

`case1_instance()` 的数据（与 06 文档相同）：

| 工件 | 工序 1 | 工序 2 | 工序 3 | 释放时间 | 交期 | 优先级 |
|---|---|---|---|---|---|---:|
| J1 | M1: 3 | M2: 2 | M3: 4 | 0 | 12 | 2 |
| J2 | M2: 2 | M1: 3 | M3: 1 | 0 | 10 | 1 |
| J3 | M3: 4 | M1: 2 | M2: 3 | 0 | 15 | 1 |

按 `_safe_horizon` 计算：

- 各工序最大加工时间之和为 $3+2+4+2+3+1+4+2+3=24$；
- 最大释放时间 0；
- 最大设备可用起始时间 0；
- 最大停机结束时间 0；
- 最大换型时间 0（`setup_times` 为空）；
- 工序数 $N=9$，因此 $(N+1)\max s=0$；
- 所以 $H=24+0+0+0+0+0+1=25$。

模型中有：

- `start`、`end` 各 9 个，域为 `[0,25]`；
- 每个工序只有一台可选设备，因此 9 个设备分配布尔变量 `x`；
- 9 个 optional interval；
- 9 个 `AddExactlyOne`；
- 9 个结束时间方程；
- 3 个首道工序释放约束（`start >= 0`）；
- 6 个工序先后约束（每个工件 2 条）；
- 3 台设备各一个 `AddNoOverlap`；
- 没有换型，因此不建 circuit；没有停机，因此不添加固定区间；
- makespan 变量 1 个 + `AddMaxEquality`。

`case1` 的 metadata 写明已知最优 makespan 为 10，方法为枚举全部 1,680 个工序序列。1,680 来自

$$
\frac{9!}{(3!)^3}=1680
$$

测试 `test_cpsat_case1_optimum_matches_brute_force` 使用 `time_limit=10`，断言 CP-SAT 返回 `status == "optimal"`、`objective_value == 10`、`schedule.makespan == 10`，并与 `brute_force` 的最佳值 10 一致，且 `validate_schedule` 判定可行。`test_brute_force_total_completion` 还断言总完工时间最优值为 28，CP-SAT 返回 `optimal` 且目标值为 28。`test_cpsat_tardiness_objective` 断言总拖期最优值为 0。

### 7.2 手工验证一份可行排程

下面这份排程由 06 文档的 MWKR 规则解码得到，也可以作为 CP-SAT 模型的一个可行解来手工校验（CP-SAT 返回的最优排程可能是另一份 makespan 同为 10 的排程）：

| 工序 | 设备 | 开始 | 结束 |
|---|---|---:|---:|
| J1-00 | M1 | 0 | 3 |
| J1-01 | M2 | 3 | 5 |
| J1-02 | M3 | 5 | 9 |
| J2-00 | M2 | 0 | 2 |
| J2-01 | M1 | 6 | 9 |
| J2-02 | M3 | 9 | 10 |
| J3-00 | M3 | 0 | 4 |
| J3-01 | M1 | 4 | 6 |
| J3-02 | M2 | 6 | 9 |

逐项检查：

- **恰好一台设备**：每道工序都在其唯一可选设备上，满足 `\sum x=1`；
- **工序先后**：J1 为 `0<3<5<9`，J2 为 `0<2<6<9<10`，J3 为 `0<4<4<6<9`（同一时刻结束/开始允许，因为 `S_{\text{后}}\ge C_{\text{前}}`）；
- **释放时间**：所有工序开始时间都不小于 0；
- **设备容量（无换型、无停机）**：
  - M1：`[0,3)`、`[4,6)`、`[6,9)` 无重叠；
  - M2：`[0,2)`、`[3,5)`、`[6,9)` 无重叠；
  - M3：`[0,4)`、`[5,9)`、`[9,10)` 无重叠；
- **目标值**：工件完成时间 `C_J1=9`、`C_J2=10`、`C_J3=9`，因此

$$
C_{\max}=10,\qquad
\sum_j C_j=28,\qquad
T_j=0\ \forall j
$$

所以这份排程的 makespan 10 是可行上界；穷举/CP-SAT 测试确认最优值也是 10，因此它是其中一个最优排程。

### 7.3 换型与停机交互的推导示例（自拟，不是内置实例）

设一台设备 `M`，初始换型族 `INITIAL`，`available_from=0`，停机窗口 `[3,4)`，换型时间 `s(INITIAL,A)=1`、`s(A,B)=2`。先排工序 `o1`（族 A，加工 2），后排 `o2`（族 B，加工 1），两者假设释放时间 0。

- `o1`：最早开始 $\max(0,0+1)=1$；加工区间 `[1,3)` 不与停机 `[3,4)` 重叠，结束 3；
- `o2`：换型要求 $S_{o2}\ge C_{o1}+s(A,B)=3+2=5$，停机在 4 结束，因此两种约束共同作用下 `o2` 最早在 5 开始，在 `[5,6)` 加工；
- 假设初始换型已正确使 `o1` 在 `[1,3)` 完成；如果没有工序间换型弧、只靠 `NoOverlap`，`o2` 可以在停机结束后的 `[4,5)` 开始，因为 `o1` 和 `o2` 加工区间不重叠、也不与停机重叠；但这样换型间隔只有 1，违反 $S_{o2}\ge 5$。这就是 circuit（或等价工序间换型约束）的必要性。

同时注意：换型间隔 `[3,5)` 与停机 `[3,4)` 重叠是允许的，因为换型不是加工活动。上述推导与 `find_start`、`validator` 的口径一致。

### 7.4 case2：全部约束显式建模的验证结果

`case2_instance()` 的 8 个工件、4 台设备包含：

- 柔性选择（例如 `J1-00` 可选 `L1/MC1`）；
- A/B/C 换型族；
- `G1` 的停机窗口 `[32,38)`；
- 多个工件的释放时间（如 J2 为 2、J4 为 5、J6 为 8）；

测试 `test_cpsat_handles_setup_downtime_and_flexibility(case2)` 使用 `time_limit=30`、`seed=1`，断言：

- `result.status == "optimal"`；
- `result.objective_value == 46`；
- 排程通过 `validate_schedule(case2, result.schedule).is_feasible`；
- `result.solver_metadata["has_setup"] is True`。

这里的 46 是在该测试环境、该时间限制和随机种子下由 CP-SAT 证明的最优 makespan，不是手算数值。测试通过独立的 validator 排程检查，说明 CP-SAT 并不是只把换型/停机写进参数而忽略它们。

### 7.5 公开基准测试断言

仓库测试 [`test_cpsat_ft06_and_mk01_known_optima`](../tests/test_algorithms.py) 对公开基准实例做如下断言（`load_benchmark` 读取随附数据，`time_limit=20`、`seed=1`）：

| 基准 | 家族 | 测试断言的目标值 | 测试断言的状态 |
|---|---|---:|---|
| `ft06` | JSSP（经典 Fisher-Thompson 实例，项目内加载为 `ft06`） | makespan 55 | `optimal` |
| `mk01` | FJSP（经典 Brandimarte 实例，项目内加载为 `mk01`） | makespan 40 | `optimal` |

测试同时检查 `result.metrics.makespan == target`、`result.objective_value == target` 和 `validate_schedule(...).is_feasible`。这些数值来自仓库测试断言，不是本文编造；它们依赖测试时的可用计算时间，若在其他环境中无法在时间限制内证明最优，状态可能不满足 `optimal`，这时应先看 `solver_metadata`。

---

## 8. 对应 Python 代码逐步讲解

文件：[`smartsched/scheduling/cpsat.py`](../smartsched/scheduling/cpsat.py)。下面按照 `solve` 的执行顺序展开。

### 8.1 参数检查与模型入口

```python
def solve(self, instance, *, objective=Objective.MAKESPAN,
          time_limit=10.0, seed=None, **parameters):
    self.assert_supported(instance)
    if time_limit <= 0:
        raise ValueError("time_limit 必须为正数。")
    started = time.perf_counter()
    model = cp_model.CpModel()
    operations = flatten_operations(instance)
    ...
    job_groups = []
    cursor = 0
    for job in instance.jobs:
        job_groups.append(tuple(range(cursor, cursor + len(job.operations))))
        cursor += len(job.operations)
```

讲解：

- `assert_supported` 检查能力声明；CP-SAT 声明支持全部约束；
- `flatten_operations` 与编码器使用相同规范顺序，因此操作索引、`machines` 顺序和 CP-SAT 的 `start` 字典可以对齐；
- `job_groups` 记录每个工件在扁平工序数组中的索引区间，后续用它取首道、相邻工序、最后一道；
- 代码还创建了一个 `operation_map` 字典，但当前流程没有使用它（属于可清理项）。这不影响模型正确性。

### 8.2 时间变量、设备分配和可选区间

```python
for operation_index, operation in enumerate(operations):
    start = model.NewIntVar(0, horizon, f"start_{operation_index}")
    end = model.NewIntVar(0, horizon, f"end_{operation_index}")
    starts[operation_index] = start
    ends[operation_index] = end
    assign_vars = []
    for machine_id in operation.eligible_machines:
        assignment = model.NewBoolVar(
            f"assign_{operation_index}_{machine_id}"
        )
        assignments[(operation_index, machine_id)] = assignment
        assign_vars.append(assignment)
        interval = model.NewOptionalIntervalVar(
            start,
            operation.processing_times[machine_id],
            end,
            assignment,
            f"interval_{operation_index}_{machine_id}",
        )
        machine_intervals[machine_id].append(interval)
    model.AddExactlyOne(assign_vars)
    model.Add(
        end == start + sum(
            operation.processing_times[machine_id] * assignment
            for machine_id, assignment in zip(
                operation.eligible_machines,
                assign_vars,
            )
        )
    )
```

逐行含义：

- `start`/`end` 的上界是 `horizon`；
- 对每个可选设备建立布尔变量 `assign_{工序}_{设备}`；
- 对每个可选设备建立一个 optional interval，presence 就是该布尔变量；区间长度由 `NewOptionalIntervalVar` 直接给出 `processing_times[machine_id]`；
- `AddExactlyOne` 是“恰好选一台”；
- 结束时间方程使用 `sum(p * assignment)` 把所选设备的加工时长加到开始时间上。

注意这里**没有**显式加 `end >= start`；由于每道工序至少有一台可选设备、加工时间为正整数，且 `AddExactlyOne`，该方程已经保证 `end = start + 正数`。

### 8.3 工艺先后与释放时间

```python
for job, group in zip(instance.jobs, job_groups):
    model.Add(starts[group[0]] >= job.release_time)
    for previous, current in zip(group, group[1:]):
        model.Add(starts[current] >= ends[previous])
```

- 只对每个工件的首道工序加释放时间；因为相邻工序满足 `start[cur] >= end[prev]`，后续工序自动不会早于释放时间；
- 这里使用 `>=`，允许后道工序在上一道结束的同一时刻开始（半开区间语义）。

### 8.4 设备可用性、停机与 NoOverlap

```python
for machine in instance.machines:
    blocking = [(0, machine.available_from)] if machine.available_from > 0 else []
    blocking.extend(machine.unavailable_times)
    for window_start, window_end in _merge_intervals(blocking):
        machine_intervals[machine.id].append(
            model.NewFixedSizeIntervalVar(
                window_start,
                window_end - window_start,
                f"down_{machine.id}_{window_start}",
            )
        )
    if machine_intervals[machine.id]:
        model.AddNoOverlap(machine_intervals[machine.id])
```

- 若设备从 `a_m>0` 才开始可用，则用 `[0,a_m)` 固定区间禁止任何加工提前开始；
- 计划停机区间作为固定大小区间加入**同一个** `NoOverlap`；
- `_merge_intervals` 会对重叠/相邻的区间合并（代码：`start <= last_end` 时合并），避免重复占用；
- 只有当这台设备上存在至少一个区间（加工可选区间或固定停机区间）时才调用 `AddNoOverlap`；空列表不需要约束。

**这里只处理加工区间的容量；换型间隔由 8.5 的 circuit 处理，不要误以为这里的 NoOverlap 已经包含换型。**

### 8.5 换型电路

```python
has_setup = any(value > 0 for value in instance.setup_times.values())
if has_setup:
    self._add_setup_circuits(
        model, instance, operations, starts, ends, assignments,
    )
```

`_add_setup_circuits` 的核心结构：

```python
for machine in instance.machines:
    indices = by_machine.get(machine.id)
    if not indices:
        continue
    depot = len(operations) + 1
    arcs = []
    active_vars = []
    for index in indices:
        assignment = assignments[(index, machine.id)]
        active_vars.append(assignment)
        loop = model.NewBoolVar(f"self_{machine.id}_{index}")
        model.Add(loop == assignment.Not())
        arcs.append((index, index, loop))
        for other in indices:
            if index == other:
                continue
            arc = model.NewBoolVar(...)
            model.AddImplication(arc, assignment)
            model.AddImplication(arc, assignments[(other, machine.id)])
            gap = instance.setup_time(
                operations[index].setup_family,
                operations[other].setup_family,
            )
            model.Add(starts[other] >= ends[index] + gap).OnlyEnforceIf(arc)
            arcs.append((index, other, arc))
        ...
        out_arc = model.NewBoolVar(f"out_{machine.id}_{index}")
        in_arc = model.NewBoolVar(f"in_{machine.id}_{index}")
        model.AddImplication(out_arc, assignment)
        model.AddImplication(in_arc, assignment)
        initial_gap = instance.setup_time(
            machine.initial_family, operations[index].setup_family
        )
        model.Add(
            starts[index] >= machine.available_from + initial_gap
        ).OnlyEnforceIf(out_arc)
        arcs.append((depot, index, out_arc))
        arcs.append((index, depot, in_arc))
    ...
    model.AddCircuit(arcs)
```

关键点：

- `loop == assignment.Not()`：不分配到本设备的工序只能自环；
- 工序间弧启用 ⇒ 两端都被分配到本设备，且后继开始时间满足换型间隔；
- 起点弧启用 ⇒ 工序是本设备第一道，且 $S_o\ge a_m + s(f_m^0,f_o)$；
- 每台设备一张 `AddCircuit`，不是全局一张；
- 设备上没有可加工工序时跳过，避免构造空电路；
- 如果设备只有一道可用工序，仍然会建立自环、出弧、入弧和 depot 自环组成的电路；若该工序被选中，则形成 depot→工序→depot 的有效回路。

### 8.6 目标

```python
job_completions = [ends[group[-1]] for group in job_groups]
if objective == Objective.MAKESPAN:
    makespan = model.NewIntVar(0, horizon, "makespan")
    model.AddMaxEquality(makespan, job_completions)
    model.Minimize(makespan)
elif objective == Objective.TOTAL_COMPLETION:
    model.Minimize(sum(job_completions))
elif objective in {Objective.TOTAL_TARDINESS, Objective.WEIGHTED_TARDINESS}:
    tardiness_terms = []
    for job, completion in zip(instance.jobs, job_completions):
        if job.due_date is None:
            continue
        tardiness = model.NewIntVar(
            0, max(0, horizon - job.due_date), f"tardy_{job.id}"
        )
        model.AddMaxEquality(tardiness, [completion - job.due_date, 0])
        if objective == Objective.WEIGHTED_TARDINESS:
            tardiness_terms.append(tardiness * job.priority)
        else:
            tardiness_terms.append(tardiness)
    model.Minimize(sum(tardiness_terms) if tardiness_terms else 0)
```

- 每个工件最后一道工序的 `end` 就是工件完成时间；
- makespan 用 `AddMaxEquality` 精确建立，而不是手动加多条 `>=`；
- 总完工目标直接求和；
- 拖期目标是每个有交期工件的 `T_j` 之和；
- 加权拖期使用 `job.priority`；没有交期的工件不参与拖期目标；
- 注意 `job.priority` 在这里是权重，不是“工序必须按优先级排序”的约束。

### 8.7 hint

```python
if parameters.get("use_hint", True):
    self._add_dispatch_hint(instance, operations, model, starts, ends, assignments)
```

`_add_dispatch_hint` 的流程：

```python
encoding = dispatch_encoding(instance, "EDD")
schedule = decode(instance, encoding)
entries = schedule.entry_by_operation()
for index, operation in enumerate(operations):
    entry = entries.get(operation.id)
    if entry is None:
        continue
    model.AddHint(starts[index], entry.start)
    model.AddHint(ends[index], entry.end)
    for machine_id in operation.eligible_machines:
        model.AddHint(
            assignments[(index, machine_id)],
            1 if entry.machine_id == machine_id else 0,
        )
```

- hint 来自完整解码的 EDD 排程，包含开始、结束和设备选择；
- `try/except Exception: return` 保证 hint 生成异常不会让求解失败；
- hint 是建议，不是硬约束；即使 hint 不完全可行，CP-SAT 也可以忽略它；
- 使用 `use_hint=False` 可关闭，用于对比 hint 对搜索的影响。

### 8.8 求解器参数、状态、历史与结果

```python
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = float(time_limit)
solver.parameters.num_search_workers = int(parameters.get("num_search_workers", 1))
solver.parameters.random_seed = int(seed if seed is not None else 0)
solver.parameters.log_search_progress = bool(
    parameters.get("log_search_progress", False)
)
if "relative_gap_limit" in parameters:
    solver.parameters.relative_gap_limit = float(
        parameters["relative_gap_limit"]
    )

collector = _SolutionCollector()
status = solver.Solve(model, collector)
status_name = solver.StatusName(status)
```

- `max_time_in_seconds` 是搜索时间预算，不是硬性墙钟保证；
- 默认 `num_search_workers=1`，配合固定 `random_seed` 保持可复现性；多 worker 可能引入调度差异；
- `random_seed` 默认 0；
- `log_search_progress=True` 时求解器会输出搜索日志，便于定位时间消耗；
- `relative_gap_limit` 是可选的提前停止阈值；
- `_SolutionCollector` 是一个 `cp_model.CpSolverSolutionCallback` 子类，在 `on_solution_callback` 中记录每个报告解的目标值、时间和当前下界，形成 `HistoryPoint(step, elapsed_seconds, best_value, current_value, bound)`。

状态与结果：

```python
if status in {cp_model.INFEASIBLE, cp_model.MODEL_INVALID, cp_model.UNKNOWN}:
    raise SolverError(...)
if not (status == cp_model.OPTIMAL or status == cp_model.FEASIBLE):
    raise SolverError(...)

schedule = self._extract_schedule(...)
metrics = compute_metrics(instance, schedule)
optimal = status == cp_model.OPTIMAL
best_bound = float(solver.BestObjectiveBound())
objective_value = metrics.objective_value(objective)
relative_gap = 0.0
if not optimal:
    relative_gap = max(
        0.0,
        (objective_value - best_bound) / max(1.0, abs(objective_value)),
    )
```

- `objective_value` 是从**实际提取的排程**经 `compute_metrics` 重算的，而不是直接把 `solver.ObjectiveValue()` 当作最终结果；这便于发现模型与解码/指标口径不一致；
- `optimal` 只在 `OPTIMAL` 时为真；
- 未证明最优时计算相对 gap；证明最优时置 0；
- `solver_metadata` 写入 `solver`、`ortools_version`、`status`、`optimality_proven`、`best_bound`、`relative_gap`、`wall_time_seconds`、`branches`、`conflicts`、`num_search_workers`、`has_setup`；
- `_extract_schedule` 遍历工序，从设备布尔变量中找出值为 1 的设备，再读取取整后的 `start`/`end`，构造 `ScheduleEntry`。

---

## 9. 核心函数与参数解释

### 9.1 主要入口

```python
CPSATScheduler().solve(
    instance,
    objective=Objective.MAKESPAN,
    time_limit=10.0,
    seed=None,
    use_hint=True,
    num_search_workers=1,
    log_search_progress=False,
)
```

| 参数 | 默认 | 含义 |
|---|---|---|
| `instance` | 必填 | `Instance`，必须满足能力声明 |
| `objective` | `Objective.MAKESPAN` | 四个单目标之一 |
| `time_limit` | `10.0` | CP-SAT 搜索时间预算（秒）；必须 > 0，否则 `ValueError` |
| `seed` | `None` | 作为 `random_seed`，`None` 时用 0 |
| `use_hint` | `True` | 是否用 EDD 解码结果作为 hint |
| `num_search_workers` | `1` | 搜索并行 worker 数 |
| `log_search_progress` | `False` | 是否输出搜索日志 |
| `relative_gap_limit` | 未设置 | 设置后传给 CP-SAT 的 `relative_gap_limit` |

`solve` 返回的 `SolveResult` 主要字段：

- `status`：`"optimal"` 或 `"feasible"`；
- `objective_value`：从提取排程经指标重算的目标值；
- `schedule`：完整排程；
- `metrics`：完整指标对象；
- `history`：求解器回调记录的历史点；
- `parameters`：`time_limit`、`num_search_workers`、`random_seed`、`use_hint`、`objective`、`has_setup`；
- `solver_metadata`：`solver`、`ortools_version`、`status`、`optimality_proven`、`best_bound`、`relative_gap`、`wall_time_seconds`、`branches`、`conflicts`、`num_search_workers`、`has_setup`；
- `seed`：原始种子。

### 9.2 内部函数

| 函数/类 | 作用 |
|---|---|
| `_ortools_version()` | 读取 `ortools` 包版本，缺失时返回 `"unknown"` |
| `_merge_intervals(intervals)` | 合并重叠或相接的区间 |
| `_SolutionCollector` | CP-SAT 解回调，记录 `HistoryPoint` |
| `CPSATScheduler.solve` | 主建模与求解流程 |
| `CPSATScheduler._safe_horizon(instance)` | 计算安全时间上界 |
| `CPSATScheduler._add_setup_circuits(...)` | 为每台设备构建顺序与换型电路 |
| `CPSATScheduler._add_dispatch_hint(...)` | 将 EDD 解码结果作为 hint |
| `CPSATScheduler._extract_schedule(...)` | 从求解器读取机器、开始、结束 |

### 9.3 Objective 与约束枚举

`Objective`：

- `MAKESPAN` → `"makespan"`，中文“最大完工时间”；
- `TOTAL_COMPLETION` → `"total_completion_time"`，中文“总完工时间”；
- `TOTAL_TARDINESS` → `"total_tardiness"`，中文“总拖期时间”；
- `WEIGHTED_TARDINESS` → `"weighted_tardiness"`，中文“加权总拖期时间”。

`Constraint`（用于 `instance.constraints` 和能力检查）：

- `FLEXIBLE_MACHINES`：有工序可选多台设备；
- `SEQUENCE_DEPENDENT_SETUP`：`setup_times` 中存在正值；
- `MACHINE_AVAILABILITY`：存在设备 `unavailable` 或 `available_from > 0`；
- `JOB_RELEASE_TIMES`：存在工件 `release_time > 0`。

`CPSATScheduler.capabilities = frozenset(Constraint)` 表示四类全部声明支持。

### 9.4 指标与目标值

`compute_metrics` 定义的口径：

- `makespan`：所有工序结束时间的最大值；
- `total_completion_time`：所有工件完成时间之和；
- `total_tardiness`：有交期工件的 $\max(0,C_j-d_j)$ 之和；
- `weighted_tardiness`：$\sum_{j\in J_d}\pi_j\max(0,C_j-d_j)$；
- `proven_optimal`：由 `status == "optimal"` 决定。

---

## 10. 时间/空间复杂度

CP-SAT 是一个带冲突学习、分支定界与 SAT 搜索的精确求解器，**不存在简单的多项式最坏时间复杂度**；它的最坏情况是指数级。可以从建模规模看资源消耗。

令：

- `N`：工序数；
- `M`：设备数；
- $M_o$：工序 `o` 的可选设备集合；
- $k_m = |\{o: m\in M_o\}|$：设备 `m` 上可加工的工序数；
- $B=\sum_o |M_o|$：设备分配布尔变量总数，$B\le NM$；
- $H$：horizon 数值（决定变量域宽度）；
- $U$：停机区间总数。

### 10.1 变量与约束规模

- `start`、`end`：各 `N` 个整数变量，域 `[0,H]`；
- 设备分配布尔变量：`B` 个；
- optional intervals：`B` 个；
- 每道工序一个 `AddExactlyOne` 和一个结束时间方程：`2N` 个约束；
- 工件释放约束：`J` 个；先后约束：$\sum_j(n_j-1)=N-J$ 个；
- 固定停机/初始不可用区间：最多 `U+M` 个（合并后通常更少）；
- 设备 `NoOverlap`：最多 `M` 个；
- 换型电路：对每台设备，节点数为 `k_m+1`（含 depot），弧数约为

$$
\underbrace{k_m^2}_{\text{两两先后}}+\underbrace{2k_m}_{\text{进出 depot}}+1 \approx (k_m+1)^2
$$

  （含自环、进出弧、depot 自环）；
- 目标变量：最多 `J` 个拖期变量（仅对有交期工件）+ 1 个 makespan 变量（仅 makespan 目标）。

总变量规模和弧规模大致为：

$$
O(N + B + J),\qquad
O(N + B + \sum_{m=1}^{M}(k_m+1)^2)
$$

空间复杂度同量级。当一台设备上可加工工序很多时，换型 circuit 的弧数是二次增长，这是本模型的一个显著特征。

### 10.2 搜索复杂度

最坏情况是指数级，实际取决于：

- 实例规模与紧约束；
- horizon 大小；
- 换型、停机、柔性带来的分支；
- 目标与下界紧度；
- hint 与求解器参数；
- CP-SAT 的 worker 数、时间限制。

因此不能给出“`N` 道工序一定在 `O(f(N))` 内求解完成”的承诺。`time_limit` 可能提前结束；结果是否最优由 `status` 和 `best_bound` 决定。

---

## 11. 常见错误与调试

### 11.1 界面允许换型，CP-SAT 却忽略换型——为什么绝对不行

如果数据中启用了换型（例如 `setup_times` 中存在 `A→B: 2`），那么：

1. 实例的 `constraints` 会包含 `Constraint.SEQUENCE_DEPENDENT_SETUP`；
2. 算法能力声明必须覆盖它（`CPSATScheduler.capabilities` 已覆盖）；
3. 换型必须进入模型，否则求解的是**另一个问题**；
4. 解会被独立验证器发现：`validate_schedule` 会检查 `INITIAL_SETUP_VIOLATION`、`SETUP_VIOLATION`，并拒绝该排程；
5. 指标（makespan、总完工、拖期）会因忽略换型而被低估；
6. 不同算法之间的对比失去公平性：规则解码器/GA 遵守换型，CP-SAT 若不遵守就不再是同一个问题。

界面允许换型时，实例的 `setup_times` 会带有换型约束；求解器不能只看界面开关而忽略它。本项目的做法是直接由实例数据判断 `has_setup` 并显式建立电路；测试 `test_cpsat_handles_setup_downtime_and_flexibility` 对 case2 断言 `has_setup is True` 且排程通过 validator，测试 `test_unsupported_capability_is_not_silently_ignored` 还验证了“声明不支持却运行”会抛 `UnsupportedConstraintError`。也就是说，这里不是“界面允许但求解器忽略”，而是**实例中有换型就显式建模并测试**。

### 11.2 其他常见错误

1. **只加 `NoOverlap`，忘了换型电路**  
   症状：换型时间看起来设置成功，但排程中相邻工序间隔不足，`validate_schedule` 报 `SETUP_VIOLATION`。  
   原因：换型是间隔不是区间，`NoOverlap` 不会强制它。

2. **把换型建成单独的固定/可选区间**  
   症状：makespan 或设备占用统计与 decoder 不一致；`total_processing_time` 被错误增加。  
   原因：当前口径下换型不是 `ScheduleEntry`，不是加工任务。若想改成“换型占用设备”的另一种口径，必须同时修改 decode、validator、metrics、CP-SAT，保持一致。

3. **停机建成 optional interval，presence 写错**  
   停机必须是始终存在的固定区间；`NewFixedSizeIntervalVar` 没有 presence，会在 NoOverlap 中始终生效。若用 optional 且 presence 为 0，停机会被“跳过”。

4. **忘记合并 `[0,available_from)` 与停机区间**  
   可能导致区间重叠、设备在可用前仍被排入工序。代码用 `_merge_intervals` 处理。

5. **释放时间只加在首道工序就以为少加了后续**  
   不是错误：后续工序通过相邻先后约束自动满足；但若工序路线有跳跃或自定义依赖，需要相应调整。

6. **把 `priority` 当成优先级顺序约束**  
   在本模型中 `priority` 只用于加权总拖期；总拖期、makespan 等目标不使用它。规则调度器才把 `priority` 用作平局项。

7. **把 `FEASIBLE` 当 `OPTIMAL`**  
   检查 `result.status`、`result.proven_optimal`、`solver_metadata["optimality_proven"]` 和 `relative_gap`。只有 `OPTIMAL` 才有最优性证明。测试里对 case1/FT06/MK01/case2 断言的是 `optimal`，但生产运行时若时间不够，返回 `feasible` 是正常的，不能对外宣称最优。

8. **`UNKNOWN` 时误以为不可行**  
   当前代码在 `UNKNOWN` 时抛 `SolverError`。它可能是找不到可行解，也可能是时间限制/搜索未完成；应先检查时间限制、horizon、模型可行性、是否 `MODEL_INVALID`，再考虑实例本身不可行。

9. **目标值不用指标重算**  
   本代码用提取排程后 `compute_metrics` 重算目标值。调试时若 `solver.ObjectiveValue()` 与 `result.objective_value` 差异很大，通常说明设备选择/时间提取或模型约束有问题，应优先检查模型和提取逻辑。

10. **多 worker 导致不可复现**  
   默认 `num_search_workers=1`；调大后线程调度会影响搜索顺序，即使固定 `random_seed` 也不一定得到完全相同的轨迹/排程。若需要可复现实验，保持 worker 数为 1，或记录实际参数并做多次统计。

11. **horizon 太小或太大**  
   太小：最优解可能超出上界，导致 `INFEASIBLE` 或错过可行解；太大：变量域宽、搜索变慢。`_safe_horizon` 给出安全上界，但不是紧界。改动数据（如增加大量停机）时要重新审查它是否仍覆盖所有可行排程。

12. **换型电路只在有正换型时建立**  
   如果 `setup_times` 全为 0，就不建 circuit，这是正确的；不要把 `has_setup=False` 误解为“没有换型族字段”，它只表示没有正换型间隔需要强制。

13. **case1 的 CP-SAT 解与规则解不是同一份**  
   两者都可以达到 makespan 10，但 CP-SAT 可能返回另一份最优排程。比较算法时比较目标值和可行性，不要硬编码某个工序顺序。

### 11.3 调试清单

- 先 `validate_schedule(instance, result.schedule)`；这是独立于 CP-SAT 的可行性检查；
- 看 `result.solver_metadata` 的 `status`、`optimality_proven`、`best_bound`、`relative_gap`、`wall_time_seconds`、`branches`、`conflicts`、`has_setup`；
- 用 `time_limit` 增大/缩小观察 `FEASIBLE`/`OPTIMAL`；
- 用 `log_search_progress=True` 看下界、最优目标和耗时；
- 对比 `use_hint=True/False`，确认 hint 的作用；
- 对小实例手工列出 `start/end` 检查设备重叠、release、setup、downtime；
- 如果某个约束总是被违反，先确认 `instance.constraints` 是否包含它、`has_setup` 是否为真、模型是否建立对应电路；
- 测试文件中的 case 断言可作为回归基准：`test_cpsat_case1_optimum_matches_brute_force`、`test_cpsat_ft06_and_mk01_known_optima`、`test_cpsat_handles_setup_downtime_and_flexibility`、`test_cpsat_tardiness_objective`。

---

## 12. 优缺点与适用场景

### 优点

- **精确**：给出可行性和证明最优的能力（在 `OPTIMAL` 时）；
- **约束表达直接**：柔性选机、换型、停机、释放时间、交期都能显式建模；
- **可验证**：模型变量与约束可逐条检查，结果可交给独立 validator；
- **信息丰富**：返回下界、gap、搜索统计和收敛历史；
- **目标统一**：makespan、总完工、总拖期、加权总拖期都在同一接口下切换；
- **可初始化**：能用规则 hint 加速，并可作为其他算法的比较基线；
- **无状态性**：确定性参数下（单 worker、固定 seed）可复现。

### 缺点

- **最坏指数时间**：大规模实例可能在时间限制内只能得到 `FEASIBLE` 或根本找不到解；
- **建模规模**：柔性变量与设备换型电路的弧数可能快速增长；
- **目标单一**：一次只优化一个目标；多目标需要额外处理；
- **模型越大越难调**：horizon、对称性、冗余约束都会影响性能；
- **不处理动态事件**：本模型是静态排程，没有故障/插单/在线重调度的事件逻辑（动态重调度需要另外冻结约束和重解）；
- **并非所有求解状态都可用**：`UNKNOWN`、`INFEASIBLE` 在代码层直接抛错，调用方需处理异常。

### 适用场景

- 小到中等规模、或规模虽大但时间限制宽松且有精确/证明需求的实例；
- 教学与算法基准验证；
- 需要显式处理换型、停机、释放日期、柔性设备的场景；
- 给启发式算法提供贪心初解（这里用 EDD hint）或做最优性对照；
- 作为“次优解可接受、但必须有可行性和下界信息”的生产排程候选。

不适合：需要严格秒级响应且实例很大、动态插单/故障频繁、或必须同时优化多个相互冲突目标的场景（后者需要多目标建模/分层优化，而非本文的单目标 CP-SAT 接口）。

---

## 13. 改进方向

以下为后续可考虑的扩展，**当前代码未实现**：

1. **更紧的时间上界**  
   用针对具体实例的调度上界、关键路径下界、总加工时间下界等构造更小的 `horizon`，减少整数变量域宽度与搜索空间。当前 `_safe_horizon` 是安全但偏松的。
2. **对称性消除**  
   对同构设备、同族工序、可互换的相同加工时间设备增加对称性破除约束，减少重复搜索。
3. **更强的有效不等式**  
   加入机器总负荷下界、工件总加工时间下界、release/downtime 相关下界、关键路径冗余约束等。
4. **更好的 hint**  
   当前 hint 固定用 EDD；可比较 5 个规则解或选择目标更好的规则解作为 hint（`best_dispatch_encoding` 已存在），也可以先跑一次快速启发式再作为 hint。需注意 hint 生成的成本。
5. **换型电路的建模优化**  
   如果每台设备上可加工工序很多，`O(k_m^2)` 的弧数可能很大；可评估稀疏化候选弧（基于时间窗/优先关系剪枝），但要保持严谨性。
6. **分层/字典序多目标**  
   先最小化 makespan，再在 makespan 最优的约束下最小化总完工时间等；或使用 epsilon-约束法。当前接口一次只接受一个 `Objective`。
7. **动态重调度扩展**  
   为已完成/在制工序添加冻结约束（固定设备、开始、结束），对故障停机窗口进行更新后重新求解。项目已有动态模块的入口，但需单独设计模型侧接口并测试，不能直接声称已支持。
8. **统计化实验**  
   对多个 seed 和不同 `num_search_workers` 记录 `status`、`gap`、运行时间、分支数，做分布统计而不是单次结果判断。
9. **预热与增量求解**  
   对相似实例复用模型结构或增量约束，减少重复建模成本；需要谨慎处理 CP-SAT 模型生命周期和可复现性。
10. **验证与调试工具化**  
   增加模型导出/检查、约束违例定位、目标-下界轨迹可视化；当前可通过 `log_search_progress` 和 `_SolutionCollector` 的 history 观测。

---

## 14. 分层练习题与参考答案

### 基础题

**题 1**：写出工序 `o` 的“恰好选一台设备”和“结束时间”约束的数学表达式。

**答案**：

$$
\sum_{m\in M_o}x_{o,m}=1,\qquad
C_o = S_o+\sum_{m\in M_o}p_{o,m}x_{o,m}
$$

其中 $x_{o,m}\in\{0,1\}$，$p_{o,m}$ 是工序在设备 `m` 上的加工时间。

**题 2**：为什么只对每台设备添加 `NoOverlap` 不能保证顺序相关换型？

**答案**：`NoOverlap` 只约束区间不能重叠。换型在本题口径中是相邻加工之间的**最小间隔**，不是加工区间；即使两道工序的加工区间没有重叠，它们的间隔也可能小于换型要求。因此需要 circuit（或等价的析取/成对先后约束）强制 `S_next >= C_prev + setup`。

**题 3**：`case1` 的 `_safe_horizon` 是多少？怎么算？

**答案**：$H=25$。总计最短/最大加工时间（每道工序只有一台设备，故最大即该值）为 24；最大释放时间、最大可用起始时间、最大停机结束时间均为 0；最大换型时间为 0；$N=9$，$(N+1)\times 0=0$；再加 1，得 24+1=25。

**题 4**：`status="feasible"` 与 `status="optimal"` 的区别是什么？`validate_schedule` 能验证最优性吗？

**答案**：`feasible` 只保证满足约束；`optimal` 表示求解器在模型和目标下证明了最优。`validate_schedule` 只检查硬约束和可行性，不计算/证明最优性；最优性要看求解器状态、目标和下界（`status`、`best_bound`、`relative_gap`），必要时用穷举等独立方法验证。

### 进阶题

**题 5**：对于没有交期的工件，拖期目标在代码中怎么处理？

**答案**：在 `TOTAL_TARDINESS` 和 `WEIGHTED_TARDINESS` 分支中，`if job.due_date is None: continue`，不创建该工件的拖期变量，也不计入目标。如果所有工件都没有交期，`tardiness_terms` 为空，代码 `model.Minimize(0)`。这与 `compute_metrics` 中只对 `due_date is not None` 的工件统计拖期一致。

**题 6**：在 `_add_setup_circuits` 中，`loop == assignment.Not()` 和 `depot_loop == has_any.Not()` 各解决什么问题？

**答案**：`assignment.Not()` 表示该工序没有被分到这台设备，设置其自环变量为 1，使 `AddCircuit` 可以把该节点作为“不访问”处理；`has_any` 表示这台设备上是否至少有一个被分配的可加工工序，当设备完全空闲（`has_any=0`）时允许 `depot` 自环，否则 depot 必须接入至少一个真实工序节点。

**题 7**：假设某次求解不是最优，目标值为 50，下界为 40，套用代码的公式，相对 gap 是多少？

**答案**：

$$
\text{gap}=\max\left(0,\frac{50-40}{\max(1,|50|)}\right)=\frac{10}{50}=0.2
$$

即相对 gap 为 0.2（20%）。这是推导示例，不是某次具体测试结果。

**题 8**：为什么 `CPSATScheduler.solve` 要自己调用 `decode` 生成 hint，而不是直接把 EDD 的 `os` 当作 hint？

**答案**：hint 需要给 CP-SAT 提供 `start`、`end` 和设备选择的具体值。只有 `os` 不足以知道工序的开始/结束时间和设备基因；先用 `decode` 把 `Encoding` 解码成完整 `Schedule`，再按工序取 `entry.start/end/machine_id`，才能给 `starts[index]`、`ends[index]` 和 `assignments[(index, machine_id)]` 加 hint。

### 挑战题

**题 9**：为什么 `S_{后} >= C_{前}` 只约束相邻工序就足够，而不需要给所有工序对加先后约束？

**答案**：每个工件是一个线性工序序列；相邻工序的先后关系具有传递性：若 $S_{o_{k+1}}\ge C_{o_k}$ 且工序加工时间正，则 $S_{o_{k+2}}\ge C_{o_{k+1}}>S_{o_{k+1}}\ge C_{o_k}$，所以后续工序自然晚于所有前序。代码只需加相邻约束；对非链式工艺路线（并行分支）才需要额外处理。

**题 10**：若某台设备没有任何可加工工序，`_add_setup_circuits` 会怎么处理？为什么？

**答案**：代码 `by_machine.get(machine.id); if not indices: continue` 会跳过该设备，不建立 circuit。因为该设备永远不会被安排工序，也就没有顺序或换型间隔需要强制；给它建电路会引入无意义的节点/自环。`NoOverlap` 方面，如果它也没有停机区间，`machine_intervals[machine.id]` 为空时也不会加 `AddNoOverlap`。

**题 11**：将换型错误地建模成“单独的加工任务”会带来哪些不一致？如果确实想采用“换型占用设备”的业务口径，应该同步改哪些模块？

**答案**：当前口径下换型不是 `ScheduleEntry`，也不是 `total_processing_time` 的组成；如果单独建成任务，会改变 makespan/设备占用/等待时间等指标，还会与 `decode` 的 `find_start`（只让加工避开停机）和 `validate_schedule` 的 `SETUP_VIOLATION` 检查口径冲突。若业务确实要求换型占用设备，必须同步修改：`decode` 的换型时间处理、`validator` 的换型/占用检查、`metrics` 的计算口径、`CP-SAT` 模型（把换型建成区间/占机任务并处理与停机的交互）以及相关测试；并明确与分析/展示端的口径。

**题 12**：解释 `UNKNOWN`、`INFEASIBLE`、`MODEL_INVALID` 的区别，并说明当前代码为什么直接抛 `SolverError`。

**答案**：`INFEASIBLE` 表示求解器已证明在该模型下不存在可行解；`MODEL_INVALID` 表示模型本身不合法（建模错误）；`UNKNOWN` 表示求解器在时间/搜索结束等情况下未能确定可行或不可行（可能已有可行解，也可能没有）。当前代码没有返回“未完成/不可用”的结果类型，而是统一抛出 `SolverError`，避免调用方把未确认的结果当作可行解使用；调试时应检查时间限制、模型约束、hint 和状态。若未来要支持“返回当前可行解但未证明最优”，需要扩展结果状态与调用方逻辑。
