# 01 Python 基础知识

> **本文件学习目标**：掌握读懂 SmartSched 源码所需的最小 Python 知识：基本类型、控制流、函数、类、异常、日志和 pytest；能结合本项目的真实类与测试理解它们，而不是背语法大全。
>
> **前置知识**：会使用键盘和文件管理器即可。若完全没写过程序，建议边读边在 Python 交互环境或脚本中运行每一段示例；环境配置见 [02 项目环境与运行](./02_项目环境与运行.md)。已经会用 Python 的读者可以跳过示例，只看与项目代码对应的说明（例如“在本项目中看哪里”）。

本文中的代码示例默认在仓库根目录、已安装依赖后运行。文中引用的源码路径均相对仓库根目录。

## 1. 先认识“数据”和“操作”

程序可以粗略看成两部分：

- **数据**：用一个名字保存的信息，例如一个工件的编号、一道工序的加工时间；
- **操作**：对这些数据做判断、计算、循环，或调用函数完成工作。

### 1.1 基本类型

| 类型 | 例子 | 说明 |
|---|---|---|
| `int` | `3`、`0` | 整数。本项目的加工时间、开始时间、结束时间都用整数（默认单位是分钟），不使用小数时间 |
| `float` | `0.8`、`10.5` | 小数。利用率、平均流动时间、求解时间等常用 |
| `str` | `"M1"`、`"粗车"` | 字符串 |
| `bool` | `True`、`False` | 布尔值 |
| `None` | `None` | 表示“没有值”。例如某个工件没有交货期 |

典型写法：

```python
machine_id = "M1"
processing_time = 3
utilization = processing_time / 10
print(f"{machine_id} 的加工时间是 {processing_time}，利用率是 {utilization:.1%}")
```

`f"...{变量}..."` 叫 f-string，可以插入变量并控制格式；`:.1%` 表示按百分比显示并保留一位小数。CLI 中也有类似写法，例如 `smartsched/cli.py` 用 f-string 输出算法状态和目标值。

类型标注（type hint）只是帮助读代码的工具，不会在运行时强制检查类型。例如：

```python
def compute_metrics(instance: Instance, schedule: Schedule) -> Metrics:
    ...
```

表示输入是 `Instance` 和 `Schedule`，返回 `Metrics`。在项目的函数签名中，`str | None` 表示“字符串或 None”；`tuple[Operation, ...]` 表示“由若干 Operation 组成的元组”。

### 1.2 容器：把多个值组织起来

| 容器 | 特点 | 项目中的例子 |
|---|---|---|
| `list` | 有顺序，可以修改 | `test_metrics.py` 中用列表临时存放工序记录 |
| `tuple` | 有顺序，创建后不能修改 | `Job.operations`、`Schedule.entries` |
| `dict` | 键 → 值 | `Operation.processing_times`，例如 `{"M1": 3, "M2": 2}` |
| `set` | 不重复、无固定顺序，用来做集合运算 | 收集存在哪些约束特征、判断工序是否重复 |

常用操作：

```python
times = {"M1": 3, "M2": 2}
print(times["M1"])            # 3
print(times.get("M3", 0))     # 键不存在时返回 0，不报错

ops = [1, 2, 3]
print(len(ops), ops[0], ops[-1])
print(sum(ops), max(ops), min(ops))

# 列表推导式：对每个元素做同一件事，结果仍是列表
lengths = [len(job.operations) for job in instance.jobs]
```

如果不确定键是否存在，用 `.get()` 可以避免 `KeyError`。例如 `Instance.setup_time()` 使用 `self.setup_times.get((from_family, to_family), 0)`：没有为该换型对配置时间时按 0 处理。

字典的键必须是可哈希的。`Instance.setup_times` 使用 `(from_family, to_family)` 这样的**元组**作为键，因为元组不可变，所以可以当作键；列表不可以。

### 1.3 `from __future__ import annotations`

项目每个文件开头常见：

```python
from __future__ import annotations
```

它让类型标注在需要时才解析，便于在类型标注中写较新的写法（例如 `str | None`），也减少循环导入问题。初学时不需要深究，知道这行不是普通逻辑代码即可。

## 2. 条件与循环

### 2.1 `if`：让程序做选择

```python
def tardiness(completion: int, due_date: int | None) -> int:
    if due_date is None:
        return 0
    return max(0, completion - due_date)
```

规则：

- `if` 后面是条件，条件为真才执行缩进块；
- `None` 要用 `is None` 判断，而不是 `== None`；
- `max(0, ...)` 保证拖延时间不会是负数：提前完成时拖期为 0。

