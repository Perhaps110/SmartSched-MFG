# 17 · Git 与 GitHub 开源实践

## 学习目标

读完本文，你应当能够：

1. 使用 Git 记录 SmartSched 的改动，写出可读的分支与提交信息；
2. 用 Issue 和 Pull Request（PR）描述问题、讨论方案并完成评审；
3. 理解标签、Release、GitHub Actions 在开源项目中的位置；
4. 为项目补齐 README、截图、CITATION 与许可证时的注意事项；
5. 识别并避免提交密钥、个人数据和实验产物中的敏感信息；
6. 不在没有证据时编造仓库地址、star、论文、贡献者或贡献历史。

## 前置知识

- 会使用命令行和文本编辑器；
- 了解 Git 的“工作区 / 暂存区 / 提交”概念（本文会复习）；
- 有一个 GitHub 账号和浏览器即可，不需要已经发布过项目；
- 建议先阅读 [`16_软件工程与项目架构.md`](16_软件工程与项目架构.md)。

---

## 1. 先看清当前状态

开源实践应当建立在真实仓库状态上。截至本文更新时，这个工作副本里：

| 项目 | 当前状态 | 依据/说明 |
|---|---|---|
| Git 元数据 | 本地 `main` 已提交并跟踪 `origin/main` | 首个 SmartSched 提交为 `f8a8380`；具有管理员 push 权限的公开仓库 |
| 远端仓库 URL | <https://github.com/Perhaps110/SmartSched-MFG> | 已公开推送；仓库原有 README 保留为 [`README_ORIGINAL.md`](project/README_ORIGINAL.md) |
| star、fork、贡献者、贡献历史 | 没有可靠来源 | 不应写入 README、报告或简历 |
| `README.md` / `README_CN.md` | 已存在 | 内容包含真实运行截图和限制说明 |
| `LICENSE` | 已存在 | 代码为 MIT；基准数据另有 `datasets/benchmarks/LICENSE`（CC-BY-SA-4.0） |
| `CITATION.cff` | 已存在 | 使用集体作者标识 `SmartSched Contributors`；个人信息需由维护者确认后补充 |
| `.github/workflows/` | 已存在 | `.github/workflows/ci.yml`；远程运行结果要推送后确认 |
| `pyproject.toml` | 已存在 | 声明依赖、console script、pytest/coverage 配置 |
| `screenshots/` | 已存在 | 真实 Streamlit 页面截图 |
| 版本号 | `0.1.0` | 尚无 GitHub Release 或 tag |
| 可运行入口 | `app.py`、`smartsched`、`python -m smartsched` | 已有 |
| 测试 | `tests/` 下已有 pytest 测试 | 已由 CI 工作流配置，但未在远端执行验证 |

因此，本文既是操作指南，也提醒你区分“本地文件已存在”和“远端已发布、CI 已运行、Release 已创建”三件事。**不要把“计划创建”写成“已经存在”**，也不要在 README 中放一个尚未验证的仓库链接。

> 如果仓库实际已经在其他目录完成了 `git init` 或已有远端，请先用 `git status`、`git remote -v` 核实，再沿用下面的流程；本文不会假设你当前位于某个已发布仓库。

---

## 2. Git 基础

### 2.1 三个区域与一次提交流程

```text
工作区（你编辑的文件）
   │ git add
   ▼
暂存区（本次要提交的快照）
   │ git commit
   ▼
本地仓库（提交历史）
   │ git push
   ▼
远端仓库（GitHub 等）
```

常用命令：

```bash
git status                 # 查看哪些文件被修改、哪些已暂存
git diff                   # 查看尚未暂存的改动
git diff --staged          # 查看已暂存的改动
git add <path>             # 暂存一个文件或目录
git add -p                 # 逐块选择暂存，适合避免夹带无关改动
git commit -m "docs: ..."  # 提交
git log --oneline --graph  # 查看历史
```

如果当前目录还没有 Git 仓库，可在确认位置后初始化：

```bash
git init
git branch -M main
```

再设置提交身份（不要把个人隐私邮箱写进公开仓库）：

```bash
git config user.name "你的名字或昵称"
git config user.email "你的 GitHub 邮箱或 noreply 邮箱"
```

`.gitignore` 用于阻止生成物、缓存和密钥进入版本库。针对当前仓库中的真实生成物，至少应考虑：

```gitignore
__pycache__/
*.py[cod]
.pytest_cache/
.coverage
htmlcov/
.venv/
.env
.streamlit/secrets.toml
```

注意：`.pytest_cache/`、`.coverage` 以及各目录下的 `__pycache__/` 在当前工作目录中真实存在，它们属于运行产物，不应提交。`.streamlit/config.toml` 是项目配置，应当提交；`.streamlit/secrets.toml` 属于个人密钥，不应提交。

