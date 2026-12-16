# SmartSched 研究路线图

> 本文件描述的是**未来可以开展的研究方向**，不是已经取得的成果。当前版本已实现的基础能力见 [`PROGRESS.md`](docs/project/PROGRESS.md) 与 `README_CN.md`；文中没有完成的模块会明确标注“未实现”。

## 0. 从当前版本出发

当前已经具备：

- 统一 `Instance`、统一 `SolveResult` 与 `BaseScheduler` 接口；
- JSSP、FJSP、释放时间、顺序相关换型、机器停机窗口；
- FCFS/SPT/LPT/EDD/MWKR、CP-SAT、GA、SA、TS、NSGA-II、Hybrid GA+TS；
- 独立于求解器的可行性验证器与工业工程指标；
- 固定种子实验、公开基准、原始结果 CSV 与 summary；
- 动态滚动重排的基础函数与界面；
- 中文教学文档和独立 `learning/` 示例。

尚未实现、也不应在论文/简历中描述为已完成的部分：

- 随机故障、随机返工/报废、连续时间随机事件的过程仿真；
- 真实能耗模型、碳排放核算与外部能源数据接口；
- 多工厂运输与协同机制；
- 强化学习/图神经网络策略训练；
- 与 MES/SCADA/数字孪生平台的实时接口；
- 云制造的多租户、安全与服务 QoS 机制。

## 1. 调研结论如何转化为研究问题

项目前期调研（见 `docs/research.md`）表明：公开社区里，约束规划库、求解器和基准数据比较成熟，但从“可信结果”到“可解释工程系统”之间仍有明显的教学和验证缺口。因此，本项目适合从以下三条主线推进：

```mermaid
flowchart TD
    A[稳定可验证的调度核心] --> B[算法与问题扩展]
    A --> C[动态/在线决策]
    A --> D[多目标与绿色制造]
    B --> B1[改进 GA/局部搜索]
    B --> B2[图网络/学习型调度]
    C --> C1[故障与插单]
    C --> C2[数字孪生/人机协同]
    D --> D1[能耗与交期权衡]
    D --> D2[多工厂/云制造]
```

任何新方向都应先回答：新增了哪些状态、动作、约束和目标？如何验证？和已有方法的共同时间预算是否一致？如果这些问题答不清，不应先做界面。

## 2. 方向一：面向 FJSP 的改进遗传算法与混合局部搜索

### 研究背景

标准 GA 的全局探索能力强，但在 FJSP 中容易出现早熟、机器基因修复不当、局部搜索弱的问题。FJSP 同时包含机器分配与工序排序两个耦合子问题，随机交换很容易破坏有效机器顺序。

### 需要学习

- 遗传算法、锦标赛选择、种群多样性、早熟判断；
- 关键路径、关键块、邻域结构（N1–N5 或局部移动）；
- NSGA-II 的非支配排序和拥挤距离（用于多目标扩展）；
- 统计实验设计：重复、置信区间、非参数检验。

### 可能的算法

- 关键路径驱动的邻域 + 机器重分配；
- GA 与禁忌搜索/变邻域搜索的 Memetic 融合；
- 双种群或分层种群；
- 自适应交叉/变异概率；
- 与 CP-SAT 的 matheuristic 组合（小规模精确，大规模启发式）。

### 需要扩展的模块

- `smartsched/scheduling/ga.py`：位置无关的机器基因、关键路径提取、混合局部搜索；
- `smartsched/scheduling/ts.py`：关键块交换邻域；
- `smartsched/scheduling/hybrid.py`：时间分配、信息交换；
- `smartsched/experiments.py`：新算法参数扫描、统计检验；
- 新指标：种群多样性、最优值到达时间、方差。

### 实验设计

使用 FJSP 的 MK 系列和自主生成实例；固定相同时间预算；每个算法 5–30 个种子；报告最优、均值、标准差、相对 BKS 偏差和运行时；对配对种子使用 Wilcoxon 符号秩检验；做参数敏感性分析；同时报告未证明最优的声明。

### 真实参考文献