项目中的 `compute_metrics()` 就是逐个工件检查 `due_date is not None`，再计算 `max(0, completion - job.due_date)` 并累加到总拖期、加权拖期。没有交货期的工件不参与拖期统计，这一点会影响 `on_time_rate`，阅读指标时要记住。

### 2.2 `for`：重复处理

```python
total_processing = 0
for op in instance.operations:
    total_processing += op.min_duration
print(total_processing)
```

常用的还有：

- `zip(a, b)`：把两个序列按位置配对。例如 `validator.py` 用 `zip(rows, rows[1:])` 比较设备上相邻两道工序。
- `range(n)`：生成 `0, 1, ..., n-1`。例如工序序号从 0 连续递增。
- `any(...)` / `all(...)`：判断“是否至少一个满足” / “是否全部满足”。例如 `Instance.constraints` 用 `any(...)` 判断是否存在柔性设备、换型或停机。
- `enumerate(...)`：同时拿到序号和元素。`cases.py` 用它给工序设置序号。

### 2.3 生成器表达式

有时不先创建完整列表，而是边算边取：

```python
makespan = max(entry.end for entry in schedule.entries)
```

这是 `Schedule.makespan` 的核心写法。`entry.end for entry in ...` 叫生成器表达式，它把 `Schedule.entries` 中每道工序的结束时间交给 `max()`。在 `metrics.py` 中还能看到 `max((entry.end for entry in self.entries), default=0)` 这样的写法；`default=0` 表示序列为空时返回 0，避免空列表报错。

## 3. 函数

### 3.1 定义、参数和返回值

```python
def setup_time(self, from_family: str, to_family: str) -> int:
    """Return the required changeover gap between two operation families."""
    return int(self.setup_times.get((from_family, to_family), 0))
```

这是 `Instance.setup_time()` 的简化阅读方式。`def` 开始定义函数，括号内是参数，`-> int` 是返回类型标注。函数内的 `return` 把结果交回调用者。

### 3.2 默认参数与关键字参数

```python
def solve(
    self,
    instance: Instance,
    *,
    objective: Objective = Objective.MAKESPAN,
    time_limit: float = 10.0,
    seed: int | None = None,
    **parameters,
) -> SolveResult:
    ...
```

这是 `BaseScheduler.solve()` 的签名，几个要点：

- `objective=...` 有默认值，调用时可以不写；
- 单独一个 `*` 表示它后面的参数必须按“参数名=值”的方式传，称为关键字参数；
- `**parameters` 收集额外命名的参数，供不同算法使用；
- `time_limit` 默认 10 秒；算法会用它限制搜索时间，但不同算法的参数含义需要看各自实现。

调用时：

```python
result = algorithm.solve(instance, objective=Objective.MAKESPAN, time_limit=5, seed=0)
```

因为 `solve` 里有关键字参数分隔，`algorithm.solve(instance, 5)` 这种把 5 当作第二个位置参数的写法会报错，应写 `time_limit=5`。

### 3.3 文档字符串和注释

项目函数开头的三引号文本是**文档字符串（docstring）**，通常说明用途、参数和约定。例如：

- `metrics.py` 开头写清了加工时间、等待时间、流动时间、完工时间和拖期的定义；
- `validator.py` 开头说明验证器故意不调用解码器或算法，以保持独立；
- `cpsat.py` 开头概述模型结构。

阅读源码时，先看模块文档字符串和函数文档字符串，常常比逐行看代码更快理解设计意图。

## 4. 类与数据模型

### 4.1 类是什么

类把“数据”和“操作”合在一起。一个 `Operation` 对象保存工序编号、所属工件、序号、名称、各设备上的加工时间和换型族；它还提供“可加工设备”“最小加工时间”等属性。

实例化：

```python
from smartsched.models import Operation

op = Operation(
    id="J1-00",
    job_id="J1",
    sequence=0,
    name="粗车",
    processing_times={"M1": 3},
)
print(op.eligible_machines)  # ('M1',)
print(op.duration("M1"))     # 3
print(op.min_duration)       # 3
```

`Operation.duration()` 在设备不合法时会抛出 `InstanceError`，而不是返回 0；这体现“错误数据应明确失败”。

### 4.2 属性（property）

```python
@property
def makespan(self) -> int:
    return max((entry.end for entry in self.entries), default=0)
```

`Schedule.makespan` 不是保存下来的字段，而是每次访问时计算出来的属性。这样不会出现“修改了 entries，但缓存的 makespan 忘记更新”的问题。项目中还有 `Job.operation_ids`、`Instance.constraints`、`Schedule.by_machine()` 等方法。