### 2.2 提交信息

提交信息应说明“为什么改”，而不是只写“修改”。推荐 Conventional Commits 形式：

```text
<type>(<scope>): <简短说明>

<可选正文：动机、影响、注意事项>
```

常用类型：

| 类型 | 用途 |
|---|---|
| `feat` | 新增功能 |
| `fix` | 修复缺陷 |
| `docs` | 文档 |
| `test` | 测试 |
| `refactor` | 重构，不改变外部行为 |
| `chore` | 构建、配置、依赖等杂项 |

结合本项目的真实内容，可以这样写：

```text
docs: 补充算法能力矩阵与验证器说明
test: 增加换型与停机约束的验证用例
feat: 在调度参数页增加某算法参数
fix: 修正编码在设备不可用窗口上的开工时间
```

应避免：

- `update`、`fix bug`、`修改` 这种无法检索的标题；
- 一次提交同时改模型、算法、界面和实验数据；
- 提交信息中写“全部通过”但没有运行测试。

较大的改动拆成多个可独立审阅的提交；每个提交尽量能单独通过测试。

### 2.3 分支

建议至少保持 `main` 可运行，功能在分支上开发：

```bash
git switch -c feat/new-algorithm
# 修改、测试、提交
git switch main
git merge feat/new-algorithm
```

如果使用 PR，常见流程是：

1. 从最新的 `main` 创建分支；
2. 小步提交；
3. 推送分支；
4. 在 GitHub 创建 PR；
5. 等待评审与 CI；
6. 合并后删除分支。

不在 `main` 上直接开发实验性改动，能避免把半成品混入可发布版本。

---

## 3. Issue 与 Pull Request

### 3.1 Issue

Issue 用来记录缺陷、需求、论文复现疑问或文档问题。一个可处理的 issue 应包含：

- **背景**：在什么场景下遇到；
- **复现步骤**：命令、操作顺序、输入实例（不要含个人数据）；
- **期望行为**与实际行为；
- **环境**：Python 版本、依赖版本、操作系统；
- **最小证据**：报错堆栈、相关截图或一个小的 JSON 实例。

例如：

```text
标题：验证器未报告某类换型违规

背景：我构造了一个有换型时间的实例，手工把两道工序紧挨着排。
复现：使用 scripts/...（若尚未创建，改为附上最小代码与实例 JSON）
期望：validate_schedule 返回 SETUP_VIOLATION
实际：返回可行
环境：Python 3.12，ortools 版本见 metadata
```

在仓库还没有模板时，可以先在 issue 正文中遵循这个结构；等需要时再增加 `.github/ISSUE_TEMPLATE/`。

### 3.2 Pull Request

PR 不只是“提交代码”，而是请别人审查一组改动。标题应与提交主题一致，正文建议包括：

```markdown
## 做了什么
- ...

## 为什么
- ...

## 如何验证
- [ ] `python -m pytest -q`
- [ ] 手工运行 `streamlit run app.py` 并验证页面（如涉及界面）

## 风险与兼容性
- 是否改变公开接口、数据格式或算法能力声明？

## 截图
仅在涉及界面且截图真实时附上；隐藏个人信息。
```

评审时重点看：

- 改动是否超出 PR 描述；
- 是否破坏数据格式、算法能力或既有测试；
- 新算法是否声明了正确的能力；
- 是否有未提交的密钥、个人数据、运行产物；
- 文档与代码是否一致。

### 3.3 标签与发布版本

标签（tag）用于标记一个确定的提交。发布前应确认：

- 测试通过；
- 版本号与 `smartsched/__init__.py` 一致；
- 变更日志或 Release Notes 写的是实际改动；
- 许可证、README、引用信息已经补齐；
- 没有未审查的实验数据或个人数据。

当前项目只有版本字符串 `0.1.0`，**没有证据表明已经创建过 tag 或 GitHub Release**。将来发布时可以使用：

```bash
git tag -a v0.1.0 -m "SmartSched 0.1.0"
git push origin v0.1.0
```

语义化版本的一般约定是：

- `0.x.y`：初始开发阶段，接口仍可能变化；
- 主版本号变化：有不兼容改动；
- 次版本号：向后兼容的新功能；
- 修订号：向后兼容的修复。

Release Notes 应来自真实提交，而不是模板中的空话。

---

## 4. GitHub Actions 与 CI

仓库已有 `.github/workflows/ci.yml`。CI 的价值是：每次 push 或 PR 都在干净环境确认“能安装、能跑示例、能通过测试”。

实际工作流在 Python 3.10、3.11 和 3.12 三个版本上执行：