- Li, X., & Gao, L. (2016). An effective hybrid genetic algorithm and tabu search for flexible job shop scheduling problem. *International Journal of Production Economics*, 174, 93–110.（混合 GA+TS 的经典思路；请以数据库检索结果核对卷期与 DOI。）
- Brandimarte, P. (1993). Routing and scheduling in a flexible job shop by tabu search. *Annals of Operations Research*, 41, 157–183.
- Deb, K., Pratap, A., Agarwal, S., & Meyarivan, T. (2002). A fast and elitist multiobjective genetic algorithm: NSGA-II. *IEEE Transactions on Evolutionary Computation*, 6(2), 182–197.

## 3. 方向二：设备故障下的动态调度

### 研究背景

静态 JSSP 的一个隐含假设是数据在调度时已知且不变。真实车间会出现故障、返修、插单、缺料、人员缺勤。当前实现只提供“冻结已开工 + 故障/插单后重排”的确定性滚动框架，尚未处理随机故障分布与策略性能评估。

### 需要学习

- 滚动时域、事件驱动仿真、离散事件系统；
- 随机过程（故障间隔分布、修复时间分布）；
- 重调度策略（完全重调度、局部修复、右移、周期性重调度）；
- 在线评价指标：稳定性、偏差、服务率、拖期变化。

### 可能的算法

- 基于模拟的最优/启发式选择；
- 事件驱动的重调度策略；
- 鲁棒优化/机会约束（故障窗口不确定）；
- 将当前 CP-SAT 和启发式作为 rolling-horizon oracle。

### 需要扩展的模块

- 新建 `smartsched/simulation.py`：时钟、事件队列、故障生成、在制状态机；
- 扩展 `dynamic.py`：多次决策、事件历史、返工、报废、缺料；
- 扩展模型：`UnavailableInterval.reason` 之外的不确定性字段；
- 实验模块：策略对比、场景树/蒙特卡洛、稳定性指标。

### 实验设计

构造故障率、修复时长、插单率不同的场景；每个场景多次蒙特卡洛重复；比较完全重调度、局部修复、静态计划右移等策略；报告 makespan、拖期、计划稳定性（与上一版计划的工序/开工时间偏差）和准时率；明确决策者可见信息（在线 vs 离线）。

### 真实参考文献

- Ouelhadj, D., & Petrovic, S. (2009). A survey of dynamic scheduling in manufacturing systems. *Journal of Scheduling*, 12, 417–431.
- Zhang, C. et al. (2020). Learning to dispatch for job shop scheduling via deep reinforcement learning. *Advances in Neural Information Processing Systems*, 33.

## 4. 方向三：面向绿色制造的低碳生产调度

### 研究背景

设备能耗并不只由加工时间决定：待机、启动、空转、峰值功率、分时电价都会影响成本与碳排放。当前版本的指标没有能量字段，因此不能声称“绿色调度”。

### 需要学习

- 设备功率模型、待机能耗、加工能耗；
- 碳排放因子、分时电价、生产配额；
- 多目标优化、Pareto 前沿、归一化与权衡分析；
- 数据采集与测量误差。

### 可能的算法

- 能耗感知的调度规则；
- 多目标 GA/NSGA-II（makespan、拖期、能耗）；
- CP-SAT 的线性化能耗目标；
- 鲁棒/随机能耗模型；
- 将能耗与分时电价结合。

### 需要扩展的模块

- `models.Machine`：功率状态与能耗参数；
- `metrics.py`：总能耗、待机能耗、碳排放、能源成本；
- `cpsat.py`：能耗目标与线性化；
- `visualization.py`：能耗 vs makespan 的 Pareto 图；
- 数据导入：电表/传感器时间序列。

### 实验设计

先使用公开或自建的功率参数；说明哪些是实测、哪些是假设；比较不考虑能耗与考虑能耗的解；报告 Pareto 前沿和相对偏差；做参数敏感性分析；不能把功率假设包装成实测结果。

### 真实参考文献

- Gahm, C., Denz, F., Dirr, M., & Tuma, A. (2016). Energy-efficient scheduling in manufacturing companies: A review and research framework. *European Journal of Operational Research*, 248(3), 744–757.
- Deb, K., et al. (2002). NSGA-II. *IEEE TEVC*, 6(2), 182–197.