### 4.3 `dataclass`：快速定义数据类

项目大量使用：

```python
@dataclass(frozen=True, slots=True)
class UnavailableInterval:
    start: int
    end: int
    reason: str = ""
```

各参数含义：

- `@dataclass` 自动生成 `__init__`、`__repr__`、比较方法等；
- `frozen=True` 让字段创建后不可直接修改，避免一个排程对象被别处意外改掉；
- `slots=True` 限制对象动态添加字段，并减少内存占用；
- 字段的默认值写在类型后面，例如 `reason: str = ""`。

因为对象不可变，验证逻辑写在 `__post_init__()` 中：对象创建后立即检查。例如 `UnavailableInterval` 检查开始时间非负、结束时间晚于开始时间。数据不满足约束时，项目宁可立即抛出 `InstanceError`，也不让错误传播到指标计算或 CP-SAT。

注意：`Operation` 的 `processing_times` 从输入字典转成了 `MappingProxyType`，这是“只读视图”，防止调用者绕过 `frozen=True` 修改内部字典。

### 4.4 枚举：只允许有限取值

```python
class Objective(str, Enum):
    MAKESPAN = "makespan"
    TOTAL_COMPLETION = "total_completion_time"
    TOTAL_TARDINESS = "total_tardiness"
    WEIGHTED_TARDINESS = "weighted_tardiness"
```

枚举让目标函数只能是这几个值之一。`Objective.MAKESPAN.value` 得到 `"makespan"`，常用于写入 JSON；`Objective.MAKESPAN.label_zh` 得到中文标签。CLI 的 `--objective` 直接使用这些 value 作为可选项。对应地，`Constraint` 枚举列出了当前支持的四类硬约束：柔性机器、顺序相关换型、设备可用性、工件释放时间。

### 4.5 继承与抽象基类

单目标算法都从 `BaseScheduler` 继承，并实现 `solve()`（多目标 NSGA-II 是单独的接口，见下文）：

```python
class BaseScheduler(ABC):
    name: ClassVar[str] = "base"
    capabilities: ClassVar[frozenset[Constraint]] = frozenset()

    @abstractmethod
    def solve(self, instance, *, objective=..., time_limit=10.0, seed=None, **parameters):
        ...
```

`ABC` 是抽象基类；带 `@abstractmethod` 的方法必须在子类中实现，否则子类不能实例化。`ClassVar` 表示这是“类级别的变量”，不是每个实例自己的字段。`capabilities` 是允许处理的约束集合，`assert_supported()` 会在求解前检查实例是否超出能力范围，避免算法默默忽略无法处理的约束。

项目中 `BaseScheduler` 的子类包括：`DispatchRuleScheduler`、`CPSATScheduler`、`GeneticAlgorithmScheduler`、`SimulatedAnnealingScheduler`、`TabuSearchScheduler`、`HybridGATScheduler`、`BruteForceScheduler`。`NSGA2Scheduler` 没有继承 `BaseScheduler`：它的 `solve()` 接收 `objectives` 参数并返回 `NSGAResult`，因为多目标的结果不是单个 `SolveResult`，而是 Pareto 前沿及其历史记录。这也说明同一项目中的“统一接口”只适用于单目标算法；多目标算法需要自己的结果类型和调用方式。

### 4.6 在本项目中看哪里

- `smartsched/models.py`：数据类、`__post_init__`、只读视图、枚举；
- `smartsched/metrics.py`：`Metrics` 结果数据类和 `compute_metrics()`；
- `smartsched/results.py`：`SolveResult` 的统一字段和 `proven_optimal` 属性；
- `smartsched/scheduling/base.py`：接口和能力声明。

## 5. 模块与导入

项目按目录拆成模块，例如：

```python
from smartsched.cases import case1_instance
from smartsched.metrics import compute_metrics
from smartsched.scheduling.registry import create_algorithm
```

`smartsched.scheduling.registry` 表示从 `smartsched` 包的 `scheduling` 子包的 `registry` 模块导入。`smartsched/__init__.py` 只导出主要数据类；`models.py` 开头说明，调度核心依赖标准库和数据模型，不依赖界面库。顶层 `app.py` 则只导入 `smartsched.web.app` 的 `main()`，作为 Streamlit 入口。

