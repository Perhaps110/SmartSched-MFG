# SmartSched 前期调研

> 调研时间：2026-12-15。本文只记录实际查阅过的仓库、许可证页面、公开文档和公开基准元数据。许可证信息以各仓库当前页面为准；若上游后续修改许可证，请重新核对。本文不等于法律意见。

## 1. 调研问题

SmartSched 面向多品种、小批量离散制造车间，需要同时回答四件事：

1. JSSP/FJSP 的算法核心如何做到统一接口、可验证、可复现；
2. 标准基准实例和已知最优值从哪里合法获取；
3. 生产计划/APS 软件的界面与数据组织方式有哪些可借鉴之处；
4. 已有公开项目做到哪一步，本项目应避免重复造轮子，又应补上哪些工程和教学缺口。

## 2. 公开项目与资料

### 2.1 PyJobShop

- 仓库：<https://github.com/PyJobShop/PyJobShop>
- 许可证：MIT（仓库 README 徽章与 GitHub 仓库元数据一致）。
- 论文：Lan, L., & Berkhout, J. (2025). *PyJobShop: Solving scheduling problems with constraint programming in Python*. arXiv:2502.13483. <https://arxiv.org/abs/2502.13483>
- 功能：用 Python 约束规划求解 JSSP/FJSP、资源约束项目调度等，支持将问题交给 OR-Tools CP-SAT/CPO 等后端；提供实例对象、约束建模、基准和测试。
- 架构观察：问题对象与求解器后端分离，测试和基准目录独立，适合研究复现。
- 优势：问题建模抽象清晰；许可证宽松；论文与代码相互对应；约束规划建模比从零调用底层变量更易读。
- 不足/边界：定位是调度建模库，不是端到端 APS 系统；不含本项目要求的面向教学的 Streamlit 工作台、工业工程指标解释、独立验证器、动态滚动重排界面和中文学习材料。它不能替代本项目对“可解释性”和“教学性”的要求。
- 值得借鉴：统一的问题描述、可切换求解后端、以真实公开基准做测试。SmartSched 没有直接复制它的代码；它的存在帮助确认“实例对象”和“算法对象”分离是合理路线。

### 2.2 Google OR-Tools（含 CP-SAT 作业车间示例）

- 仓库：<https://github.com/google/or-tools>
- 许可证：Apache-2.0。
- 官方示例：<https://developers.google.com/optimization/scheduling/job_shop>，官方 CP-SAT 文档：<https://developers.google.com/optimization/cp/cp_solver>。
- 功能：CP-SAT 约束规划求解器、区间变量、NoOverlap、目标最小化；作业车间示例给出 start/end、机器选择、job 先后约束和 makespan 目标。
- 架构观察：OR-Tools 提供的是通用建模原语，问题语义、数据验证、指标、实验记录和界面必须由应用层负责。
- 优势：Apache-2.0；求解能力强；可通过状态和上下界区分“找到可行解”和“证明最优”；Python API 成熟。
- 不足/边界：官方 jobshop 示例不覆盖顺序相关换型、计划停机、动态事件、独立验证与工业工程指标体系；如果只照搬示例，很容易出现“界面说支持约束，但模型漏掉约束”的欺骗性功能。顺序相关换型需要额外的事件/顺序建模，本项目用每台设备一个 circuit 来显式处理。 
- 值得借鉴：明确的 start/end/interval 变量语义、NoOverlap、由求解器返回真实状态与上下界；本项目 CP-SAT 模型对这些元素做了面向教学的重写，并保留测试。

### 2.3 FJSPLIB

- 仓库：<https://github.com/PyJobShop/FJSPLIB>
- 许可证：MIT。
- 功能：读写柔性作业车间实例的 Python 包，给出 FJSPLIB 文本格式。
- 架构观察：专注“实例 I/O”，不负责求解；这验证了 SmartSched 将 `Instance`、数据导入和求解器分开的设计。
- 优势：许可证宽松；格式简单；便于与外部研究交换数据。
- 不足/边界：解析器本身不提供最优值验证、求解、工业指标或界面；FJSPLIB 格式对换型等扩展并不完备（其 README 也说明扩展格式未完全定义）。
- 值得借鉴：支持外部文本格式，避免“只能在本项目内使用”的数据孤岛。SmartSched 另外支持 ScheduleOpt JSON、经典 JSP 文本和 FJSPLIB 文本，核心模型仍由本项目定义。

### 2.4 ScheduleOpt/benchmarks

