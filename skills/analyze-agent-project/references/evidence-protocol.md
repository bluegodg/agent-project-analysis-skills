# Agent 项目共享证据协议

本文件规定 `analyze-agent-project` 的共享取证层。先执行本协议，再生成 A、B 或 both 模式的报告。把 `00-源码取证索引.md` 作为唯一权威事实底座；不得让报告正文反向定义另一套版本、实体、状态或证据。

## 目录

- [1. 规范词与核心不变量](#1-规范词与核心不变量)
- [2. 输入预检与 Agent 准入](#2-输入预检与-agent-准入)
- [3. Scope 解析](#3-scope-解析)
- [4. Source 与 Snapshot 固定](#4-source-与-snapshot-固定)
- [5. 安全、只读与动态验证](#5-安全只读与动态验证)
- [6. 证据来源与主张边界](#6-证据来源与主张边界)
- [7. 共享取证流程](#7-共享取证流程)
- [8. Canonical JSON Ledger](#8-canonical-json-ledger)
- [9. 对象 Schema 与引用规则](#9-对象-schema-与引用规则)
- [10. Claim 状态映射](#10-claim-状态映射)
- [11. Agent 能力矩阵与缺失能力协议](#11-agent-能力矩阵与缺失能力协议)
- [12. 运行证据措辞](#12-运行证据措辞)
- [13. 共享取证完成门](#13-共享取证完成门)

## 1. 规范词与核心不变量

按以下含义解释规则：

- **必须 / 不得**：违反即停止生成正式报告，或使本次报告校验失败。
- **应 / 不应**：除非记录具体例外、理由和影响，否则按强制规则处理。
- **可以**：在不破坏本文件其他规则时选择执行。

始终保持以下不变量：

- **EVD-001**：一次正式运行只使用一个 `run_id`、一个主 `snapshot_id`、一个确定性 `scope_id` 和一个已记录的 `scope`。
- **EVD-002**：A、B 和 `00` 必须引用同一个 Snapshot、`scope_id` 与 canonical Ledger。
- **EVD-003**：先固定 Snapshot 和 scope，再形成实现结论；不得根据 README、目录名、语言惯例或模型记忆补事实。
- **EVD-004**：区分“文档声明”“代码存在”“入口可达”“默认启用”“本次运行成功”。任何两项都不能自动推出其他项。
- **EVD-005**：源仓库默认只读。不得通过 checkout、reset、clean、stash、依赖安装或构建产物改变用户工作树。
- **EVD-006**：不得读取、核对或复用其他项目的既有分析报告作为目标项目证据。
- **EVD-007**：缺失能力必须有 `SEARCH-*` 和范围边界；“本范围未发现”不得改写为“绝对不存在”。
- **EVD-008**：所有涉及权限、秘密、外部副作用、恢复和主闭环的关键 Claim 都必须能回到 SourceRef。
- **EVD-009**：只有 `VER-*` 可以支撑“本次通过 / 本次成功”；只有 `TST-*` 时只能说“仓库包含相应测试”。
- **EVD-010**：报告撰写发现新事实时，先更新 canonical Ledger，再更新 A/B projection；不得只在正文中追加未登记结论。
- **EVD-011**：`verified-wired` 只表示定义与接线已经核实，不表示实现正确、安全、完备、无竞态或本次运行通过。实现状态、运行结果与正确性评审是三条正交轴，任何一条都不能自动推出另一条。

## 2. 输入预检与 Agent 准入

### 2.1 解析输入

在读取大量源码前记录：`source`、`mode`、`depth`、`ref`、`scope`、`language`、`verify`、`correctness_review` 和 `path_disclosure`。`verify` 默认 `static-only`；`correctness_review` 只允许 `off`、`static-adversarial`、`runtime-supported`，默认 `static-adversarial`；`path_disclosure` 只允许 `redacted`、`local`，默认 `redacted`。对 URL 先移除用户名、Token、签名查询参数和其他凭据，再写日志或 Ledger。

`correctness_review` 不扩大 `verify` 权限：`runtime-supported` 只是要求在合法边界内尽量加入运行证据。没有用户授权或真实沙箱时仍保持静态分析，把缺失的运行支持写入 limitations，且不得把静态结论伪装成运行复现。

- **AGT-001**：只把本地绝对路径或 GitHub 仓库 URL 作为首版正式输入。
- **AGT-002**：无法访问 source、需要授权、无法安全固定版本或必须执行危险动作时，设为 `blocked` 并停止。
- **AGT-003**：预检未通过时不得创建正式输出目录或半成品 `00`。

### 2.2 四项最低闭环

逐项查找证据，不得只搜索名为 `agent_loop` 的符号：

| 条件 | 必须回答的问题 | 可接受的非典型实现 |
|---|---|---|
| 模型抽象 | 哪一层直接或间接调用 LLM / Model Provider？ | 外部框架持有模型循环，本仓库提供适配、节点或状态转换 |
| 行动能力 | 哪一层执行工具、函数、环境操作或节点动作？ | Tool、Action、Graph Node、Executor、Worker |
| 观察反馈 | 动作结果怎样回到后续决策上下文或状态？ | Observation、事件、消息、状态更新、节点输出 |
| 多步控制 | 谁决定继续、分支、重试或终止？ | Loop、递归、DAG、State Machine、事件协调器、Planner/Executor |

将主闭环表达为项目实际对应的链路：

`输入 → 模型决策 → 动作 → 观察 → 状态更新 → 下一步决策或终止`

每个条件至少记录一个 SourceRef 或明确的材料缺口。

### 2.3 预检状态机

只使用以下状态：

| 状态 | 判定 | 动作 |
|---|---|---|
| `confirmed-agent` | 四项闭环均有充分证据 | 进入正式共享取证 |
| `agent-adjacent` | 明确缺少一个或多个条件 | 在聊天中列证据和缺口；用户接受后才生成差距型正式报告 |
| `indeterminate` | 外部框架、生成代码、多个入口或材料缺失导致无法判断 | 列出未知项，只询问一次 scope 或补充材料 |
| `blocked` | source/版本/安全边界无法满足 | 停止，不创建半成品 |

- **AGT-004**：外部框架提供循环时，不得仅因本仓库没有显式循环而判为非 Agent；同时记录本地可见接线与 `delegated-external` 边界。
- **AGT-005**：一次性 `Prompt → Completion` 或只有聊天 UI、没有行动—观察闭环时，使用 `agent-adjacent`。
- **AGT-006**：用户接受差距型报告后，在 Run Manifest 记录 `preflight_status=agent-adjacent-accepted`；所有缺失能力仍执行本文件第 11 节。

表中的 `agent-adjacent` 是用户确认前的暂态，不进入正式 Ledger。正式 V2 报告的 `preflight_status` 只能是 `confirmed-agent` 或经用户明确接受后的 `agent-adjacent-accepted`；`indeterminate` 和 `blocked` 不生成正式报告。

## 3. Scope 解析

### 3.1 自动发现

当 `scope=auto` 时：

1. 枚举 workspace/package manifest、可执行入口、服务入口、CLI/UI/API 路由和组合根。
2. 查找模型适配、行动注册、状态推进、观察回注和终止路径。
3. 为每个候选 Runtime 记录入口、package、闭环摘要和 SourceRef。
4. 判断多个入口是同一 Runtime 的不同界面，还是相互独立的 Agent Runtime。

按以下规则选定 scope：

- **SCP-001**：只有一个明确主 Runtime 时，自动选中并记录理由。
- **SCP-002**：多个界面汇入同一状态和控制核心时，将其纳入同一 scope，并记录汇合点。
- **SCP-003**：存在两个或更多独立 Runtime 时，先列候选及证据，只向用户询问一次；不得任意选择。
- **SCP-004**：用户指定 path、package 或 entrypoint 时，以其为核心，但仍纳入解释该 Runtime 所必需的共享依赖。

### 3.2 Scope 闭包

scope 不只是一组目录。把以下内容纳入“证据闭包”：

- 被选入口直接或间接使用的共享包与协议；
- 影响启动、模型、权限、工具、状态或 Feature Flag 的根配置；
- 直接验证主闭环和高风险行为的测试、fixture 与 mock；
- 解释作者意图或规划的一手文档；
- 必须理解但由外部依赖承担的接口边界。

在 Snapshot 和 Run Manifest 中记录：

- `scope.requested`：用户输入；
- `scope.resolved`：最终包含的路径/package/entrypoint；
- `scope.support_files`：位于核心目录外但影响结论的文件；
- `scope.excluded`：未纳入项、理由和影响；
- `scope.runtime_candidates`：发现的候选及最终选择。

对上述 canonical scope 对象计算 `scope_id`：路径先规范为仓库相对 `/` 形式；对象键按 UTF-8 排序；无语义顺序的数组按各元素 canonical JSON bytes 排序；使用无多余空白、键排序的 UTF-8 JSON 序列化，再计算 SHA-256。格式固定为 `SCOPE-<64 lowercase hex>`。`run_manifest`、主 Snapshot、`00`/A/B frontmatter 必须同值；scope 任一字段变化都必须重算，不能人工复用旧 ID。

- **SCP-005**：不得静默扩大或缩小 scope。任何调整都要更新理由、Snapshot 和 coverage inventory。
- **SCP-006**：仓库过大需要抽样时，记录抽样原则、未覆盖对象及其风险；不得把抽样报告称为全仓库穷尽分析。
- **SCP-007**：所有未纳入 package 都要标为范围外、外部依赖或独立 Runtime，不能无声忽略。

## 4. Source 与 Snapshot 固定

### 4.1 GitHub URL

1. 在本次专用临时根目录克隆。
2. 解析用户 `ref`；未指定时解析远端默认分支。
3. 固定完整 commit SHA。
4. 不自动递归 submodule，不自动下载 Git LFS 对象。
5. 使用完整 SHA 生成源码 permalink，禁止使用漂移 branch 链接。
6. 只清理本次创建、且解析后确认位于临时根内的目录。

- **SNP-001**：临时 clone 只是可丢弃副本，不是执行沙箱。
- **SNP-002**：输出目录不得位于 URL 临时 clone 内。

### 4.2 本地 Git 仓库

- 不切换分支，不 checkout，不 stash，不 clean，不 reset。
- 指定非当前 HEAD 的 `ref` 时，在隔离的本地 clone/archive/worktree 中读取该 ref；不得改动用户工作树。
- 本次进程内解析绝对路径，并记录 sanitized remote、branch、完整 HEAD、requested ref、resolved ref 和 dirty 状态；是否把绝对路径持久化到报告由 `path_disclosure` 决定。
- 列出纳入分析的 tracked、staged 和相关 untracked 文件。
- 只在 untracked 文件位于 scope、通过秘密/大文件过滤且会影响主闭环或结论时纳入；同时记录纳入或排除原因。

### 4.3 非 Git 目录

- **SNP-003**：默认停止正式报告生成，说明无法固定版本。
- **SNP-004**：只有用户明确接受弱证据后，才建立 `SNAP-unversioned-*`；在所有产物醒目标注不可版本化与复现限制。

### 4.4 Snapshot ID

使用以下格式：

- clean Git：`SNAP-<full-sha>`；
- dirty Git：`SNAP-<full-sha>-dirty-<overlay-hash>`；
- 获准的非 Git：`SNAP-unversioned-<YYYYMMDDTHHMMSSZ>-<content-hash>`。

Snapshot 记录至少包含：

| 字段 | 要求 |
|---|---|
| `snapshot_id` | 本次主键 |
| `scope_id` | 第 3.2 节的确定性 scope 标识；与 Run Manifest/frontmatter 同值 |
| `source_kind` | `github` / `local-git` / `local-non-git` |
| `source` | 脱敏后的来源 |
| `source_root` | `path_disclosure=local` 时为本次校验使用的解析后绝对源码根；`redacted` 时为 `null`，绝对根只留在报告包外的临时校验状态 |
| `path_disclosure` | `redacted` / `local`；与 Run Manifest/frontmatter 同值 |
| `requested_ref` / `resolved_ref` | 未指定时使用 `null` 和实际解析值 |
| `baseline_commit` | Git 使用完整 SHA；非 Git 为 `null` |
| `branch` | 无分支或 detached 时为 `null` |
| `repository_dirty` | 布尔值 |
| `overlay_hash` | dirty Git 必填，否则为 `null` |
| `content_hash` | 非 Git 必填 |
| `scope` | 第 3 节的完整 scope 记录 |
| `included_paths` / `excluded_paths` | 含理由和影响 |
| `worktree_changes` | tracked、staged、纳入的 untracked 与删除/重命名 |
| `submodules` / `lfs` / `shallow` | SHA、缺失对象和未取回状态 |
| `generated_vendor_boundary` | 已跳过内容及例外 |
| `created_at` | 带时区的 ISO 8601 时间 |

### 4.5 Dirty overlay 哈希

按以下算法计算，禁止使用不稳定的目录遍历顺序：

1. 对纳入或影响 scope 的每项变化建立记录：`path`、`old_path`、Git XY status、`in_scope`、`content_sha256`、`exclusion_reason`。
2. 将 Git 路径规范为仓库相对路径并使用 `/`；保留 Git 记录的大小写。
3. 对当前内容计算 SHA-256；删除项使用固定值 `DELETED`；无法读取的敏感排除项使用 `EXCLUDED` 并记录理由，不读取内容。
4. 按 `path`、`old_path`、status 的 UTF-8 字节序稳定排序。
5. 把每项序列化为无多余空白、键排序的 UTF-8 JSON line。
6. 对连接后的 bytes 计算 SHA-256，得到 `overlay_hash`。

- **SNP-005**：dirty/untracked SourceRef 必须使用仓库相对 `path`、行号与 `sha256:<content-hash>`；不得用 HEAD permalink 冒充当前内容。只有 `path_disclosure=local` 才额外保存绝对 `local_path`，`redacted` 时该字段为 `null`。
- **SNP-006**：只有确认内容未被 overlay 修改的文件才能引用 baseline commit permalink。
- **SNP-007**：`00`、A、B 必须比较 `run_id + snapshot_id + scope_id`；不得只比较 commit。
- **SNP-008**：Snapshot 同时记录浅克隆、submodule、LFS、generated/vendor 与排除边界；未取回内容不得被写成不存在。

## 5. 安全、只读与动态验证

### 5.1 默认扫描排除

默认不得读取或递归进入：

- `.env`、非示例 `.env.*`、私钥、credential store；
- 浏览器资料、用户 SSH/云凭据和仓库外目标；
- `.git` objects；
- dependency/vendor 目录、build output、缓存、二进制和超大文件；
- 指向仓库或 scope 外部的 symlink、Junction、mount 或 ReparsePoint。

允许读取 `.env.example` 等样例以识别配置键，但不得把样例值当作真实凭据或运行配置。环境变量只记录变量名和代码读取位置，不记录值。

- **SEC-001**：把所有默认排除、阈值和例外写入 Snapshot。
- **SEC-002**：确需检查被排除内容时，先说明必要性、范围和风险；涉及秘密或仓库外目标时必须获得明确授权。
- **SEC-003**：任何输出、日志、SourceRef、命令或错误消息都不得包含 Token、密钥、Cookie、签名 URL 或凭据值。

### 5.2 Verify 模式

| 模式 | 允许行为 |
|---|---|
| `static-only` | 只执行文本、Git、Schema 和不加载项目模块的静态检查；绝不执行目标仓库代码 |
| `safe` | 包含 `static-only`；只有真实 sandbox 强制满足全部隔离条件时，才可自动执行已有依赖下的受控命令 |
| `runtime-approved` | 用户批准准确命令、cwd 和风险后执行；仍优先使用真实 sandbox 或隔离副本，且不得在用户工作树中执行 |

V2 默认 `static-only`。`safe` 的自动执行必须同时强制限制：主机文件访问、网络、凭据、用户环境变量、子进程、时间、CPU、内存、进程数和输出目录。普通 clone、archive 或 disposable copy 不构成执行隔离。任何一项无法强制时，退化为 `static-only`；用户随后授权时，把模式显式改为 `runtime-approved`。

每次动态验证都建立 `VER-*`，逐项记录隔离控制、命令、cwd、开始时间、duration、exit code、result、限制、脱敏输出引用和执行前后工作树状态。

- **SEC-004**：自动安装/更新依赖、修改 lockfile、启动真实服务、连接生产系统、大规模构建、下载模型或数据集不在普通 `runtime-approved` 的隐含范围内；每项都需要单独明确授权。
- **SEC-005**：任何动态命令产生的文件只能位于本次隔离副本或专用输出目录。
- **SEC-006**：运行失败只证明该命令在记录环境中失败；不得直接推出能力不存在。
- **SEC-007**：只删除本次创建且已验证位于专用临时根内的内容；不得删除、清理或修复用户仓库。

### 5.3 Path disclosure

- `redacted`：正式 `00`、A、B、拆分文件和 QA 输出不得包含绝对 source/output/cwd/local_path、用户目录或临时目录。本地 `source` 使用脱敏逻辑标识（如 `local:<repo-name>`），其他位置使用仓库相对路径、固定远端 permalink、内容哈希，或 `<SOURCE_ROOT>/<repo-relative-path>`、`<OUTPUT_ROOT>` 等稳定占位符。`source_root` 与 SourceRef `local_path` 为 `null`；`VER.cwd` 使用符号根加仓库相对路径。临时绝对路径可供本机校验器使用，但不得嵌入报告包。
- `local`：允许正式包记录绝对路径，仅适合用户明确选择的本机私有报告；仍不得暴露秘密，且 handoff 必须提示不可移植和隐私风险。

`path_disclosure` 不改变 Snapshot 内容、SourceRef 行号、hash 或结论，只改变本地路径的呈现。不得为了 redaction 删除证据对象；应保留 repo-relative path/hash 并记录本机路径校验是否完成。

## 6. 证据来源与主张边界

### 6.1 按 Claim 类型选证据

不要使用单一全局优先级覆盖不同材料：

| Claim 类型 | 主要证据 | 不足以单独证明 |
|---|---|---|
| 当前实现与接线 | 固定 Snapshot 的源码、配置、Schema、调用方 | README、目录名 |
| 被断言行为 | 测试定义与 assertion | 测试通过、生产行为 |
| 本次环境行为 | `VER-*`、退出码、受控输出 | 其他环境必然相同 |
| 作者意图 | ADR、仓库官方文档、维护者一手说明 | 仅凭代码形状猜动机 |
| 规划 | Roadmap、明确待办标记、明确的 Issue/PR 状态 | 已经实现或接线 |
| 外部委托 | 本地适配入口、外部边界、一手接口材料 | 外部内部实现细节 |
| 范围性缺失 | `SEARCH-*`、排除范围、限制 | 绝对不存在 |

目标仓库自己的社区 Wiki、博客或自动生成材料只作检索线索，除非用户明确要求，否则不得作为实现真值。外部一手网页证据记录 URL、访问时间、支持的 Claim 和时效限制。

### 6.2 SourceRef 充分性

- **SRC-001**：重要实现 Claim 至少包含 definition SourceRef，以及 registration、construction、callsite、reachability 或 test 中至少一种交叉锚点。
- **SRC-002**：目录级引用只用于拓扑，不得代替具体文件、符号和紧凑行区间。
- **SRC-003**：README 能力声明必须继续检查实现、入口接线、配置门控和测试；未找到时按第 10、11 节分类。
- **SRC-004**：代码路径存在不等于入口可达；默认关闭不等于 latent。条件开启后从真实入口可达时，记录为 wired 并写明条件。
- **SRC-005**：推断 Claim 必须拆成原子命题，列出支撑、反证边界和无法直接证明的部分。
- **SRC-006**：文档、源码、测试和运行冲突时，保留冲突对象；不得用“高优先级”静默覆盖。
- **SRC-007**：高风险或主闭环 Claim 缺少 SourceRef 时，不得进入正式报告。
- **SRC-008**：每条错误、恢复、绕过和终止分支必须标注可达性：当前真实入口可达、仅特定配置可达、仅直接调用可达、需要替换/修改上游后可达，或外部未知。定义存在不得自动投影成主链失败路径。
- **SRC-009**：遇到 timeout、deadline、cancel、shutdown 或 cleanup API 时，分别确认计时从何时开始、限制的是单次等待还是端到端运行、是否取消底层工作、退出清理是否继续等待、异常何时对调用者可见。仓库未实现的库语义必须标为外部委托或未知，不能把局部参数写成全局保证。

### 6.3 正确性评审与 Finding

正确性评审不是把源码形状复述一遍，也不是承诺形式化证明。它在固定 Snapshot 和 scope 内先声明要检查的契约或不变量，再主动寻找可达反例，并把结论与不确定性分开。

三种模式的含义固定如下：

| `correctness_review` | 必须执行 |
|---|---|
| `off` | 不进行系统性缺陷搜索；直接遇到的确定冲突或缺陷仍必须记录，其他关键面标为 `not-assessed` |
| `static-adversarial` | 对主闭环和所有高风险 Mechanism 做静态反例检查；不执行目标代码 |
| `runtime-supported` | 完成全部静态反例检查，并只在 `verify` 已合法允许时增加 `VER-*`；缺少合法运行证据时明确降级限制 |

每个主闭环和高风险 Mechanism 至少检查适用项：输入/输出契约、状态不变量、Tool Call 与 Observation 对应、权限是否先于副作用、部分失败后的半提交、重试幂等、错误传播、timeout/cancel/cleanup、资源在正常/异常/取消路径的释放与 join、终止与进展、重复/乱序/丢失事件、并发丢更新或竞态、Checkpoint 与外部副作用一致性、外部边界失败。确实不适用时记录原因，不用通用风险填充篇幅。

契约依据只使用：一手文档或公开契约、源码断言/不变量、类型或 Schema、测试 assertion、本次 `VER-*`，以及明确标成 inference 的工程约束。没有可靠契约时使用 `contract-unknown` 或 `contract-gap`；不得把个人偏好、代码风格或未经标注的最佳实践写成项目 bug。

测试 assertion 只证明仓库断言了某种期望，不自动成为正确的产品 Oracle。源码与测试一致、但缺少独立需求/协议/不变量依据时，只能说二者一致并标明 `contract-unknown`；测试与更强的一手契约冲突时，可以登记 `test-oracle` Finding，但必须分别展示双方证据。

V2 为每条 Claim 保存 `correctness_review` 对象；不属于行为正确性判断的 Claim 使用 `status=not-assessed` 并说明原因：

```json
{
  "mode": "static-adversarial",
  "status": "no-counterexample-found-in-reviewed-scope",
  "contract": "每个已接受的动作最终只产生一个终态 Observation",
  "contract_basis": ["source-invariant"],
  "counterexample_attempts": ["检查重复终态事件到达可达分派器时的处理"],
  "finding_ids": [],
  "limitations": ["仅完成静态评审，未验证真实并发调度"]
}
```

`no-counterexample-found-in-reviewed-scope` 只表示已记录的反例尝试没有发现问题，不得简写为“正确”或“无 bug”。`confirmed-defect` 必须有确定的契约/不变量违反和可审计证据；静态源码可以确认确定性矛盾，运行复现不是唯一途径。外部语义、并发调度或环境条件仍不充分时使用 `suspected-defect`。

`correctness_review.status` 只使用 `not-assessed`、`no-counterexample-found-in-reviewed-scope`、`suspected-defect`、`confirmed-defect`、`risk-identified`、`contract-unknown`、`accepted-tradeoff`；`contract_basis` 只使用 `first-party-contract`、`source-invariant`、`schema-type`、`test-assertion`、`runtime-observation`、`inference`。`mode` 必须与 `run_manifest.correctness_review` 一致。

Finding 到 Review 的摘要映射固定为：`confirmed-defect → confirmed-defect`、`suspected-defect → suspected-defect`、`robustness-risk → risk-identified`、`contract-gap → contract-unknown`、`accepted-tradeoff → accepted-tradeoff`。同一 Claim 有多个 Finding 时按 `confirmed-defect > suspected-defect > risk-identified > contract-unknown > accepted-tradeoff` 选择摘要状态，同时保留全部 `finding_ids`，不得用摘要覆盖明细。

Finding/Claim 关系必须双向且集合相等：每个 `findings[].claim_ids` 中的 Claim 都必须把该 Finding 放入 `claims[].finding_ids`；每个 `claims[].finding_ids` 也必须反向包含该 Claim；Claim 顶层 `finding_ids` 与 `claim.correctness_review.finding_ids` 必须是同一集合。只要集合非空，`correctness_review.status` 就必须按上一段的最高优先级映射；`not-assessed` 和 `no-counterexample-found-in-reviewed-scope` 不得同时带 Finding。

每个缺陷、风险或契约缺口建立一个 `FND-*`。Finding 与 Claim 不同：Claim 说明实现、接线或行为事实，Finding 说明这些事实相对于显式契约/不变量形成的缺陷、风险或边界。正常且被正确处理的错误分支不是 Finding；错误处理自身违反契约时才是。

## 7. 共享取证流程

按顺序执行；遇到停止条件时不要跳过：

1. **解析输入**：记录参数（包括 `correctness_review`），脱敏 source，确认安全边界。
2. **解析来源**：识别 GitHub、本地 Git 或非 Git；读取仓库级指令与 manifest。
3. **固定 Snapshot**：解析 ref、dirty overlay、submodule/LFS/shallow 和排除项。
4. **解析 scope**：发现 Runtime 候选，形成 scope 闭包；歧义时只询问一次。
5. **建立事实清单**：记录语言、包、入口、配置、测试和顶层边界，不据此直接下 Agent 结论。
6. **执行 Agent 预检**：分别为模型、行动、观察、多步控制建立证据；得到预检状态。
7. **追踪主闭环**：从入口到终止分别记录控制流、数据流、状态流和副作用流；为旁路和失败分支登记真实可达条件，并拆解 timeout/cancel/cleanup 语义。
8. **建立能力矩阵**：检查第 11 节全部能力域，包括缺失项和外部委托。
9. **登记结构对象**：建立 Entity、Flow、State、Test、Term、Mechanism；A 模式再登记 Case。
10. **建立原子 Claim**：为实现、条件、失败、安全、状态、测试、意图和规划分别建 Claim，禁止混成一句复合结论；按第 6.3 节为相关 Claim 建立 `correctness_review`。
11. **检索缺失能力**：为每个范围性否定建立 `SEARCH-*`，记录 terms、symbols、method、scope、排除和限制。
12. **执行可选验证**：严格按 verify 模式；运行一次建一个 `VER-*`。
13. **执行反例驱动评审**：按请求模式检查主闭环与高风险 Mechanism；登记 `FND-*`，并把未评审面和反例尝试写入 Claim。
14. **处理冲突与未知**：保留 docs/code/test/runtime 冲突，记录不能检查的外部边界。
15. **建立 coverage inventory**：列关键节点、关键边、高风险副作用、跨轮/持久状态、终止/恢复条件及覆盖状态，同时标明正确性评审覆盖。
16. **冻结 Ledger**：通过第 13 节完成门后，才允许 A/B 开始正式渲染。

- **WF-001**：`mode=both` 时只能共享一份 Ledger。并行写作者不得自行选择 ref、scope 或另建 Claim 集合。
- **WF-002**：写作者发现缺口时，把证据请求返回共享取证层；Ledger 更新并重新校验后再继续 projection。
- **WF-003**：任何“完整”“全部”“默认可用”“安全”“通过”措辞都必须由 Ledger 中相应对象支撑。
- **WF-004**：对 Tool/Provider/Node/Handler 注册表、依赖容器或其他可调用对象集合，既检查默认定义，也检查运行时可变性。若同进程调用方、插件、热加载、猴子补丁或公开赋值能替换成员，必须把“默认接线”和“实际执行时身份”拆成不同 Claim，并记录写入点、替换时机、权限、信任边界和可造成的副作用；不能因默认表是静态字面量就断言实际调用目标固定。

## 8. Canonical JSON Ledger

### 8.1 `00` 的权威性

`00-源码取证索引.md` 是唯一权威记录。它必须以 YAML frontmatter 开头，至少包含：

`report_schema_version`、`skill_version`、`run_id`、`source`、`snapshot_id`、`scope_id`、`baseline_commit`、`dirty`、`scope`、`mode`、`depth`、`language`、`verify`、`correctness_review`、`path_disclosure`、`generated_at`。新运行固定 `report_schema_version: 2`；本合同对应 suite 目标 `2.0.0-rc.1`，`skill_version` 记录实际调用的 suite 版本。

在 `00` 中放置且只放置一个 canonical JSON Ledger，使用精确哨兵：

````text
<!-- BEGIN_ANALYZE_AGENT_LEDGER_V2 -->
```json
{
  "schema_version": 2,
  "run_manifest": {},
  "snapshots": [],
  "source_refs": [],
  "claims": [],
  "findings": [],
  "entities": [],
  "flows": [],
  "states": [],
  "tests": [],
  "verifications": [],
  "searches": [],
  "terms": [],
  "cases": [],
  "mechanisms": [],
  "diagrams": [],
  "capabilities": [],
  "coverage": [],
  "qa": {}
}
```
<!-- END_ANALYZE_AGENT_LEDGER_V2 -->
````

- **LED-001**：V2 的 14 个核心数组键 `snapshots`、`source_refs`、`claims`、`findings`、`entities`、`flows`、`states`、`tests`、`verifications`、`searches`、`terms`、`cases`、`mechanisms`、`diagrams` 必须始终存在；没有对象时使用空数组。
- **LED-002**：`run_manifest`、`capabilities`、`coverage` 和 `qa` 也必须存在；不得用缺键表达未知。
- **LED-003**：JSON 使用 UTF-8、双引号、合法 JSON；禁止注释、尾逗号、`NaN`、重复键和 JSON 外的权威对象定义。
- **LED-004**：未知单值使用 `null`；未知与“空集合”语义不同。列表字段始终使用数组，不用逗号拼接字符串。
- **LED-005**：时间使用带时区 ISO 8601；内容哈希使用 `sha256:<lowercase-hex>`。

### 8.2 Run Manifest

`run_manifest` 至少包含：

`report_schema_version`、`skill_version`、`run_id`、`source`、`requested_ref`、`snapshot_id`、`scope_id`、`baseline_commit`、`dirty`、`scope`、`mode`、`depth`、`language`、`verify`、`correctness_review`、`path_disclosure`、`preflight_status`、`generated_at`、`limitations`。

frontmatter 与 `run_manifest` 的同名字段必须完全一致。

对 Git Snapshot，`frontmatter.baseline_commit`、`run_manifest.baseline_commit` 与主 `snapshots[].baseline_commit` 必须是同一个完整 SHA；非 Git 时三处都为 `null`。V2 不再使用含义重叠的 frontmatter `commit` 别名。

`scope_id` 和 `path_disclosure` 也必须在 `00`/A/B frontmatter、`run_manifest` 与主 Snapshot 中完全相同。

V2 的 `qa.correctness_review` 至少记录：`mode`、独立评审者或方法、`reviewed_mechanism_ids`、`counterexample_attempts`、`finding_ids`、`unassessed_surfaces`、`result` 和 `limitations`。`mode` 必须与 `run_manifest.correctness_review` 相同；`result` 只使用 `not-performed`、`partial`、`completed-static`、`completed-runtime-assisted`、`blocked`。这个 QA 记录与原始源码复核共同承担验收，不能用空对象冒充执行过评审。

`mode/result` 合法组合固定如下：

- `off`：使用 `not-performed`；直接遇到的 Finding 仍记录，但不得声称系统评审完成。
- `static-adversarial`：全部必查面完成时用 `completed-static`；只完成一部分用 `partial`；无法开展用 `blocked`；不得用 `completed-runtime-assisted`。
- `runtime-supported`：静态必查面完成且至少有一个合法关联 `VER-*` 时用 `completed-runtime-assisted`；静态面完成但运行证据因 verify/授权边界不可得时用 `completed-static` 并在 limitations 明确“runtime support unavailable”；部分完成用 `partial`，无法开展用 `blocked`。

`completed-static|completed-runtime-assisted` 要求主闭环和所有高风险 Mechanism 的相关 Claim 不再是 `not-assessed`；`partial|blocked` 必须列出 `unassessed_surfaces`；任何 result 都不能把单个 Claim 的无反例结论扩大为全项目正确。

### 8.3 Projection 规则

`00` 的人类可读表格和 A/B 中的表格、Source Index、状态卡都是 Ledger 的只读 projection：

- 可以选取、排序、分组或重复展示 canonical 字段；
- 不得创建未进入 Ledger 的 ID、状态、SourceRef、关系或运行结果；
- 同一字段一旦展示，值必须与 canonical record 相同；
- 展示层补充解释时必须引用相关 Claim，且不得改变 Claim 语义；
- A/B 可以链接彼此，但单独模式不得依赖未生成文件；
- 新证据必须先更新 Ledger，再重新生成相关 projection。

- **LED-006**：A/B 只拥有叙事和呈现，不拥有事实主权。
- **LED-007**：V2 Validator 至少强制 B 覆盖全部 canonical SourceRef、Finding、Entity、Flow、State、Test 与 Verification ID。无法从自由文本稳定解析的展示字段由独立语义评审按 ID 抽查同值性；发现不一致仍是 hard fail，不能因机械解析困难而跳过。
- **LED-007A**：V2 正式包含 `findings`、Claim 中的 `correctness_review` 和 `finding_ids`，不得把它们静默塞入 V1。读取 V1 包时只允许把正确性维度解释为派生状态 `legacy-not-assessed`，不得回写、伪造 Finding 或推断“未发现问题”；V1 与 V2 只能比较双方共有的架构维度。新生成包不得使用 V1 sentinel。

### 8.4 ID 与引用

使用以下命名空间：

| 对象 | ID 格式 |
|---|---|
| Snapshot | `SNAP-*` |
| SourceRef | `SRC-001` |
| Claim | `CLM-001` |
| Finding | `FND-001` |
| Entity | `ENT-<DOMAIN>-001` |
| Flow | `FLOW-001` |
| State | `STATE-001` |
| Test | `TST-001` |
| Verification | `VER-001` |
| Search | `SEARCH-001` |
| Term | `TERM-001` |
| Case | `CASE-A-001` |
| Mechanism | `MEC-001` |
| Diagram | `DGM-001` |
| Capability | `CAP-001` |
| Coverage item | `COV-001` |

- **LED-008**：ID 在各自数组内唯一且不可复用；A/B 使用同一 `MEC-*` mechanism key。
- **LED-009**：所有引用使用 ID 数组；被引用对象必须存在于同一 Ledger。
- **LED-010**：除 Snapshot 外的事实对象应包含 `snapshot_id`，不得跨 Snapshot 混用。
- **LED-011**：仓库路径统一存储为使用 `/` 的仓库相对路径；dirty/untracked 本地证据只有在 `path_disclosure=local` 时额外保存绝对 `local_path`，`redacted` 时该字段为 `null`。

## 9. 对象 Schema 与引用规则

下表给出每类对象的最小字段。可以增加字段，但不得删除、改名或改变这些字段的语义。

| 数组 / 主键 | 最小字段 | 引用规则 |
|---|---|---|
| `snapshots` / `snapshot_id` | 第 4.4 节字段 | `run_manifest.snapshot_id` 必须解析到唯一对象 |
| `source_refs` / `source_ref_id` | `snapshot_id`、`kind`、`path`、`local_path`、`symbol`、`line_start`、`line_end`、`commit`、`url`、`role`、`content_hash`、`conditions` | clean permalink 固定完整 SHA；dirty/untracked 禁止 HEAD permalink |
| `claims` / `claim_id` | `snapshot_id`、`claim`、`type`、`summary_status`、`implementation_state`、`evidence_basis`、`runtime_result`、`conflict`、`conditions`、`primary_source_refs`、`cross_source_refs`、`entity_ids`、`flow_ids`、`state_ids`、`test_ids`、`verification_ids`、`search_ids`、`limitations`、`used_in`、`correctness_review`、`finding_ids` | Claim 必须原子化；实现状态不替代正确性状态；Finding 引用必须解析 |
| `findings` / `finding_id` | `snapshot_id`、`title`、`category`、`status`、`severity`、`severity_rationale`、`confidence`、`expected_behavior`、`expected_basis`、`actual_behavior`、`violated_invariant`、`trigger_conditions`、`reachability`、`impact`、`primary_source_refs`、`cross_source_refs`、`claim_ids`、`entity_ids`、`flow_ids`、`state_ids`、`test_ids`、`verification_ids`、`counterevidence`、`limitations`、`used_in` | 状态、契约、实际行为、触发、影响与证据分开；不得以风格偏好充当缺陷 |
| `entities` / `entity_id` | `snapshot_id`、`symbol`、`kind`、`definition_source_ref_ids`、`export_source_ref_ids`、`registration_source_ref_ids`、`construction_source_ref_ids`、`reachability_source_ref_ids`、`responsibility`、`owner_entity_ids`、`called_by_entity_ids`、`calls_entity_ids`、`inputs`、`outputs`、`reads_state_ids`、`writes_state_ids`、`side_effects`、`lifecycle`、`conditions`、`boundary`、`failure_terminal_behavior`、`claim_ids`、`test_ids` | definition、registration、construction 与 reachability 分开记录；不适用者使用空数组 |
| `flows` / `flow_id` | `snapshot_id`、`type`、`from_entity_id`、`to_entity_id`、`lane_process`、`trigger`、`payload`、`reads_state_ids`、`writes_state_ids`、`conditions`、`side_effects`、`error_terminal`、`source_ref_ids`、`claim_ids` | `type` 只能是 `control`、`data`、`state`、`side-effect`；两端 ID 必须存在，外部边界使用显式 external Entity |
| `states` / `state_id` | `snapshot_id`、`owner_entity_ids`、`representation`、`initial_state`、`storage`、`reader_entity_ids`、`writer_entity_ids`、`transition_flow_ids`、`persistence`、`concurrency_consistency`、`recovery_expiry_compaction`、`source_ref_ids`、`claim_ids` | 所有 transition 必须解析到 `FLOW-*` |
| `tests` / `test_id` | `snapshot_id`、`name`、`definition_source_ref_id`、`level`、`subject_entity_ids`、`subject_flow_ids`、`fixtures_mocks`、`claim_ids`、`proves`、`does_not_prove` | 只表示仓库已有测试，不表示本次通过 |
| `verifications` / `verification_id` | `snapshot_id`、`command`、`cwd`、`sandbox_controls`、`started_at`、`duration_ms`、`exit_code`、`result`、`target_test_ids`、`target_claim_ids`、`limitations`、`output_ref`、`before_state`、`after_state` | `passed`/`failed` Claim 必须引用相应 `VER-*` |
| `searches` / `search_id` | `snapshot_id`、`capability_domain`、`scope`、`excluded_paths`、`terms`、`symbols`、`methods`、`result`、`limitations` | `not-found-in-scope` Claim 必须引用至少一个完整 Search |
| `terms` / `term_id` | `snapshot_id`、`zh_name`、`en_name`、`project_definition`、`first_occurrence_by_artifact`、`similar_concepts`、`common_misconceptions`、`claim_ids` | 每个重要术语只定义一次，展示层按模式投影 |
| `cases` / `case_id` | `snapshot_id`、`goal`、`evidence_kind`、`start_boundary`、`end_boundary`、`applicable_conditions`、`steps`、`claim_ids` | 仅 A 需要；每个 Step 至少有 `step_id`、`stage`、input/output、state reads/writes、side effect、condition、SourceRef、Claim、next/terminal |
| `mechanisms` / `mechanism_id` | `snapshot_id`、`mechanism_key`、`depth_coverage`、`main_loop_position`、`coverage_status`、`used_in_a`、`used_in_b`、`a_sections`、`b_sections`、`claim_ids`、`deferred_or_na_reason` | A/B 共用稳定 key；普通 DTO/样板不得膨胀成独立机制 |
| `diagrams` / `diagram_id` | `snapshot_id`、`artifact`、`section`、`kind`、`node_mappings`、`edge_mappings`、`claim_ids` | 每个 node mapping 指向 Entity/State/Claim；每个 edge mapping 指向 Flow/Claim；图中关键元素不得无映射 |
| `capabilities` / `capability_id` | `snapshot_id`、`domain`、`summary_status`、`claim_ids`、`search_ids`、`impact`、`report_sections` | 第 11 节每个域必须有一项 |
| `coverage` / `coverage_id` | `snapshot_id`、`kind`、`subject_ids`、`risk`、`core_status`、`deep_status`、`deferred_reason` | 覆盖关键节点、边、副作用、跨轮状态、终止/恢复条件 |

补充约束：

- SourceRef `kind` 只使用 `source`、`test`、`config`、`schema`、`migration`、`docs`、`runtime`、`generated`、`vendor`。
- SourceRef `role` 只使用 `definition`、`export`、`registration`、`construction`、`entrypoint`、`callsite`、`reachability`、`implementation`、`configuration`、`schema-contract`、`test-assertion`、`runtime-observation`、`author-intent`、`planning`、`external-boundary`、`correctness-contract`、`correctness-actual`、`counterevidence`、`other`；使用 `other` 时必须在 conditions 或关联 Claim limitation 解释。
- Entity `kind` 只使用 `entrypoint`、`composition-root`、`interface`、`controller`、`agent-runtime`、`graph-node`、`scheduler`、`model-provider`、`tool`、`registry`、`policy`、`executor`、`context-builder`、`state-store`、`session-store`、`memory-store`、`checkpoint-store`、`worker`、`subagent`、`extension-loader`、`adapter`、`protocol`、`queue`、`event-bus`、`repository`、`configuration`、`observability`、`external-service`、`data-model`、`test-fixture`、`other`。
- Diagram `kind` 只使用 `architecture`、`control-flow`、`data-flow`、`state-machine`、`sequence`、`trust-boundary`、`deployment`、`other`。
- Coverage `kind` 只使用 `critical-node`、`critical-edge`、`high-risk-side-effect`、`cross-turn-state`、`persistent-state`、`terminal-recovery`、`correctness-review`、`other`。
- 其他 `kind`、`role`、`type`、状态值和 evidence basis 使用本文件对应枚举；不得发明近义拼写。
- 关联缺失时使用空数组；字段不适用时使用 `null` 并在 limitations 或 reason 中解释。
- SourceRef 行号为 1-based、闭区间、紧凑范围；不得用整文件范围代替具体锚点。
- `conditions` 应记录 mode、platform、Feature Flag、权限、配置或版本；默认值与启用条件分开。
- `conflict` 使用结构化数组；无冲突时为空数组，有冲突时每项至少包含冲突双方 SourceRef、冲突内容和当前可确认边界。
- Finding `status` 只使用 `confirmed-defect`、`suspected-defect`、`robustness-risk`、`contract-gap`、`accepted-tradeoff`；`accepted-tradeoff` 必须有一手材料明确接受该取舍，不能从代码形状猜作者意图。
- Finding `category` 只使用 `logic`、`state-consistency`、`concurrency-ordering`、`error-propagation`、`retry-idempotency`、`cancellation-cleanup`、`termination-liveness`、`permission-ordering`、`persistence-recovery`、`external-contract`、`test-oracle`、`other`。
- Finding `expected_basis` 使用与 `correctness_review.contract_basis` 相同的枚举；如果只有 `inference`，默认不能形成 `confirmed-defect`，除非同时给出可审计的系统不变量违反。
- Finding `severity` 只使用 `critical`、`high`、`medium`、`low`、`informational`、`unknown`，并用 `severity_rationale` 基于可达性和影响解释；`confidence` 只使用 `high`、`medium`、`low`。
- Finding `reachability` 使用 `current-entrypoint`、`conditional-entrypoint`、`direct-call-only`、`requires-replacement-or-modification`、`external-unknown`；静态可疑路径不得自动写成当前用户可触发。
- `correctness_review=off` 不得删除已经直接发现并能取证的 Finding；它只表示未系统搜索剩余缺陷。
- Diagram projection 必须有可解析的 `Diagram Mapping`；Mermaid 内部短 ID 不能替代 Ledger 映射。
- `CASE-A-001.steps[].stage` 只能使用 `input`、`model`、`action`、`observation`、`state-update`、`terminal`；一个 Step 可使用字符串或字符串数组。主案例合计必须覆盖六种 stage，实际项目中的 Graph/事件节点可以映射到这些语义阶段。

### 9.1 Mechanism 基线与稳定 key

- **MEC-KEY-001**：在应用 `core` 或 `deep` 深度前，先按同一 Snapshot、scope 和准入规则冻结 `core mechanism baseline`。`deep` 可以新增机制，不能合并、改名或删除 baseline 中任何机制。
- **MEC-KEY-002**：`mechanism_key` 不使用自由文本摘要。优先从机制的主要可达本地锚点确定，格式为 `<repo-relative-path>#<qualified-symbol>@<role>`；路径使用 `/`，symbol 保留源码拼写，role 使用稳定短名，例如 `agent-loop`、`model-boundary`、`action-executor`、`permission-policy`、`context-state`、`session-memory`、`multi-agent`、`extension-loader`、`reliability-terminal`、`interface`、`observability`、`test-contract`、`platform-boundary` 或 `project-special`。
- **MEC-KEY-003**：主锚点选择顺序是：拥有生命周期且从入口可达的 Entity → 注册/组合根 → 本地外部适配入口。不要把 commit、行号、一次运行生成的 ID、depth 或中文概括写入 key。
- **MEC-KEY-004**：同一机制跨多个文件时选择一个生命周期 owner 作为主锚点，其余文件进入 SourceRef/Entity 关系；不要分别生成近义 key。外部委托使用本地 adapter symbol，不用不可见的外部内部函数。
- **MEC-KEY-005**：core/deep 比较以 key 集合为准。若同一 Snapshot 的独立运行产生近义但不同 key，判为稳定性失败并修正规则或 Ledger；不得用人工语义别名假装满足超集。
- **MEC-KEY-006**：`depth_coverage` 只记录展开差异；不能通过改 key 表示 deep。小项目 baseline 集合相同时，deep 必须在 branch、condition、SourceRef、Entity/Flow、状态或失败路径中有可审计的严格增加。

## 10. Claim 状态映射

### 10.1 正交字段

每个 Claim 同时记录：

- `implementation_state`：`wired-local` / `latent-local` / `wired-external` / `planned` / `not-found` / `unknown`；
- `evidence_basis`：`source` / `config` / `test` / `docs` / `runtime` / `inference`，使用数组；
- `runtime_result`：`passed` / `failed` / `not-run` / `not-applicable`；
- `summary_status`：下表八类之一；
- `conditions`、`conflict` 和 `limitations`。

### 10.2 摘要状态 hard-fail 规则

| `summary_status` | 必须满足 |
|---|---|
| `verified-wired` | `implementation_state=wired-local`；有 definition 加 registration/construction/callsite/reachability 证据 |
| `implemented-latent` | `implementation_state=latent-local`；有 definition；没有可达接线；不能只因默认关闭而判 latent |
| `delegated-external` | `implementation_state=wired-external`；有本地适配入口与明确外部边界 |
| `docs-only` | 未发现实现；basis 含 `docs`；有实现检索记录；不得只含 source/config/runtime |
| `planned` | `implementation_state=planned`；有 Roadmap、明确待办标记、Issue/PR 或一手计划证据 |
| `inferred` | 核心命题主要依赖 `inference`；列支撑、反证边界和限制 |
| `not-found-in-scope` | `implementation_state=not-found`；引用完整 `SEARCH-*` |
| `unknown` | `implementation_state=unknown`；明确材料缺口与下一步验证方法 |

按以下方式避免混合 Claim：

- 把“实现已接线”和“作者为什么这样设计”拆成两个 Claim；前者可为 `verified-wired`，后者可为 `inferred`。
- 文档明确说“计划实现”时使用 `planned`，不要同时使用 `docs-only`。
- 外部能力从本地入口可达时使用 `delegated-external`，不要因看不到外部内部源码改成 `unknown`；未知只描述无法观察的外部细节。
- 默认关闭但条件开启后可达时仍为 wired，把默认值和条件写入 `conditions`。

### 10.3 运行结果独立显示

- `runtime_result=passed|failed` 必须引用至少一个 `VER-*`。
- 没有 `VER-*` 时只能使用 `not-run` 或 `not-applicable`。
- 面向初学者的简化标签只折叠实现/证据，不得隐藏运行结果：
  - `verified-wired` → “接线已核实”；
  - `implemented-latent` → “实现存在但未接线”；
  - `delegated-external` → “外部已接线”；
  - `docs-only` → “仅文档声明”；
  - `planned` → “规划中”；
  - `inferred` → “工程推断”；
  - `not-found-in-scope` → “本范围未发现”；
  - `unknown` → “未知”。
- 另行显示“本次运行：通过 / 失败 / 未运行 / 不适用”。“接线已核实”绝不等于“本次运行通过”。

### 10.4 正确性结果独立显示

- `summary_status` 只描述实现/接线证据，`runtime_result` 只描述一次命令，`correctness_review.status` 只描述限定评审；三者分别展示。
- 面向初学者时把 `verified-wired` 写成“接线已核实”，禁止单独折叠成可能暗示质量结论的“已验证”。
- `confirmed-defect` 与 `suspected-defect` 都必须链接 `FND-*`；前者需要明确的契约违反，后者必须写清不确定来源和进一步确认方法。
- 测试通过最多支持该测试覆盖的条件；不能推出 Finding 已消失，也不能推出未覆盖路径没有 bug。

## 11. Agent 能力矩阵与缺失能力协议

### 11.1 固定能力域

无论能力存在、缺失、规划中还是外部委托，都为以下各域建立 `CAP-*`：

| 域 | 核心检查 |
|---|---|
| Agent Loop | 谁推进下一步、处理 Observation、决定终止？ |
| Tool / Action | 怎样定义、注册、选择、校验、执行和返回观察？注册表能否在运行时被替换，谁有替换权限？ |
| Context | 模型上下文由什么组成，怎样裁剪、压缩、缓存？ |
| Session / Memory | 临时会话、跨轮状态和长期记忆怎样区分、保存和恢复？ |
| Permission / Safety | 动作在哪里被允许、询问、拒绝、隔离和审计？ |
| Multi-agent | 子 Agent 怎样创建、调度、通信、汇总和终止？ |
| Extensibility | Tool、Node、Provider、Plugin、Hook、Skill 或外部协议怎样扩展？ |
| Model / Provider | Provider 差异和流式事件在哪里被吸收？ |
| Persistence | 哪些状态持久化，恢复点和一致性边界是什么？ |
| Reliability | 超时、重试、取消、幂等、恢复和降级怎样处理？ |
| Interfaces | CLI、Web、API、IDE 或消息入口怎样汇入核心？ |
| Observability | 日志、Trace、Metric、错误和审计怎样关联一次运行？ |
| Testing / Deployment | 怎样验证、构建、发布和运行核心闭环？ |

### 11.2 缺失能力搜索

在写任何缺失结论前：

1. 定义待查能力及其项目可能使用的同义词。
2. 搜索源码、配置、Schema、注册表、入口、Feature Flag、测试和一手文档。
3. 检查是否由外部框架、生成代码、submodule、LFS 或未取回依赖承担。
4. 记录 scope、排除路径、terms、symbols、方法、结果和限制，建立 `SEARCH-*`。
5. 根据证据选择 `docs-only`、`planned`、`delegated-external`、`not-found-in-scope` 或 `unknown`。

- **MISS-001**：没有 `SEARCH-*` 不得使用 `not-found-in-scope`。
- **MISS-002**：未扫描目录、外部依赖、闭源服务、缺失 submodule/LFS 只能形成限制或 unknown，不能形成绝对否定。
- **MISS-003**：文档声明但实现未找到时使用 `docs-only`；文档明确写未来计划时使用 `planned`。
- **MISS-004**：本地适配层已接线、核心行为在外部时使用 `delegated-external`，同时记录本地可见边界。

### 11.3 缺失能力卡

为每个缺失或不适用能力保留报告章节，并投影以下字段：

`状态 → 检查范围 → 排除范围 → 检索模式/符号 → 实际发现 → 当前替代或外部承担者 → 对主闭环和系统边界的影响 → 进一步验证方法`

- **MISS-005**：不得生成空壳章节，也不得为了填充固定骨架而发明功能。
- **MISS-006**：`core` 与 `deep` 都保留缺失能力；`deep` 扩大搜索范围，但仍受 scope 和安全边界约束。
- **MISS-007**：缺失能力卡、`CAP-*`、`SEARCH-*` 和相关 Claim 的状态与引用必须一致。

## 12. 运行证据措辞

严格使用以下边界：

- “仓库包含测试”不等于“本次测试通过”。
- “代码路径存在”不等于“真实入口可达”。
- “入口可达”不等于“默认启用”。
- “命令被调用”不等于“命令成功”。
- “类型检查通过”不等于“运行时行为已验证”。
- “本次命令失败”不等于“能力不存在”。
- “外部已接线”不等于“已检查外部内部实现”。

每个运行结论都要同时给出：命令、cwd、隔离环境、关键条件、exit code、结果、限制和 `VER-*`。只保留必要的脱敏输出摘要；不得复制秘密或无关长日志。

## 13. 共享取证完成门

只有全部满足后，才能把 Ledger 交给 A/B 渲染：

- **GATE-001**：预检状态是 `confirmed-agent`，或用户已接受 `agent-adjacent-accepted`。
- **GATE-002**：`run_id`、Snapshot、scope、ref、dirty overlay 与排除边界均已固定。
- **GATE-003**：`00` 中存在且只存在一个合法 canonical JSON Ledger，所有必需数组键存在。
- **GATE-004**：所有 ID 唯一，引用可解析，所有事实对象绑定同一 Snapshot。
- **GATE-005**：主闭环的控制、数据、状态、副作用和终止边界均有 Claim 与 SourceRef，或明确 unknown/外部边界。
- **GATE-006**：固定能力矩阵完整；每个缺失能力都有 `SEARCH-*` 和缺失能力卡所需字段。
- **GATE-007**：所有高风险和关键 Claim 满足 SourceRef 充分性；无证据强结论被移除或降级。
- **GATE-008**：每个 `passed`/`failed` 都引用 `VER-*`；只有测试定义时没有“通过”措辞。
- **GATE-009**：coverage inventory 包含关键节点、边、副作用、跨轮/持久状态、终止/恢复条件及未覆盖原因。
- **GATE-010**：未修改用户仓库、未越过 verify 权限、未泄露秘密；所有临时清理目标均经过路径验证。
- **GATE-011**：docs/source/test/runtime 冲突和无法检查的外部边界均已保留，不被静默覆盖。
- **GATE-012**：`run_manifest.correctness_review` 与输入一致；主闭环和高风险 Mechanism 按该模式记录反例尝试、Finding 或未评审限制。
- **GATE-013**：所有 `FND-*` 都有 Expected/Actual、触发条件、可达性、影响、置信度与 SourceRef；A/B 投影不把接线、测试通过或“未发现反例”写成实现正确。
- **GATE-014**：`scope_id` 在 canonical scope 重算后与 `00`/A/B、Run Manifest、Snapshot 同值；`path_disclosure` 同值且 `redacted` 包不含绝对本地路径。

任一完成门失败时，继续取证、显式降级或停止；不得把不完整 Ledger 伪装为正式报告的事实底座。