1. `python -m pip install -e ".[dev]"`；
2. CLI 与两个短示例的冒烟检查；
3. `python -m ruff check ...` 静态检查；
4. `python -m pytest --cov=smartsched --cov-report=term-missing`；
5. FT06 的 CP-SAT 短求解烟雾测试。

下面只保留核心思路示意，实际文件以 `.github/workflows/ci.yml` 为准：

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: actions/setup-python@v5
    with:
      python-version: "3.12"
  - run: python -m pip install -e ".[dev]"
  - run: python -m pytest -q
```

注意事项：

- 当前环境使用 Python 3.12；项目声明的最低版本在 `pyproject.toml` 中；
- CI 不能代替本地测试，尤其图表、Streamlit 界面和真实浏览器交互可能仍需手工验证；
- 如果 CI 需要运行 CP-SAT，要预留足够时间；测试中已有时间预算参数，但还要关注 runner 资源；
- 把测试失败作为合并阻断条件，而不是只显示一个红色徽章；
- 仓库已推送；首次远端 CI 运行（run `49552251868`）在 Python 3.11/3.12 上成功。后续提交仍需单独确认，不能把首次成功当成永久保证。

---

## 5. README 与截图

README 是项目入口。仓库已有 `README.md`（英文）与 `README_CN.md`（中文），并包含：

1. 项目一句话说明与适用场景；
2. 核心功能（调度模型、算法、验证器、界面、实验、基准）；
3. 快速开始（安装依赖、运行测试、启动 Streamlit、运行 CLI）；
4. 目录结构（可参考 16 号文档）；
5. 算法能力矩阵，说明“支持约束”与“是否证明最优”是两回事；
6. 数据与基准来源、许可证、引用方式；
7. 已知限制；
8. 贡献指南与 issue/PR 入口；
9. 真实截图。

### 5.1 截图的要求

- 截图必须来自本项目实际运行界面，不能用其他项目或示意图片；
- 先运行 `streamlit run app.py`，进入对应页面后截图；
- 仓库已有 `screenshots/` 下的真实界面截图（如 `01_overview.png`、`04_results.png`、`05_dynamic.png`）；新增截图时应沿用真实文件名并检查 README 中的引用；
- 截图前关闭或替换包含个人信息的实例、用户名、路径、浏览器标签页；
- 如果截图路径尚不存在（例如计划放入 `docs/images/`），不要提前写入 README 造成坏链；
- 图表中的数值应来自真实运行；若使用了示例数据，要在图注中说明。

README 中的相对链接应指向仓库内真实存在的文件。例如当前可以链接 `smartsched/models.py`、`app.py`、`tests/`、`docs/00_项目导读.md`；不要链接尚未创建的文件或截图。

---

## 6. CITATION、许可证与数据归属

### 6.1 CITATION

GitHub 会展示仓库的引用文件，方便别人引用软件。当前仓库已有 `CITATION.cff`，但**没有证据表明本项目已经发表论文**。不要为了“显得正式”编造论文题目、作者、DOI 或引用历史。

实际文件使用 `SmartSched Contributors` 作为集体作者，并写明版本与 MIT 许可；尚未填写个人姓名和远端地址。下面只是字段结构示例，不是要求你复制成虚假作者信息：

```yaml
cff-version: 1.2.0
message: "If you use SmartSched, please cite this software."
title: "SmartSched"
type: software
authors:
  - family-names: "待项目作者确认"
    given-names: "待项目作者确认"