项目已提供 `pyproject.toml`，推荐在虚拟环境中执行 `python -m pip install -e .`，这样任意目录的脚本都能导入 `smartsched`。若不安装，就需要在仓库根目录运行，或把仓库根目录加入 `PYTHONPATH`。测试还通过 `tests/conftest.py` 将仓库根目录插入 `sys.path`，让直接运行 pytest 时也能导入源码。环境细节见 02。

## 6. 异常处理

### 6.1 为什么需要异常

数据不合法、算法不支持某个约束、排程不可行，都属于“不能继续正常计算”的情况。项目不是返回一个看似正常的空结果，而是抛出领域异常：

```python
class SmartSchedError(Exception):
    """Base class for all project-specific errors."""

class InstanceError(SmartSchedError, ValueError):
    ...

class ScheduleValidationError(SmartSchedError):
    ...
```

继承关系说明：

- 所有项目异常继承 `SmartSchedError`；
- `InstanceError` 同时是 `ValueError`，所以既可按项目异常捕获，也可按通用值错误捕获；
- 另有 `UnsupportedConstraintError`、`DataFormatError`、`SolverError`、`EncodingError`。

### 6.2 抛出和捕获

```python
from smartsched.exceptions import InstanceError
from smartsched.models import Operation

try:
    op = Operation(
        id="J1-00",
        job_id="J1",
        sequence=0,
        name="粗车",
        processing_times={},
    )
except InstanceError as exc:
    print(f"输入数据有误：{exc}")
```

`Operation` 的 `__post_init__` 发现 `processing_times` 为空，会抛出 `InstanceError`，消息为“工序 J1-00 至少需要一台可加工设备。”。

项目中常用的写法是：

```python
try:
    return self.processing_times[machine_id]
except KeyError as exc:
    raise InstanceError(
        f"工序 {self.id} 不能在设备 {machine_id} 上加工。"
    ) from exc
```

`raise ... from exc` 保留原始异常作为原因，便于查清“因为找不到键，所以包装成领域异常”。CLI 的 `main()` 最后会捕获所有异常，把 `错误：异常类型: 消息` 打到标准错误并返回退出码 1；`_cmd_solve()` 在验证失败时打印前几条问题并返回退出码 1。`_cmd_pareto()` 则专门处理 NSGA-II。

### 6.3 捕获异常的原则

- 只捕获你能处理的异常；不要为了“程序不崩”而吞掉所有异常；
- 捕获后给出可行动的信息，例如哪个工序、哪台设备、哪条约束；
- 程序和测试常用异常是否出现来判断逻辑是否正确；例如 `tests/test_metrics.py` 用 `pytest.raises(ScheduleValidationError, match="不完整")` 检查不完整排程会被拒绝；
- 验证器故意采用“收集问题而不是第一次出错就停”的方式（`ValidationReport.issues`），方便一次看到多个冲突。

## 7. 日志（logging）

**当前仓库的调度核心没有调用 Python 标准库 `logging`；** CLI 使用 `print()` 输出结果，问题和异常通过自定义异常、验证报告和标准错误呈现。不要把下面的示例当成现有功能，它只是建议你在自己扩展项目时采用的最小日志写法。

```python
import logging

logger = logging.getLogger(__name__)

# 一般只在程序入口配置一次
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger.info("开始求解：%s", instance.name)
logger.warning("在时间限制内没有证明最优性")
```

与 `print()` 相比，`logging` 的优点是：

1. 可以按等级（`DEBUG`、`INFO`、`WARNING`、`ERROR`）过滤；
2. 能记录时间、模块名等上下文，便于长期运行和批量实验；
3. 可以输出到文件或控制台，而不必改动业务逻辑。

入门时记住三点就够了：用 `logging.getLogger(__name__)` 获取模块自己的 logger；在程序入口配置一次 `basicConfig`；占位符用 `logger.info("x=%s", x)` 而不是自己拼字符串。有些日志系统或 Streamlit 页面会捕获日志，因此不要把日志输出当成程序结果；结果应通过返回值、文件或明确的界面显示。

## 8. pytest 的最小用法

项目使用 pytest 组织测试，测试文件在 `tests/`，例如：

- `tests/test_models.py`：数据模型的约束；
- `tests/test_metrics.py`：指标口径；
- `tests/test_validator.py`：验证器的错误码；
- `tests/test_algorithms.py`：算法可行性与小实例最优值；
- `tests/test_generator_cli.py`：随机实例与命令行；
- `tests/test_dynamic.py`：动态重排中冻结工序等行为。

### 8.1 一个测试长什么样

```python
def test_case1_metrics_hand_calculation(case1_optimal_schedule) -> None:
    instance = case1_instance()
    metrics = compute_metrics(instance, case1_optimal_schedule)
    assert metrics.makespan == 10
    assert metrics.total_completion_time == 28
    assert metrics.total_waiting_time == 4
```