## 5. 方向四：能耗与交货期的多目标优化

### 研究背景

交期、拖期、能耗和成本往往冲突。当前 NSGA-II 已提供双目标框架（默认 makespan 与总拖期），但尚未接入能耗，也没有为管理者提供偏好选择/约束法。

### 需要学习

- 多目标优化定义、支配关系、Pareto 集；
- ε-约束法、加权和、TOPSIS/AHP 等偏好表达（仅作为工具，不伪装成客观真理）；
- 超体积（hypervolume）、IGD、前沿覆盖；
- 多目标实验的重复与统计。

### 可能的算法

- NSGA-II/NSGA-III、MOEA/D、SPEA2；
- 多目标局部搜索；
- ε-约束 CP-SAT（小规模）；
- 交互式偏好学习。

### 需要扩展的模块

- `nsga2.py`：任意目标集合、约束处理、超体积计算；
- `metrics.py`：能耗/成本目标；
- `experiments.py`：多目标评价指标；
- `visualization.py`：三维前沿、交互选择、reference point。

### 实验设计

在相同实例上比较算法，报告超体积、IGD、前沿点数、运行时间、重复间稳定性；不要只比较“最小 makespan”；给出一个管理者可以解释的选择过程。

### 真实参考文献

- Deb et al. (2002). NSGA-II.
- Gahm et al. (2016). Energy-efficient scheduling.

## 6. 方向五：基于数字孪生的生产调度

### 研究背景

数字孪生强调物理车间与虚拟模型的双向同步。当前项目的“动态”是离线数据上的滚动计算，不是实时孪生；没有传感器接口、时钟同步、状态估计与校准。

### 需要学习

- 数字孪生参考架构（物理层、数据层、模型层、服务层）；
- 实时事件流、消息队列、状态机、时钟与时间戳；
- 模型校准、传感器噪声、数据缺失；
- 仿真与优化联合（simulation-optimization）。

### 可能的算法

- 事件驱动的在线重调度；
- 模型预测控制式滚动优化；
- 数字孪生状态估计（卡尔曼/粒子滤波）；
- 离线仿真 + 在线校正。

### 需要扩展的模块

- 新增仿真内核与时钟；
- MQTT/OPC UA 适配层（可选依赖，不应污染核心包）；
- 事件溯源（event sourcing）与可重放日志；
- 时序数据库；
- `dynamic.py` 的多事件版本。

### 实验设计

使用合成或公开事件流；比较“有孪生反馈”和“周期人工更新”的策略；报告状态误差、更新延迟、决策质量、系统可用性；强调研究测试环境不是实际工厂部署。

### 真实参考文献

- Tao, F., Zhang, H., Liu, A., & Nee, A. Y. C. (2019). Digital twin in industry: State-of-the-art. *IEEE Transactions on Industrial Informatics*, 15(4), 2405–2415. DOI: 10.1109/TII.2018.2873186.

## 7. 方向六：多工厂协同生产调度

### 研究背景

本项目的实例只有单一工厂和一组机器。多工厂场景需要决定订单分配到哪个工厂、跨厂运输、工厂之间能力差异、共享产能与信息不对称。

### 需要学习

- 分布式/多厂调度、运输约束、主从/分布式优化；
- 分解算法（拉格朗日松弛、Benders、ADMM）；
- 多智能体协商、拍卖；
- 隐私与信息共享激励。

### 可能的算法

- 集中式 CP-SAT/混合整数规划（小规模）；
- 层级调度（工厂间分配 + 厂内调度）；
- 分布式拍卖/协商；
- 多工厂 GA 与协同进化。

### 需要扩展的模块

- `Instance`：工厂/地点、运输时长、跨厂能力；
- 新问题类：`MultiFactoryInstance`；
- 分布式协调器；
- 新目标：总成本、总完工、跨厂拖期、碳排放。

### 实验设计

构造不同工厂能力/距离的场景；比较集中式、层级式和分布式方法；测量信息交换量、隐私损失、通信延迟；不要将小规模集中式最优误称为分布式最优。