- 仓库：<https://github.com/ScheduleOpt/benchmarks>
- 许可证：CC-BY-SA-4.0（仓库根目录有 LICENSE，GitHub 元数据为 CC-BY-SA-4.0）。
- 内容：JSSP/FJSP 等调度实例集合、最优/已知最优上下界档案、不同求解器的基准结果。项目读取到的上游提交为 `68e5de6ecf1627425f3e3cbf896341aa053c4846`（2026-12-15 记录）。
- 优势：数据与文献来源链清晰；提供 `status=closed` 或上下界；同一套 BKS 可用于解释 relative deviation；许可证允许在遵守署名和相同方式共享的前提下再分发。
- 不足/边界：数据集规模很大，不适合将全部文件无差别塞进教学仓库；BKS 是基准元数据，不是本项目实验结果；不同实例族的难度差异很大，不能只跑最简单实例就宣布算法优越。
- 值得借鉴：记录来源提交、许可证、已知最优/最佳已知的区分，并在项目清单中保留引用。SmartSched 选取了 15 个代表性实例，原样保存于 `datasets/benchmarks/`，在 `manifest.json` 中记录来源和 BKS。

### 2.5 frePPLe

- 仓库：<https://github.com/frePPLe/frepple>
- 许可证：Community Edition 为 GNU AGPL-3.0-or-later；企业版需单独购买（仓库 README 明确说明）。
- 功能：开源先进计划与排程（APS）和供应链计划工具，公开资料显示其覆盖需求预测、库存/生产计划、按资源与约束排程等。
- 架构观察：大型 APS 项目把业务日历、物料、层级 BOM、计划约束和求解过程组织成完整业务模型；算法只是其中的一部分。
- 优势：真实 APS 功能覆盖面广，适合观察“计划表—约束—求解器—执行”的业务流程。
- 不足/边界：AGPL 许可对复制代码有较强传染性，不适合作为本项目的直接代码来源；项目体量大，初学者很难从它切入学习调度算法；目标用户与教学场景不同。
- 值得借鉴：计划工作台应围绕“计划版本、时间粒度、资源约束、可追溯的状态”组织；界面应服务决策而非展示装饰。SmartSched 只借鉴信息层级，不复制代码或品牌资产。

### 2.6 界面与交互参考资料（非代码复制）

这些资料用于研究信息层级、时间范围控制、筛选和图表可读性：

- Apache Superset，Apache-2.0：<https://superset.apache.org/>。借鉴点：筛选器与图表网格分离，顶部保留全局时间/范围控制，表格作为精确读数而不是装饰。
- Grafana，AGPL-3.0：<https://grafana.com/docs/grafana/latest/dashboards/>。借鉴点：时间范围选择、面板网格和告警语义，让数值与状态一眼可辨。
- Odoo Community，LGPL-3.0：<https://www.odoo.com/documentation/>。借鉴点：列表/表单/看板并存的业务信息组织，以及制造订单的追溯入口。

上述参考只用于界面信息架构和工业软件使用习惯调研；项目没有复制它们的代码、截图、字体或视觉资产。SmartSched 的界面采用独立的克制配色、表格优先和低装饰策略。

## 3. 对比总结

| 项目 | 主要定位 | 许可证 | 强项 | 对本项目的缺口/边界 | 借鉴 |
|---|---|---|---|---|---|
| PyJobShop | 调度约束规划建模库 | MIT | 抽象清晰、后端可切换、论文与代码对应 | 不是端到端 APS，也没有工业指标/中文教学/动态界面 | 实例-算法分离、基准测试 |
| OR-Tools CP-SAT | 通用约束优化求解器 | Apache-2.0 | 求解能力强、状态与上下界真实 | 需要应用层提供数据、约束扩展、指标、验证和 UI | interval/NoOverlap 语义、最优性状态 |
| FJSPLIB | FJSP 实例 I/O | MIT | 格式简单、便于交换 | 不求解、不验证、不覆盖扩展 | 标准文本格式和导入器 |
| ScheduleOpt/benchmarks | 公开基准与结果档案 | CC-BY-SA-4.0 | 来源/许可证清楚，含 BKS 与上下界 | 大规模实例不能无差别嵌入；需要解释相对偏差 | 来源清单、已知最优与最佳已知区分 |
| frePPLe | 开源 APS/供应链计划 | AGPL-3.0（社区版） | 真实 APS 业务流程完整 | 许可和体量不适合作为本项目代码来源，学习门槛高 | 计划工作台的信息组织 |

### 3.1 共同缺口与本项目的设计取向

