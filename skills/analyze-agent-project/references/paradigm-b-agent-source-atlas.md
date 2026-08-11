# 范式 B：Agent 源码系统地图

本 reference 规定如何把共享证据账本渲染为 `B-源码系统地图.md`。只在 `mode=B` 或 `mode=both` 时加载它；先完成 Snapshot、scope、Agent 准入、主闭环与 canonical Ledger，再开始写 B。

B 是可下钻的代码百科，不是 A 的改写版。它回答“实现在哪里、实体怎样接线、数据和状态怎样流动、哪些条件会改变行为、测试证明了什么，以及接线实现相对明确契约是否暴露缺陷或风险”。所有结论必须来自目标仓库和允许的一手材料；不得迁移任何范例项目的实现事实，也不得读取工作区中已有的项目分析报告。`verified-wired` 只表示接线已核实，不表示实现正确。

## 目录

- [1. 不变量与报告契约](#1-不变量与报告契约)
- [2. 固定 0—16 双语骨架](#2-固定-016-双语骨架)
- [3. 章节主责与交叉引用](#3-章节主责与交叉引用)
- [4. 章节渲染模板](#4-章节渲染模板)
- [5. Canonical Ledger 的投影视图](#5-canonical-ledger-的投影视图)
- [6. 流、图与端到端 Trace](#6-流图与端到端-trace)
- [7. core 与 deep](#7-core-与-deep)
- [8. 小白友好但不 A 化](#8-小白友好但不-a-化)
- [9. 缺失能力与外部委托](#9-缺失能力与外部委托)
- [10. 作者意图与工程推断](#10-作者意图与工程推断)
- [11. 大型仓库与拆分](#11-大型仓库与拆分)
- [12. B 验收](#12-b-验收)

## 1. 不变量与报告契约

### B-CONTRACT-01：先有证据，后有正文

开始写 B 前，确认 `00-源码取证索引.md` 已包含：

- 唯一 `run_id`、`SNAP-*`、scope、depth 和 verify 模式；
- Agent 准入结论与一条闭合的主运行链；
- canonical JSON Ledger；
- `SRC-*`、`CLM-*`、`ENT-*`、`FLOW-*`、`STATE-*`、`TST-*`、`VER-*`、`SEARCH-*`、`TERM-*`、`MEC-*` 的必要记录；
- 能力矩阵、未覆盖清单与验证边界。

不得在 B 中重新选择版本、扩大 scope 而不更新 Snapshot，或创建脱离 Ledger 的事实。

### B-CONTRACT-02：B 必须独立可读

即使只生成 B，读者也必须能理解关键术语、主闭环、状态和证据。允许链接 A，但不得把 A 当作理解前提。B 不复制 A 的长案例、类比、误区和设计 WHY。

### B-CONTRACT-03：B 是只读 projection

`00` 中的 canonical Ledger 是唯一权威记录。B 可以按章节重复展示 Ledger 字段，但必须作为同 ID、同值的确定性 projection：

- 不在 B 中改变 Claim 状态、SourceRef、关系或运行结果；
- 不在投影表中补入 Ledger 没有的权威值；
- 需要修正事实时先修正 Ledger，再重新渲染 B；
- 一个对象可出现在多个专题视图中，但各字段必须一致。

## 2. 固定 0—16 双语骨架

### B-STRUCT-00：文件开头

使用标题 `# <项目名> 源码系统地图`。标题前放置可解析 YAML frontmatter，并与 `00-源码取证索引.md` 使用同一 canonical 值：

```yaml
---
report_schema_version: <来自 00>
skill_version: <来自 00>
run_id: <来自 00>
snapshot_id: <来自 00>
scope_id: <来自 00>
mode: B|both
depth: core|deep
language: zh-CN
correctness_review: off|static-adversarial|runtime-supported
path_disclosure: redacted|local
evidence_index: ./00-源码取证索引.md
---
```

当调用参数为 `mode=both` 时，A、B 和 `00` 的 `mode` 都写 `both`；不要在 B 中自行改成 `B`。不要在 B 中维护第二套 commit、dirty 状态或证据账本。

### B-STRUCT-01：标题名称和顺序固定

`B-源码系统地图.md` 在 H1 后必须按下列顺序使用全部二级标题。`core`、缺失能力和 Agent-adjacent 差距型报告也不得删除标题。

```markdown
## 0. 源码快照（Source Snapshot）
## 1. 基础与项目定位（Fundamentals）
## 2. 核心架构（Core Architecture）
## 3. 工具、Skill 与 Workflow 系统（Tool System）
## 4. 权限、安全与自主模式（Permission & Safety）
## 5. 模型与 Provider API 层（API & Model Layer）
## 6. 外部协议（External Protocols / MCP）
## 7. 环境交互（Computer Use / Environment Interaction）
## 8. 认证与配置（Authentication & Configuration）
## 9. 扩展、桥接、远程与 IPC（Extensibility / Bridge / Remote / IPC）
## 10. 用户界面与接口（UI & Interfaces）
## 11. 遥测与可观测性（Telemetry & Observability）
## 12. 平台与原生层（Platform / Native Layer）
## 13. 记忆、会话与知识系统（Memory & Knowledge Systems）
## 14. 测试基础设施（Testing Infrastructure）
## 15. 开发者指南（Developer Guide）
## 16. 术语表（Glossary）
```

### B-STRUCT-02：每章覆盖范围

#### 0. 源码快照（Source Snapshot）

显示 `00` 的 Snapshot 摘要和链接：Run ID、Snapshot ID、Scope ID、baseline commit、dirty overlay、scope、depth、verify、correctness_review、path_disclosure、技术栈、分析限制和入口地图。列出正确性评审已覆盖面、未评审面和 Finding 摘要；没有 Finding 时只能说已记录范围内未发现反例。不得维护第二套 Snapshot。Dirty 内容不得链接成 HEAD 内容；`redacted` 包不得包含绝对本地路径。

#### 1. 基础与项目定位（Fundamentals）

建立项目定义、最小启动方式、顶层 package/目录、构建系统、全局 Feature Flag 地图，以及高层概念到代码区域的映射。只做全景索引，不在此处展开主循环内部。

#### 2. 核心架构（Core Architecture）

说明组合根、启动流程、Agent Loop/Graph/State Machine、System Prompt 与上下文装配入口、核心运行状态、模式切换、继续/停止/取消/恢复。至少给出一条从入口到终止的闭合 Trace。

#### 3. 工具、Skill 与 Workflow 系统（Tool System）

区分 primitive Tool、Skill、Workflow/composite action。覆盖模型可见性、Schema、注册、选择、校验、分派、执行、Observation、错误规范化和状态推进，并索引真实行动族。模型提出 Tool Call 不等于动作已经执行。对注册表、Provider、Handler 和依赖容器同时记录默认成员、写入点、运行时解析点与可替换性；默认静态定义不等于执行时身份不可改变。

#### 4. 权限、安全与自主模式（Permission & Safety）

覆盖规则引擎、人机批准、Allow/Ask/Deny 或等价策略、自主模式、headless/background、继承、升级、bypass、隔离、输入校验与审计。区分“模型是否看见工具”和“工具是否获准执行”，并单列同进程调用方、插件、热加载、猴子补丁或公开赋值替换可调用对象时的信任边界与副作用风险。

#### 5. 模型与 Provider API 层（API & Model Layer）

覆盖 Provider 适配、模型选择、请求构造、Streaming、Tool Call 翻译、重试、限流和兼容层。明确哪些差异由本地代码吸收，哪些交给外部 SDK 或服务。

#### 6. 外部协议（External Protocols / MCP）

覆盖项目实际采用的标准化外部协议：连接、握手、能力发现、资源/工具映射、生命周期和权限边界。MCP 只是可能实现；不得因标题存在就断言项目支持 MCP。

#### 7. 环境交互（Computer Use / Environment Interaction）

覆盖浏览器、桌面、文件系统、Shell、容器、远程机器或其他环境后端。解释动作在哪一层落地、边界在哪里、失败如何回到 Agent。

#### 8. 认证与配置（Authentication & Configuration）

覆盖认证来源、凭据读取边界、配置层级、合并优先级、环境变量名、Schema、热更新和错误处理。不得输出凭据值。

#### 9. 扩展、桥接、远程与 IPC（Extensibility / Bridge / Remote / IPC）

覆盖 Plugin、Hook、Skill 等扩展的发现、加载、卸载和生命周期，以及 Bridge、远控、多实例通信和 IPC。把协议自身放在第 6 章，把用户入口放在第 10 章。

#### 10. 用户界面与接口（UI & Interfaces）

覆盖 CLI、REPL、Web、API、IDE、消息渠道等用户入口，以及它们如何汇入第 2 章的组合根、核心状态和事件流。不重复主循环内部实现。

#### 11. 遥测与可观测性（Telemetry & Observability）

覆盖日志、Trace、Metric、错误上报、Feature Analytics、审计关联 ID、隐私边界与关闭方式。说明可观测数据在哪个生命周期创建、传播和结束。

#### 12. 平台与原生层（Platform / Native Layer）

覆盖原生扩展、平台适配、进程、终端、音频、图像或其他平台能力。区分源码、生成物、预编译二进制和外部系统。

#### 13. 记忆、会话与知识系统（Memory & Knowledge Systems）

覆盖 Session、Run/Event 持久化、Checkpoint、会话历史、长期记忆、检索、知识库、摘要、同步、恢复与一致性。明确 Context、Session、Checkpoint、Memory 的所有权和读写边界。

#### 14. 测试基础设施（Testing Infrastructure）

汇总 Unit、Integration、E2E、Mock、Fixture、CI 和 Claim→Test 覆盖。区分“测试文件存在”“测试意图覆盖”和“本次实际运行通过”。

#### 15. 开发者指南（Developer Guide）

给出经源码和构建配置支持的开发环境、构建入口、调试方法、源码阅读顺序、扩展一个能力的最短路径和贡献边界。未运行的命令只列为仓库声明，不写成已验证。

#### 16. 术语表（Glossary）

投影所有用于 B 的 `TERM-*`。每张完整术语卡包含中文名、英文原词、通俗解释、项目精确定义、最小例子、相近概念和常见误解，并链接 Claim 与首次出现位置。

## 3. 章节主责与交叉引用

### B-OWNER-01：一个机制只设一个主责章节

| 主责章 | 拥有的事实 | 其他章节只做什么 |
|---|---|---|
| 1 | 顶层定位、package/目录、构建和全局门控地图 | 专题章只列影响本专题的条件 |
| 2 | 组合根、主闭环、运行状态、上下文入口、端到端终止/恢复矩阵 | 5、10、13 引用其链路位置 |
| 3 | 模型可见行动的契约、选择、执行和 Observation | 9 只讲扩展如何被发现和装载 |
| 4 | 权限决策、自主模式和安全边界 | 各动作章引用具体判定点 |
| 5 | 模型 Provider、请求、Streaming 和兼容层 | 2 只展示主链中的模型步骤 |
| 6 | 标准化外部协议本身 | 9 负责 Bridge、远程和 IPC 集成 |
| 7 | 对环境产生实际副作用的后端 | 3 只展示 Tool 到 Executor 的接线 |
| 8 | 认证与配置来源、合并和读取边界 | 专题章只列消费的配置条件 |
| 9 | 扩展发现/加载生命周期及进程集成 | 3 负责扩展被调用后的行动语义 |
| 10 | 用户可见入口及汇合点 | 2 负责汇合后的主循环 |
| 11 | 观测信号的产生、关联和关闭 | 专题章只列自身观测点 |
| 12 | 平台和原生实现边界 | 功能章引用平台差异 |
| 13 | Session、Checkpoint、Run/Event 持久化和长期知识 | 2 只引用主循环读写点 |
| 14 | 全局测试设施与 Claim→Test 覆盖 | 各专题只列直接证据 |
| 15 | 开发、构建、调试和贡献路径 | 1 只给最小启动概览 |

Persistence 不单列一级章，归第 13 章。Reliability 属于拥有行为的专题章，第 2 章只汇总端到端重试、超时、取消、恢复和终止。

### B-OWNER-02：用交叉链接代替复制

重复出现同一机制时，保留一句与本章相关的结论、相关 ID 和主责章节链接。不得复制整张表、整条链或大段正文。

## 4. 章节渲染模板

### B-CHAPTER-01：已接线实质章节

第 2—15 章中存在已接线能力时，按下列顺序渲染：

1. 本章回答的问题；
2. 小白导航盒；
3. `Relevant Source Files`；
4. 一句话结论；
5. 子系统拓扑图；
6. 代码实体投影；
7. 主调用链或主数据流；
8. 状态、分支和不变量；
9. 配置、模式、Feature Flag 和平台条件；
10. 错误、重试、取消、恢复和终止；
11. 正确性发现与风险边界；
12. 测试与交叉证据；
13. 证据状态与 Claim/Finding ID；
14. 相关章节、未覆盖项和版本边界。

图不能显著改善关系理解时，使用实体表、序列表或状态转移表；不要为了格式生成无意义图。

### B-CHAPTER-02：专属章节模板

- 第 0 章只投影 Snapshot 摘要和入口地图。
- 第 1 章使用 package/目录/入口/构建/门控总览，不强制错误恢复图。
- 第 16 章使用术语卡，不强制源码拓扑。
- 纯缺失能力使用第 9 节的缺失能力卡，不强制实体、调用链或错误恢复。

## 5. Canonical Ledger 的投影视图

### B-PROJECTION-01：统一规则

所有表先说明阅读目的，表后总结结论。所有 ID 必须能解析到 `00`。空值使用明确的“不适用及原因”或对应缺失状态，不用含糊破折号掩盖未知。

### B-SOURCE-01：Relevant Source Files

每个实质章节都列本章真正使用的文件。固定列为：

| SourceRef ID | 固定版本路径/链接 | Kind/标记 | 符号或行区间 | 本章作用 | 支撑对象 |
|---|---|---|---|---|---|

其中：

- `Kind/标记` 区分 source、test、config、schema、migration、docs、runtime，以及 generated/vendor；
- `支撑对象` 只填可解析的 Entity、Flow、State、Test、Claim ID；
- 目录级引用只用于拓扑，不能证明实现；
- clean Git 使用完整 SHA permalink，并校验 path 与行区间；
- dirty/untracked 始终使用仓库相对路径、行号和内容哈希，不得附 HEAD permalink；只有 `path_disclosure=local` 才额外展示绝对 `local_path`，`redacted` 时不得展示；
- 不根据语言习惯猜测扩展名或文件位置。

### B-ENTITY-01：Entity 投影

每个关键实体投影以下字段，可拆成“接线表”和“行为表”，但不得省略关键字段：

| 字段 | 要求 |
|---|---|
| Entity ID、Symbol、Kind | 唯一标识实体及其角色 |
| Definition SourceRef | 实体定义位置 |
| Export SourceRef | 对外暴露位置；不适用时说明 |
| Registration / Construction SourceRef | 注册或创建位置 |
| Reachability SourceRef | 从真实入口可达的调用证据 |
| Responsibility、Owner | 单一职责和生命周期所有者 |
| Called By、Calls | 上下游实体 ID 或明确外部边界 |
| Inputs / Outputs | 参数、返回值和事件 |
| Reads State / Writes State | `STATE-*` 及读写作用 |
| Side Effects | 文件、进程、网络、数据库、UI、遥测等 |
| Lifecycle | 创建、复用、销毁或持久化时机 |
| Conditions | 模式、平台、权限、配置和 Feature Flag |
| Boundary | 进程、线程、机器或外部服务边界 |
| Failure / Terminal Behavior | 失败、取消、恢复与终止 |
| Related IDs、Evidence Status | Claim、Flow、State、Test 与详细状态 |

Definition、Registration/Construction、Reachability 必须分开。只有类或函数存在，不能证明能力已接线。

### B-FLOW-01：Flow 投影

| Flow ID | Type | From → To | Lane/Process | Trigger/Payload | State R/W | Condition | Side Effect | Error/Terminal | Evidence |
|---|---|---|---|---|---|---|---|---|---|

- `Type` 只能取 control、data、state、side-effect。一个真实交互承担多种语义时必须拆成多个 `FLOW-*`，分别引用同一 SourceRef；不得在单值字段中写复合类型或在 B 中自行“明确列出”Ledger 没有的第二类型。
- From/To 必须解析为 Entity ID 或已登记的外部边界。
- Evidence 引用 SourceRef 和 Claim。
- 跨进程、跨线程、跨机器、异步队列和网络边界必须显式标记。

### B-STATE-01：State 投影

| State ID | Owner/表示 | 初始状态与存储 | Readers/Writers | Transition Flow | 持久化与一致性 | 恢复/过期/压缩 | Evidence |
|---|---|---|---|---|---|---|---|

- Owner、Readers、Writers 使用 Entity ID；
- 每个状态转换引用 `FLOW-*`；
- 区分内存状态、会话事实、持久化记录、Checkpoint、长期 Memory 和模型上下文投影；
- Evidence 引用 SourceRef 和 Claim；
- 并发、事务、锁、幂等或最终一致性只在有证据时陈述。

### B-TEST-01：Test 与 Verification 投影

测试定义与本次执行必须分表：

| Test ID | 测试名/Definition SourceRef | Level | Subject | Fixtures/Mocks | Claim | Proves | Does Not Prove |
|---|---|---|---|---|---|---|---|

| Verification ID | Command/CWD | Isolation | Time/Duration | Exit/Result | Target Test/Claim | Limitations | Sanitized Output Ref |
|---|---|---|---|---|---|---|---|

规则：

- `TST-*` 只证明仓库中存在某个测试及其断言范围；
- 只有 `VER-*` 能支撑“本次通过/失败”；
- 测试使用 Mock 时，说明它没有验证的真实外部边界；
- Claim 的 `runtime_result=passed|failed` 必须解析到 `VER-*`；
- 不把类型检查、单元测试或命令启动分别扩大解释为完整运行时验证。
- 测试通过不等于没有 Finding；测试未覆盖的反例不能被写成已排除。

### B-FINDING-01：Correctness Review 与 Finding 投影

每个主闭环和高风险 Mechanism 在其主责章节投影 Claim 的 `correctness_review`。固定表为：

| Claim / Mechanism | Mode | Contract 与依据 | Counterexample Attempts | Review Status | Finding IDs | Limitations |
|---|---|---|---|---|---|---|

每个 `FND-*` 至少在一个主责章节完整投影，其他章节只交叉引用：

| Finding ID | Status / Severity / Confidence | Expected → Actual | Trigger / Reachability | Impact | Source / Claim / Entity / Flow / State | Test / VER / Counterevidence | Limitations |
|---|---|---|---|---|---|---|---|

规则：

- Expected 必须标明 first-party contract、source invariant、schema/type、test assertion、runtime observation 或 inference 依据；
- Actual 必须来自当前 Snapshot；
- `confirmed-defect` 需要明确的契约违反和可审计证据，`suspected-defect` 必须写不确定来源；
- 正常错误分支不是缺陷；错误分支违反状态、安全、传播、恢复或终止契约时才登记 Finding；
- `no-counterexample-found-in-reviewed-scope` 不是 Finding，也不能投影为“正确”或“无 bug”；
- `runtime-supported` 没有合法 `VER-*` 时，清楚显示只有静态支持，不能用模式名称冒充运行复现。

### B-DIAGRAM-01：Diagram Mapping

每张图后逐节点、逐关键边解释，并提供固定映射表：

| Diagram Node/Edge | Entity/Flow ID | Claim ID |
|---|---|---|

Mermaid Node ID 可使用安全短名，正式关系以映射表和 Ledger 为准。

## 6. 流、图与端到端 Trace

### B-TRACE-01：同时区分四类流

- 控制流：谁决定下一步、顺序和终止；
- 数据流：Prompt、消息、参数、结果如何传递；
- 状态流：Session、Run State、Checkpoint、Memory 如何改变；
- 副作用流：文件、Shell、网络、数据库和外部系统何时被触发。

不得用一条无类型箭头同时代替四种含义。

### B-TRACE-02：第 2 章必须闭环

第 2 章至少沿真实实现展示：

```text
入口 → 组合根 → 上下文装配 → 模型请求/事件 → 行动意图
→ 工具/节点选择 → 权限或策略门 → 执行器 → Observation
→ 状态更新 → 下一轮、完成、取消或失败终止
```

目标项目使用 Graph、事件驱动、Planner/Executor 或外部框架时，替换成真实等价实体；不得强行寻找名为 loop 的函数。

分别呈现正常路径和重要旁路：无行动、多行动、权限拒绝、模型错误、行动错误、超时、取消、达到上限、恢复和清理。不存在的旁路以证据状态说明，不要虚构。

每条旁路都标明从真实入口的可达性。对于 timeout、deadline、cancel、shutdown 和 cleanup，分别记录计时起点、作用对象、是否取消底层工作、清理是否可能继续等待、调用者可见时机及外部委托边界；不得把单次 API 等待参数升级成端到端时限。

在描述路径之后主动尝试适用反例：状态不变量破坏、Tool Call/Observation 丢失或重复、权限晚于副作用、部分失败半提交、Retry 非幂等、Cancel 后继续写入、终止无进展、事件乱序/重复、并发丢更新、Checkpoint 与外部现实分离。尝试和结果进入 `correctness_review`；成立的问题进入 `FND-*`。

## 7. core 与 deep

### B-DEPTH-01：共同约束

两种深度都保留 0—16、同一 Snapshot 和同一 scope，都列出未覆盖清单，都使用缺失能力卡。

### B-DEPTH-02：core

- 第 2 章保留完整入口到终止 Trace；
- Tool、Permission、Model、Context/State 不得压缩成一句摘要；
- 每个其他已接线能力至少保留结论、Relevant Source Files、代表实体、主闭环关系、状态/失败边界、测试证据和深挖入口；
- 大量同构实体使用代表实例加注册表或机制族不变量；
- 明确列出没有展开的机制和原因。

### B-DEPTH-03：deep

- 覆盖 scope 内所有已识别关键节点、边、门控、状态转换、跨进程边界、错误/恢复路径和测试映射；
- 为同构实体增加完整实体族索引，但不逐行复述样板、生成代码或无关 UI；
- 扩大缺失能力检索范围并记录新增 `SEARCH-*`；
- `MEC-*` 集合必须包含 core。小项目集合相等时，branch、condition、SourceRef、Entity/Flow 或失败路径覆盖必须严格增加。

使用共享稳定 `mechanism_key` 比较 core/deep，不比较一次运行中偶然生成的编号。

稳定 key 必须按共享证据协议使用 `path#symbol@role`，并在选择 depth 前冻结 core baseline；不得让 B writer 用新的自然语言概括重命名 A/00 已登记的机制。

## 8. 小白友好但不 A 化

### B-BEGINNER-01：每章使用紧凑导航盒

每个实质章节先用三句话回答：

1. 这个子系统是什么；
2. 它为什么影响 Agent 的可观察行为；
3. 它位于主闭环哪里。

随后立即进入 SourceRef、Entity、Flow、State 和 Test，不展开课程式长故事。

### B-BEGINNER-02：术语规则

- 每个重要术语在 Ledger 中只有一个 `TERM-*`，但分别记录 A、B 首现位置；
- B 首次出现时给“一句话项目定义 + TERM ID + B16 链接”；
- B16 展示完整术语卡；
- 后续只链接，不重复完整定义；
- B 单独生成时，所有链接必须留在 B 和 `00` 内。

### B-BEGINNER-03：十二问通过结构合计覆盖

对 `MEC-*` 关键机制，使用导航盒、Entity/Flow/State/Test、错误章节、最小 Trace 和 Glossary 合计覆盖：是什么、系统作用、缺失影响、整体位置、所有权、输入输出、状态读写、正常路径、失败终止、相近概念、最小例子和证据。

不要给每个普通类生成十二段。B 中“为什么需要”只陈述客观功能，不推断作者动机；最小例子使用调用/状态 Trace，不复制 A 的贯穿案例。

Finding 也必须对小白可读：先用一句话说明“本来应怎样”，再说明“源码实际怎样”、最小触发 Trace、影响、是否从当前入口可达，以及为什么只是疑似或已经确认。不要只给严重度和 ID。

### B-BEGINNER-04：解释图表和代码

- 图后解释节点和关键边；
- 表前说明用途，表后总结结论；
- 代码片段说明上下文、关键变量、输入输出、分支和副作用；
- 禁止使用“显然”“略”“同上”“自行理解”“实现很简单”等话术跳过重要内容。

## 9. 缺失能力与外部委托

### B-MISSING-01：固定缺失能力卡

纯缺失或不适用章节按固定顺序写：

1. 状态：`not-found-in-scope`、`unknown`、`docs-only`、`planned` 或其他准确状态；
2. 检查范围与 `SEARCH-*`；
3. 排除目录和限制；
4. 检索模式、符号和方法；
5. 实际发现；
6. 当前替代者、外部委托者或没有该能力；
7. 对主闭环和系统边界的影响；
8. 进一步验证方法。

缺失章节不生成空壳，也不强行生成拓扑、Entity 或错误恢复图。`not-found-in-scope` 不是绝对不存在。

### B-MISSING-02：外部委托

能力由框架、SDK、远端服务或外部进程提供时：

- 使用 `delegated-external` / `wired-external`；
- 证明本地适配入口、传入/传出协议和外部边界；
- 只解释仓库可见行为，不虚构外部内部实现；
- 列出版本、配置、失败和可观测限制；
- 说明哪些结论仍需外部源码或运行材料。

## 10. 作者意图与工程推断

### B-INTENT-01：不把推断写成动机

B 可以陈述实现造成的客观效果、约束和取舍结果。只有源码注释、ADR、官方文档、官方 Issue/PR 等一手材料明确表达时，才写“作者意图”，并引用 SourceRef。

其他解释标为 `inferred`，同时给出支撑、反证边界和限制。需要展开教学 WHY 时链接 A；B 不承担未经证据支持的设计故事。

## 11. 大型仓库与拆分

### B-SPLIT-01：主文件永远保留完整骨架

大型 monorepo 可以增加 `B-sections/`，但：

- `B-源码系统地图.md` 仍保留 0—16 全部标题、章节摘要和子文件链接；
- 子文件不得成为主文件无法发现的孤岛；
- ID 全局唯一，projection 仍来自同一 Ledger；
- 按运行时、进程、协议或职责拆分，不只按语言或目录机械拆分；
- 多个独立 Agent Runtime 必须先由 scope 决定是否纳入，不能在 B 中悄悄混成一条链。

## 12. B 验收

### B-QA-01：机械验收

确认以下各项全部成立：

- 0—16 双语标题名称和顺序完全一致；
- frontmatter 的 `run_id`、`snapshot_id`、`scope_id`、mode、depth、`path_disclosure` 与 `00` 一致；
- frontmatter 与 `run_manifest` 的 `correctness_review` 一致；
- B0 只投影 `00` 的 Snapshot，没有第二套版本事实；
- Relevant Source Files 使用 `SRC-*` 固定格式；
- clean permalink 固定到完整 SHA，dirty ref 使用内容哈希且没有 HEAD permalink；
- B 的所有 projection 与 canonical Ledger 同 ID、同字段；
- Entity 的 Definition、Registration/Construction、Reachability 分开；
- Entity owner/calls、Flow 两端、State owner/readers/writers/transition、Test subject、Claim 关联均可解析；
- 图具有 Diagram Mapping，图后有文字解释；
- `verified-wired` 有定义和真实可达接线证据；
- `verified-wired` 只显示为“接线已核实”，没有被写成正确、安全、完整、无竞态或无 bug；
- `not-found-in-scope` 引用完整 `SEARCH-*`；
- “通过/失败”解析到目标 `VER-*`，“存在测试”只引用 `TST-*`；
- 用于 B 的 `MEC-*` 有稳定 mechanism key、B 章节和 Claim 映射；
- 主闭环和高风险 Mechanism 有 `correctness_review` 投影；全部 `FND-*` 至少完整投影一次且字段与 Ledger 一致；
- B 的 TERM 首现有短定义和 B16 链接，B16 有完整术语卡；
- core 有未展开清单，deep coverage 满足超集/严格扩展规则；
- 缺失能力章使用完整缺失卡，没有空章节；
- Markdown 链接、代码围栏、表格和主/子文件导航有效；
- 不依赖未生成的 A，不含禁止省略话术。

### B-QA-02：独立语义复核

直接对原始源码抽查，不只阅读 Ledger。至少复核：

- 一条入口到终止的主闭环；
- 一个 Tool 或等价 Action 从定义到 Observation 的生命周期；
- 一个真实权限/安全分支；项目无权限层时复核缺失卡和搜索范围；
- 一个上下文或状态变化；
- 一个错误恢复或终止条件；
- 一个 Claim 与测试定义、运行证据的边界；
- 一个文档声明与实现接线的关系；没有一手声明时复核“无可用意图证据”；
- 所有权限、秘密、外部副作用和 bypass 高风险 Claim。
- 每个主闭环和高风险 Mechanism 的至少一个适用反例尝试，以及由此产生的全部 `FND-*`；评审者必须主动证伪，不能只检查 Atlas 是否忠实复述源码。

### B-QA-03：独立读者测试

只把 B 交给第一次接触项目、但能阅读基础代码的读者。给出一个架构问题，要求其定位：

1. 文件与符号；
2. 上下游调用关系；
3. 状态读取和变化；
4. 模式、平台、权限或 Feature Flag 条件；
5. 测试证明了什么、没有证明什么；
6. 本次是否实际运行验证。
7. 是否存在 confirmed/suspected Finding；若没有，哪些面被评审、哪些没有被评审。

任一项无法完成，B 尚未达到独立可用标准。

### B-QA-04：Hard fail

出现以下任一项即失败：

- 缺失固定 0—16 骨架；
- Snapshot 不一致，或 dirty 内容被链接成 HEAD 内容；
- 主闭环或高风险 Claim 无 SourceRef；
- 把定义存在写成真实接线；
- 把测试存在或未运行写成通过；
- 暴露秘密或越过 scope；
- 依赖 A 才能理解 B；
- 把外部实现细节或作者意图写成已验证事实；
- 把 `verified-wired`、测试通过或一次成功运行写成实现正确，或使用无范围的“没有 bug”；
- 漏投影 Ledger 中的 `FND-*`、把无契约依据的偏好写成 confirmed defect，或在 `correctness_review` 开启时没有反例尝试；
- 使用已有项目分析报告作为输入。