### 真实参考文献

- Naderi, B., & Ruiz, R. (2010). The distributed permutation flowshop scheduling problem. *Computers & Operations Research*, 37(4), 754–768.
- Framinan, J. M., Leisten, R., & Ruiz, R. (2014). *Manufacturing Scheduling Systems: An Integrated View on Models, Methods and Tools*. Springer.

## 8. 方向七：基于强化学习的智能调度

### 研究背景

强化学习可在不需要手工规则的情况下学习调度策略，但训练成本高、泛化难、可解释性弱。当前项目**没有**RL实现；如果直接宣称“智能调度”，会违背本项目的诚实性底线。

### 需要学习

- MDP、策略梯度、DQN、actor-critic、PPO；
- 车间调度环境建模（状态、动作、奖励、episode）；
- 动作掩码、约束满足、图表示；
- 训练稳定性、评估协议、跨规模泛化；
- 与 OR-Tools 作为上界的公平比较。

### 可能的算法

- 指针网络/图神经网络 + PPO；
- 模仿学习（用 CP-SAT/规则生成示范）；
- 分层 RL（选择规则/选择工序/选择机器）；
- 离线 RL。

### 需要扩展的模块

- `smartsched/envs/`：调度环境；
- 动作掩码与现有编码/解码器复用；
- 训练/推理分离、模型版本管理；
- `experiments.py`：RL 的种子、训练曲线、推理时间、泛化测试。

### 实验设计

至少比较：规则、GA/SA/TS、CP-SAT 小规模最优、RL；报告训练预算、总计算预算、推理时间、跨实例规模泛化、失败率；不把在训练分布上的结果当作通用能力；对未见实例使用固定测试集。

### 真实参考文献

- Zhang, C., Song, W., Cao, Z., Zhang, J., Tan, P. S., & Xu, C. (2020). Learning to dispatch for job shop scheduling via deep reinforcement learning. *NeurIPS 33*.
- Gasse, M., Chételat, D., Ferroni, N., Charlin, L., & Lodi, A. (2019). Exact combinatorial optimization with graph convolutional neural networks. *NeurIPS 32*.

## 9. 方向八：图神经网络与组合优化

### 研究背景

调度问题天然可以表示成析取图、工序图和机器图。GNN 可以学习结构与约束，但训练数据、泛化、推理与约束可行性是主要难点。

### 需要学习

- 图表示学习、消息传递、图卷积/GAT/GIN；
- 析取图与关键路径；
- 监督学习、强化学习、对偶/启发式学习；
- 规模外推、分布外测试；
- 约束可行性与解码器修复。

### 可能的算法

- GNN 状态编码 + 策略/价值网络；
- GNN 预测邻域/分支优先级，结合 CP-SAT 或局部搜索；
- 图注意力用于机器-工序匹配；
- 图生成/图对比学习。

### 需要扩展的模块

- 图导出器（从 `Instance` 到 PyG/DGL 图）；
- GNN 训练脚本与模型卡；
- 推理时动作掩码与解码器；
- 统一的 cross-scale benchmark；
- 模型可解释性可视化。

### 实验设计

必须区分训练集/验证集/测试集；报告模型参数量、训练时间、推理时间、失败率和可行性；与 CP-SAT/GA 在相同硬件和时间预算下比较；关注跨规模外推，而不是只报训练集。

### 真实参考文献

- Gasse et al. (2019). Exact combinatorial optimization with graph convolutional neural networks.
- Zhang et al. (2020). Learning to dispatch...

## 10. 方向九：人机协同制造资源调度

### 研究背景

当前模型只有机器，操作工人被抽象掉。实际工厂存在技能等级、班次、疲劳、并行作业限制、人机协同装配和安全约束。

### 需要学习

- 多资源约束调度；
- 技能矩阵、班次、休息、疲劳模型；
- 人因工程、安全与 ergonomics；
- 任务分配与人机协作政策；
- 人机交互中的信任与可解释性。

### 可能的算法