- **算法实现不等于可信任结果。** 许多项目给出求解器或示例，但独立验证器、指标口径和实验 provenance（来源记录）往往由使用者自己补。SmartSched 把验证器放在求解器之外，并让它检查工序完整性、工艺顺序、设备冲突、不可用窗口、换型间隔和动态冻结。
- **算法能力必须显式声明。** 只用“参数里有很多选项”来暗示支持约束是不安全的。SmartSched 用 `Constraint` 集合和算法 `capabilities` 强制检查；算法没有显式建模的约束会报错而不是静默忽略。
- **UI 不应绑定算法。** 核心包 `smartsched` 不导入 Streamlit；界面只负责装配实例、参数和结果展示。这一点来自 PyJobShop/OR-Tools 的分层经验。
- **教学不是装饰。** 公开项目多面向研究者或工业用户；本项目把同一个 3×3 案例、数学定义、代码讲解和可运行示例结合起来，明确标注哪些是已实现、哪些只是研究路线。
- **真实结果是底线。** 所有性能对比来自实际运行；未证明最优的结果不标为最优。基准相对偏差在 `known_optimum`、`best_known` 和 `best_found_in_experiment` 三种参考类型下分别解释。

## 4. 公开基准与许可证

本项目内置 15 个来自 ScheduleOpt/benchmarks 的实例：

- JSSP：`ft06`、`ft10`、`ft20`、`la01`–`la05`、`ta01js`–`ta03js`
- FJSP：`mk01`–`mk04`

每个文件的原路径、上游 commit、许可证、参考类型和 BKS 值在 `datasets/benchmarks/manifest.json` 中记录。数据文件原样保存，未改写数值；项目代码使用 MIT，而数据文件继续遵循 CC-BY-SA-4.0，这一区分在 `datasets/benchmarks/README.md` 和顶层许可证说明中再次注明。

本次没有内置 JSPLIB 的全部实例，原因是其 GitHub 仓库当前没有可直接核实的顶层 LICENSE 文件；为避免对再分发权利作未经证实的声明，本项目只提供了 JSPLIB 文本格式的解析器，而没有把未核实许可的数据文件塞入仓库。这是有意做出的保守取舍，不是“数据越多越好”的取舍。

## 5. 文献线索（仅列可核实来源）

- Fisher, H. and Thompson, G. L. (1963). Probabilistic learning combinations of local job-shop scheduling rules. In Muth, J. F. and Thompson, G. L. (eds.), *Industrial Scheduling*. Prentice-Hall.（FT 实例来源的经典文献；不需要虚构 DOI。）
- Garey, M. R., Johnson, D. S. and Sethi, R. (1976). The complexity of flowshop and jobshop scheduling. *Mathematics of Operations Research*, 1(2), 117–129.
- Lawrence, S. (1984). *Resource Constrained Project Scheduling: An Experimental Investigation of Heuristic Scheduling Techniques*. GSIA, Carnegie Mellon University.（LA 实例出处。）
- Taillard, E. (1993). Benchmarks for basic scheduling problems. *European Journal of Operational Research*, 64(2), 278–285.
- Brandimarte, P. (1993). Routing and scheduling in a flexible job shop by tabu search. *Annals of Operations Research*, 41, 157–183.
- Kirkpatrick, S., Gelatt, C. D. and Vecchi, M. P. (1983). Optimization by simulated annealing. *Science*, 220(4598), 671–680.
- Glover, F. (1989). Tabu search — Part I. *ORSA Journal on Computing*, 1(3), 190–206.
- Deb, K., Pratap, A., Agarwal, S. and Meyarivan, T. (2002). A fast and elitist multiobjective genetic algorithm: NSGA-II. *IEEE Transactions on Evolutionary Computation*, 6(2), 182–197.

这些文献是研究与教学的背景资料；本项目没有声称复现或改进其中某篇论文的全部实验。

## 6. 调研结论

SmartSched 的目标不是替代 PyJobShop、OR-Tools 或 frePPLe，而是补上一个更适合学习和研究入门的中层：

1. 有真实可验证的算法核心，而不是只有图表的壳；
2. 有独立的验证器和明确的约束能力边界；
3. 有标准基准、随机实例和真实实验流程；
4. 有面向本科生的中文解释与可运行示例；
5. 有能扩展 FJSP、动态调度、多目标、未来强化学习/图学习的清晰接口。

项目的后续工作应继续保持三条底线：不隐藏失败运行、不把启发式可行解叫作最优、不在算法忽略约束时仍把功能展示给用户。