version: "0.1.0"
license: MIT
repository-code: "https://github.com/Perhaps110/SmartSched-MFG"
```

占位符必须在发布前替换；如果暂时无法确认，就不要提交一个看似完整但含虚构作者的 `CITATION.cff`。可以在 README 中说明“引用信息待发布时补充”。

### 6.2 许可证：代码 MIT，数据 CC-BY-SA-4.0

项目当前的许可意图在真实代码和基准清单中有线索：

- `smartsched/web/app.py` 的侧边栏显示 `MIT Code / CC-BY-SA Data`；
- `smartsched/benchmark.py` 的模块说明写明基准数据来自 ScheduleOpt 仓库，按 CC-BY-SA-4.0 分发；
- `datasets/benchmarks/manifest.json` 中每个基准条目都带有 `license: "CC-BY-SA-4.0"`、来源仓库、来源提交和源文件地址。

仓库已有 `LICENSE`（MIT）和 `NOTICE`，基准数据另有 `datasets/benchmarks/LICENSE` 与来源说明。口径是：

- 代码使用 MIT License，保留版权声明和许可声明；
- `datasets/` 下的第三方基准数据保留原有 CC-BY-SA-4.0 许可与署名；
- 在 README、`NOTICE`、`datasets/benchmarks/README.md` 中明确路径对应的许可；
- 保留 `manifest.json` 中的来源、提交号、源 URL 和许可字段；如果修改或再分发数据，遵守 CC-BY-SA 的署名与相同方式共享要求；
- 不要删除原数据里的版权/许可信息。

当前版权行使用中性的 `SmartSched Contributors`，不虚构个人作者姓名。若未来加入新的第三方数据，也应先确认其许可证兼容性，再放入仓库。

### 6.3 数据来源说明

内置的 `case1` / `case2` / `case3_base` 是 SmartSched 原创教学数据；`datasets/benchmarks/` 中的 JSSP/FJSP 基准来自 ScheduleOpt 仓库，具体提交和源路径记录在清单中。写 README 时应区分这两类，不要把公开基准说成自己原创，也不要把内置案例说成论文复现结果。

---

## 7. 不要提交密钥与个人数据

这是发布前最容易被忽略、影响也最大的一类问题。

### 7.1 不要提交的内容

- API Key、访问令牌、密码、Cookie、私钥（`id_rsa`、`.pem` 等）；
- `.env`、`.streamlit/secrets.toml`、云服务配置中的凭据；
- 真实生产订单、客户名称、电话、地址、工号、工资、设备内部网络地址；
- 浏览器导出的个人数据、聊天记录、截图中的个人信息；
- 未脱敏的实验日志、异常堆栈中的服务器路径或连接串；
- 大型运行产物、缓存、`.coverage`、`__pycache__`；
- 未经许可的第三方论文 PDF、图片、数据集。

SmartSched 当前是本地优先、不调用付费 API 的教学项目，但将来若增加导入、导出或云端功能，仍要遵守同一原则。

### 7.2 提交前检查

```bash
git status
git diff --staged
```

逐项确认：

- 暂存的文件是否都属于本次改动；
- 有没有 `.env`、密钥文件、真实订单 CSV；
- 示例 JSON 是否使用虚构名称和内部编号，而不是真实客户数据；
- README 截图是否遮挡了浏览器地址、用户名和文件路径；
- 日志和异常信息是否包含个人路径或令牌。

还可以做一次关键词扫描（只作辅助，不能替代人工审查）：

```bash
git grep -n -I -E "api[_-]?key|secret|token|password" --cached
```

如果发现密钥已经进入提交历史，删除文件或追加一次新提交都不够：应立即**吊销/轮换密钥**，再评估是否需要改写历史（改写会破坏他人已拉取的历史，需团队确认）。

---

## 8. 发布前检查清单

### Git 与内容

- [ ] 确认是否已有 `.git` 和远端；没有则按团队约定初始化；
- [ ] `.gitignore` 排除了缓存、虚拟环境、`.coverage` 和密钥；
- [ ] 提交信息说明动机，改动范围清晰；
- [ ] 分支与 `main` 的关系明确，没有把实验性半成品混入发布提交；
- [ ] 没有提交 `__pycache__/`、`.pytest_cache/` 等运行产物。

### 文档与工程

- [ ] README 已创建，快速开始命令真实可运行；
- [ ] 截图来自真实界面、路径真实存在、个人数据已处理；
- [ ] 算法能力矩阵与代码一致，区分“可行”与“证明最优”；
- [ ] 依赖声明（`requirements.txt` 或 `pyproject.toml`）已添加；
- [ ] CI 已添加并能实际运行测试（而不是只有徽章）；
- [ ] 已知限制写清楚，不夸大已完成的工作。

### 许可与引用

- [ ] 代码的 MIT LICENSE 与数据 CC-BY-SA-4.0 说明已落盘；
- [ ] 保留基准清单中的来源与许可信息；
- [ ] 作者确认后再添加 CITATION；
- [ ] 不编造论文、DOI、仓库 URL、star、贡献者或贡献历史。

### Issue / PR / Release

- [ ] Issue 含复现步骤与最小证据；
- [ ] PR 含测试方式和风险说明；
- [ ] Release 的 tag、版本号、变更说明和许可证状态一致；
- [ ] 发布前在全新环境完成一次安装与测试。

---

## 9. 练习

1. 如果你现在要对“新增算法”提交改动，请写出提交信息、分支名和 PR 描述要点。
2. 找出一处可能写入个人数据的导出文件或截图，说明如何脱敏。
3. 为当前仓库补一份 `.gitignore` 草案，列出你认为应该忽略的运行产物，并说明每条理由。
4. 不看本文，写出一个 issue 必须包含的四个要素。
5. 假设要发布 `0.1.0`，列出在打 tag 之前必须确认的五件事。