这里的 `instance` 是真实输入，`metrics` 是真实结果，`assert` 后面是断言。断言失败时 pytest 会显示期望和实际值。测试函数名以 `test_` 开头，pytest 才能自动发现。

### 8.2 fixture：共享测试数据

`tests/conftest.py` 定义了几个夹具（fixture）：

```python
@pytest.fixture()
def case1() -> Instance:
    return case1_instance()
```

测试函数的参数名写 `case1`，pytest 会自动调用对应 fixture 并把结果传进去。`case1_optimal_schedule` fixture 手工列出了案例 1 的一条排程记录，供指标与验证器测试使用。**这条排程保存在测试夹具中，不在生产代码的 `cases.py` 里**，所以不要误以为 `cases.py` 内置了排程结果。

### 8.3 常用断言与异常测试

```python
from pytest import approx

assert metrics.average_flow_time == approx(28 / 3)
assert metrics.on_time_rate == 1.0

with pytest.raises(ValueError):
    machine_utilization(instance, schedule, bucket_size=0)
```

浮点数通常用 `pytest.approx()` 比较，避免二进制小数误差直接判不相等。需要检查“必须抛出某个异常”时用 `with pytest.raises(...)`。

### 8.4 运行测试

在仓库根目录、虚拟环境已激活且依赖已安装的情况下：

```bash
python -m pytest -q
python -m pytest tests/test_metrics.py -q
python -m pytest tests/test_metrics.py -q -k case1
```

`-q` 表示简洁输出，`-k` 按测试名筛选。测试配置在 `pyproject.toml` 的 `[tool.pytest.ini_options]` 中；`tests/conftest.py` 也会把仓库根目录加入 Python 路径，因此从仓库根目录直接运行 pytest 可以工作，而正式使用仍推荐先执行 `pip install -e ".[dev]"`。完整环境步骤和常见报错见 02。

## 9. 读本项目代码的实用习惯

1. **先读导入**：文件开头导入了哪些模型和函数，往往说明依赖关系。
2. **先读数据类**：字段和 `__post_init__` 往往比算法主体更能说明约束。
3. **先读文档字符串**：项目注释较完整；模块文档字符串常直接给出了约定。
4. **对照测试读函数**：一个函数“应该做什么”，测试往往比正文更具体。例如指标定义、验证器的错误码、算法在小实例上的目标值。
5. **遇到 dict / 列表，先问键和元素是什么类型**：例如 `processing_times` 是 `机器编号 -> 加工时间`，`setup_times` 是 `(前换型族, 后换型族) -> 间隔`。
6. **小步运行**：改一行，跑一次验证或测试；不要一次改很多地方再猜哪里坏了。

## 10. 小练习

在环境可用后，尝试以下练习。它们都只读项目数据，不改仓库文件：

1. 用 `case1_instance()`、`create_algorithm("CP-SAT")` 和 `validate_schedule()` 运行一个脚本，打印 `result.status`、目标值和可行性。
2. 在 `tests/test_metrics.py` 中找到案例 1 的九条排程记录，写出每条记录的 `[start, end)`，验证 makespan 为 10。
3. 把一个工件的 `due_date` 改小，重新计算指标，观察 `total_tardiness`、`weighted_tardiness` 和 `on_time_rate` 的变化。
4. 阅读 `tests/test_validator.py` 中“把 J3-01 的 start 改早造成 M1 重叠”的测试，说明验证器为什么能发现 `MACHINE_OVERLAP`。
5. 阅读 `smartsched/scheduling/base.py`，说明如果某算法不支持“顺序相关换型”，调用 `solve()` 时会发生什么，以及为什么在代码层这样做而不是靠注释提醒。

## 掌握标准

学完本文件后，你应当可以：

- 读懂项目中的类型标注、dataclass、属性、枚举和继承；
- 解释 `*` 和 `**parameters` 在 `solve()` 中的作用；
- 区分 `ValueError`、`InstanceError`、`ScheduleValidationError` 等异常的用途；
- 说明本项目核心代码目前使用 `print`、异常和验证报告，而 `logging` 只是扩展建议；
- 看懂一个 pytest 测试函数和 fixture，并运行指定测试；
- 在报告错误时给出异常类型、消息和复现路径，而不是只贴“运行不了”。

如果这些都能做到，就可以继续读 [03 工业工程与生产调度](./03_工业工程与生产调度.md) 和具体算法源码了。
