# Agent 源码分析与横向比较 Skills

[![CI](https://github.com/bluegodg/agent-project-analysis-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/bluegodg/agent-project-analysis-skills/actions/workflows/ci.yml)

[English](README.en.md)

> 把陌生的 Agent 代码库，变成你能读懂、能追到源码，也能放在同一尺度下比较的工程地图。

`agent-project-analysis-skills` 是一套面向 Codex 的 Agent 源码分析、架构学习、实现风险审查与多项目横向比较工具。给它一个本地仓库或 GitHub URL，它不会只复述 README，而是沿着真实入口和固定源码快照，追踪模型、Agent Loop、工具、Observation、状态更新、权限边界以及失败恢复，把隐藏在代码里的控制链整理成详细、清晰、可验证的报告。

它先用 A 类报告把系统讲懂，再用 B 类报告把源码找准，并用 `00` Canonical Ledger 保存可复核的证据；当你需要研究多个项目时，配套的横向比较 Skill 会在同一证据口径下比较机制，而不是简单拼接项目介绍、罗列功能或凭印象打分。

[下载最新候选版](https://github.com/bluegodg/agent-project-analysis-skills/releases/tag/v2.0.0-rc.1) · [安装](#安装) · [开始分析](#使用) · [理解证据边界](#客观性与正确性边界)

当前候选版本：`2.0.0-rc.1`。运行要求：Python 3.10+ 与 Git；Python 工具仅使用标准库。

仓库包含两个可以分别安装、但通过报告契约连接在一起的 Skill：

- `analyze-agent-project`：固定源码 Snapshot，生成 `00` 证据账本、A 类认知架构报告和 B 类源码系统地图。
- `compare-agent-projects`：只消费前一个 Skill 生成并验证过的 `both + deep` 标准包，输出一份按机制组织的跨项目深度对比报告。

## 一次分析，你会得到什么？

| 你想解决的问题 | 对应产物 | 它负责什么 |
|---|---|---|
| 第一次接触陌生 Agent 项目，想真正看懂它 | A 类认知架构报告 | 用小白也能理解的语言讲清 Agent Loop、工具、上下文、状态、权限、多 Agent 和失败路径 |
| 已经理解概念，想一路追到源码 | B 类源码系统地图 | 把架构概念映射到文件、符号、调用链、状态流和精确 SourceRef |
| 想判断报告结论是否有依据 | `00-源码取证索引.md` | 固定 Snapshot、Scope、Claim、Finding、Test 与 Verification，保存唯一事实账本 |
| 怀疑“代码接上了，但逻辑可能仍有问题” | `FND-*` 正确性发现 | 区分接线、运行证据、预期行为、实际行为、影响、置信度和限制 |
| 想比较两个或更多 Agent 项目 | 横向比较报告 | 在统一证据口径下比较控制权、状态所有权、失败语义、设计收益与代价 |

如果这套工具帮你少走了源码摸索的弯路，欢迎点一下右上角的 **Star**。这既方便你以后找回来，也能让我知道哪些 Agent 分析与比较能力值得继续完善。

```mermaid
flowchart LR
    S["Agent 源码仓库"] --> AN["analyze-agent-project"]
    AN --> L["00 Canonical Ledger"]
    AN --> A["A 认知架构报告"]
    AN --> B["B 源码系统地图"]
    L --> C["compare-agent-projects"]
    A --> C
    B --> C
    C --> R["跨项目机制级对比报告"]
```

## 为什么是两个单项目报告？

A 类报告负责“把系统讲懂”。它高度针对 Agent 项目组织内容，从开始与定位，进入对话和 Agent Loop，再依次解释 Tool/Action/Observation、Context、Session/Memory/Checkpoint、多 Agent、可扩展性、权限与安全、内部机制、基础设施以及源码阅读路线。读者按完全没有 Agent 基础来对待；任何架构相关概念都必须解释它是什么、为什么需要、谁创建和调用、输入输出、状态变化、失败与终止边界，以及源码证据。

B 类报告负责“把源码找准”。它以固定版本的 SourceRef、Entity、Flow、State、Test、Verification、配置条件和失败路径为中心，建立可以从架构概念下钻到文件、符号和行号的系统地图。

两者共享 `00-源码取证索引.md` 中唯一的 Canonical Ledger，但拥有不同的叙事职责。横向比较 Skill 不能跳过这一步直接凭 README 或印象比较项目。

## 两个 Skill 的数据契约

兼容的上游分析包应包含：

```text
00-源码取证索引.md
A-认知架构报告.md
B-源码系统地图.md
```

三份文件必须共享 `run_id`、`snapshot_id`、mode 和 depth；V2 还必须共享 `scope_id`、`correctness_review` 与 `path_disclosure`。源码身份、完整 commit 和完整 scope 由 `00`/Canonical Ledger 统一持有，A/B 通过这些共享标识和 `evidence_index` 绑定到 `00`，并不各自复制整份 scope。比较输入要求 `mode=both`、`depth=deep`，且本轮匹配 Validator 复验没有 hard failure 或 warning。

`compare-agent-projects` 先读 `00` 的事实和边界，再读 A 的因果解释，最后读 B 的源码导航。它不把多份项目介绍简单拼接，而是围绕相同工程问题比较主链、控制权、状态所有权、失败语义、条件、设计收益和代价。

## 客观性与正确性边界

本套件强制区分四个问题：

1. 源码里有没有定义；
2. 定义是否从真实入口接线可达；
3. 本轮是否真的运行过相关命令；
4. 实现行为是否满足预期契约。

`verified-wired` 只能翻译成“接线已核实”，不能翻译成“实现正确”。已经接线的代码仍可能存在条件写反、状态错写、异常吞噬、非幂等重试、竞态、资源泄漏、取消不完整、权限检查时序错误或恢复不一致。

公开版用 `FND-*` 记录正确性发现，明确 Expected、Actual、触发条件、入口可达性、影响、严重度、置信度、反证和限制。没有独立需求 Oracle 时，即使代码和测试一致，也不能断言符合真实产品需求。审查范围内没有找到反例，也不能写成“项目没有 Bug”。

因此，这是一套源码学习、证据地图和限定范围正确性审查工具，不是形式化证明、完整安全审计或生产质量认证。

生成报告可能披露源码结构，并可能引用少量必要代码。私有源码生成的报告默认也应视为私有；报告第 0 章应记录目标仓库许可证，长代码优先链接固定 commit，公开前检查 attribution/NOTICE 要求。没有找到明确再分发许可时，不能因为仓库“公开可访问”就推定可以转载其代码或文档。

## 安装

克隆仓库后，一次安装两个 Skill：

```powershell
.\scripts\install.ps1
```

macOS/Linux：

```bash
./scripts/install.sh
```

脚本会先校验仓库，再严格按声明过的 Skill 包清单安装到 `${CODEX_HOME}/skills`；未设置 `CODEX_HOME` 时安装到 `~/.codex/skills`。默认不覆盖同名 Skill，需要覆盖时显式使用 `-Force` 或 `--force`。

手动安装时优先使用已经验证的 Release ZIP，并保留其中两个顶层 Skill 目录名。不要把任意开发工作树中的整个 `skills/` 直接复制到正在使用的 Agent 目录，因为其中可能存在安装器和发布器会拒绝的未声明本地文件。

## 使用

单项目分析，默认同时生成 A、B：

```text
使用 $analyze-agent-project 分析 <本地路径或 GitHub URL>，
mode=both，depth=deep，verify=static-only。
```

横向比较：

```text
使用 $compare-agent-projects 比较 <分析包1>、<分析包2>……，
按机制而不是按项目分章。
```

旧分析包没有正确性审查字段时仍可用于架构比较，但必须标为 `legacy-not-assessed`。横向报告不得把“没有 Finding”写成“没有缺陷”，也不得按 Finding 数量给项目评分或排名。

## 安全默认值

- 默认优先静态分析；没有真正的强隔离 Sandbox 时，不执行目标项目。
- V2 默认 `verify=static-only`、`path_disclosure=redacted`；绝对本地路径只保留在临时校验状态，不进入正式报告包。
- 不修改目标 worktree，不 checkout、stash、clean、reset 或安装依赖。
- 不把测试文件存在写成测试通过；实际执行必须单独记录 `VER-*`。
- 不读取或输出密钥、令牌、凭据和生产数据。
- 输出目录应在目标源码之外。

## 开发与验证

```powershell
python scripts\check_repository.py
python -m unittest discover -s tests -v
python -m compileall -q skills scripts tests
```

更多信息见：

- [贡献指南](CONTRIBUTING.md)
- [报告包契约](docs/report-package-contract.md)
- [正确性模型](docs/correctness-model.md)
- [版本兼容与迁移](docs/compatibility.md)
- [公开发布检查清单](docs/release-checklist.md)
- [安全策略](SECURITY.md)

## 灵感来源与独立性

双报告设计曾研究两类互补资源：一类是作者策展、面向初学者的 Agent 架构课程；另一类是自动生成、强调源码导航的系统 Wiki。本仓库独立实现了与具体项目无关的报告协议，并增加了取证、正确性、验证和横向比较层。设计研究背景与非隶属声明见 [NOTICE.md](NOTICE.md)。

- <https://ccb.agent-aura.top/docs/introduction/what-is-claude-code>
- <https://deepwiki.com/claude-code-best/claude-code>

## 许可证

Copyright 2026 bluegodg。项目使用 [Apache License 2.0](LICENSE) 发布。该许可证覆盖本仓库原创的 Skill、协议、脚本和文档，不改变目标项目、生成报告中的第三方源码片段或外部链接材料各自的权利边界。机器可检查的发布决议记录位于 [docs/release-authorization.md](docs/release-authorization.md)。