- 资源扩展的 CP-SAT（机器 + 工人）；
- 带技能约束的 GA/NSGA-II；
- 人机协作任务分配；
- 人在环路的重调度。

### 需要扩展的模块

- `models`：`Worker`、技能、班次、休息；
- 资源类型与能力约束；
- 可视化：人员和设备的时间线；
- 动态事件：请假、受伤、培训；
- 评价：人机负荷、等待、安全违规。

### 实验设计

构造技能/班次场景；比较不考虑人因、考虑技能、考虑疲劳的结果；报告人机冲突、利用率、等待、公平性；任何安全约束必须是硬约束，不能有可被忽略的软约束。

### 真实参考文献

- Ajoudani, A., Zanchettin, A. M., Ivaldi, S., Albu-Schäffer, A., Kosuge, K., & Khatib, O. (2018). Progress and prospects of the human–robot collaboration. *Autonomous Robots*, 42(5), 957–975.
- Ouelhadj & Petrovic (2009). Dynamic scheduling survey.

## 11. 方向十：云制造环境下的分布式调度

### 研究背景

云制造把制造资源作为服务，订单在多个服务提供方之间分配。挑战包括服务发现、QoS、信任、隐私、动态能力和跨组织协调。

### 需要学习

- 云制造参考架构、服务组合、QoS；
- 多租户/SaaS、访问控制、数据隔离；
- 分布式优化、博弈、拍卖；
- 通信延迟、故障和隐私。

### 可能的算法

- 服务匹配 + 分布式调度；
- 基于拍卖/合同网的任务分配；
- 联邦式优化（参数不离开组织）；
- 多目标 QoS 调度。

### 需要扩展的模块

- 服务目录与租户模型；
- 分布式执行层（不是核心包默认依赖）；
- 通信/延迟/失败仿真；
- 隐私与数据脱敏；
- 服务等级协议（SLA）约束。

### 实验设计

使用仿真云环境；比较集中式/分布式/联邦式方案；测量 makespan、QoS、通信开销、隐私损失、节点失败时的鲁棒性；不能将单机模拟说成真实跨组织部署。

### 真实参考文献

- Zhang, L., Luo, Y., Tao, F., Li, B. H., Ren, L., Zhang, X., Guo, H., Cheng, Y., Hu, A., & Liu, Y. (2014). Cloud manufacturing: A new manufacturing paradigm. *Enterprise Information Systems*, 8(2), 167–187.
- Tao, F., Zhang, L., Venkatesh, V. C., Luo, Y., & Cheng, Y. (2011). Cloud manufacturing: A computing and service-oriented manufacturing model. *Proceedings of the Institution of Mechanical Engineers, Part B*, 225(10), 1969–1976.

## 12. 研究工作的共同规范

1. **先定义问题，再写算法。** 明确新增变量、约束、目标和不可忽略的假设。
2. **先验证，再比较。** 新算法必须通过独立验证器；如果模型无法表达某约束，就不能在界面声称支持。
3. **统一预算。** 比较算法时统一时间、实例、目标、种子和硬件；记录未证明最优。
4. **保留失败。** 失败运行和参数设置都要保存；不能只报告最好一次。
5. **可复现。** 实验配置、数据版本、硬件/软件版本、随机种子和代码 commit 一起记录。
6. **诚实引用。** 只写实际读过的论文、真实的链接和数据来源；不确定的 DOI 不写。
7. **工程与论文分开。** 工程实现、教学解释和研究假设不能混在一起；未实现的模块应标为“计划”。

## 13. 近期建议的顺序

若目标是考研复试/科研入门，建议按以下顺序：

1. 先把 `docs/06`–`docs/12` 读通，能独立重写 case1 的 CP-SAT 与 GA；
2. 用 `docs/15` 的方法复现 FT06/MK01 的小规模对比；
3. 给 GA 加一个可解释的局部搜索，并用统计检验验证（方向一）；
4. 做多事件、多次决策的动态仿真（方向二）；
5. 若仍对学习型调度感兴趣，再进入 RL/GNN；不要在动态仿真和数据规范尚不稳定时先训练模型；
6. 最后才考虑数字孪生、云制造等系统级扩展。
