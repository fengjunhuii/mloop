# MLoop 产品需求文档（PRD）

| 项 | 值 |
|---|---|
| 文档名称 | MLoop 产品需求文档（规划级） |
| 产品名称 | MLoop（已确认，Q-07，2026-12-31） |
| 文档版本 | V1.2（R1 评审修订 + Q 表 11 项全量确认，2026-12-31） |
| 产出模式 | dev-to-prd 模式 D（快速生成）· 研究型前置已完成 |
| 产出深度分级 | **规划级**（下游路由声明见 10.3） |
| 上游调研 | 《agent loop 六项目深度对比调研报告》`docs/research/mloop-deep-compare-report.md`（2026-12-31，阶段 10 独立核查 0 Critical）+ 六份候选画像 `docs/research/profiles/` |
| 仓库语境 | mloop 工作区（非单一项目仓）无既有 PRD 族与 `.harness/profile.json`；本 PRD 为该主题首份 PRD，无现状对照义务（基线：无既有实现 `[已核实]`，核实方式：工作区 `ls docs/` 仅含本次调研产物 research/） |
| 起草日期 | 2026-12-31 |
| 评审状态 | R1 已完成并处理（评审记录见 10.2；处理记录见 qa/report-R1-*.md） |

## 0. 阅读指南（标记图例）

全文只用以下七种披露标记，含义与消除方式：

| 标记 | 含义 | 谁能消掉 |
|---|---|---|
| `[待补充]` | 只有用户或后续节点才能给的信息 | 用户 / 后续里程碑 |
| `[待确认]` | 已写出默认方案，等用户确认（全部登记于第 9 章 Q 表） | 用户确认，或用户授权后代定 |
| `[估算]` | 非承诺数值，给区间不给单点 | 实测后改写 |
| `[已核实]` | 已对照本机调研产物核实，附证据位置（调研报告章节号或画像证据号） | — |
| `[未实测]` | 引自官方口径，未在本机运行验证 | 运行验证后升级 `[已核实]` |
| `[未查到]` | 想核实但没能核实 | 补查 |
| `[推断]` | 由已知事实推出，未直接验证 | 验证后升级 |

约定：本文对六候选的全部事实性引用（行为、机制、数字）均来自上游调研报告与画像的源码级核查，以「已核实」标记并附证据位置；六候选的 benchmark 数字均为官方自报、本调研未运行，一律标「未实测」。术语以本节术语表为准。标记后可跟冒号补充说明（冒号后为出处或备注），仍按原标记类型统计。

### 术语表

| 术语 | 定义 | 首次详述 |
|---|---|---|
| Loop（循环） | agent 为达成目标反复执行「提议→执行→验证→保留/回滚→记录」的迭代过程 | 第 1 章 |
| Eval（评测） | 一个可在被测系统上运行并打分的任务集+判据，用于给变更打分 | 第 3 章 |
| 冻结（Freeze） | 评测集首次使用前记录内容摘要；此后任何改动都被检测并要求受控修复流程 | 3.3 |
| 确定性门 | 不调用 LLM、由代码规则决定的「是否继续运行」判定 | 3.2 |
| Goal / Todo | 长程目标 / 目标下可认领、可验证的结构化工作项 | 3.2 |
| Quota（预算） | 对单个 Goal 的运行轮次/token/费用的限额与 should-run 决策 | 3.2 |
| 台账（Ledger） | 每轮迭代的 append-only 记录（变更/信号值/裁决） | 3.4 |
| 五要素模型 | loop 资产的组成约定：program / artifact slot / feedback signal / run ledger / termination | 3.4 |
| 宿主（Host/Harness） | 承载 agent 运行的环境（CLI 编码代理、IDE 等），MLoop 可内嵌或被宿主加载 | 第 4 章 |
| Loop 模板（Loop 模板资产） | 按五要素写好、调用时绑定用户任务的通用循环资产 | 3.4 |
| 健康评分 | 对一个仓库/目标「是否适合交给 loop 自动化」的机检分数 | 3.1（F5.3） |
| Kill switch | 一键暂停全部 loop 运行的总闸 | 3.1（F2.6） |
| 运维 pattern | 面向仓库日常运营的编排配置（如 daily-triage 巡检、PR 护送） | 3.4 |
| 评测门（质量门） | 变更进入保留状态前必须通过的评测对比关卡 | 3.3 |

---

## 1. 产品概述

### 1.1 一句话定位

**MLoop 是一款面向开发者与小团队的开源 agent loop 平台，帮助他们让 AI agent 长期、可无人值守但始终可验证地完成迭代类工作，通过「冻结评测门控 + 确定性控制面 + 显式终止预算 + 可复用 loop 资产」实现"每一轮迭代都有证据、每一次变更都有分数"。**

### 1.2 产品名称

正式名 **MLoop**（取自工作区名 mloop，含义：M = Measurable/Machine-checkable 的 loop；Q-07 已确认 2026-12-31，备选 LoopForge、Veriloop 落选）。

### 1.3 核心目标（可衡量）

| # | 目标 | 度量口径 | 时点 |
|---|---|---|---|
| G1 | **可信**：被 MLoop 保留的变更 100% 附带评测对比证据 | 机制性保证：无对比报告的变更不允许进入 keep 状态（实现为硬门，见 3.3）；验收=注入测试（伪造无分数变更）被 100% 拦截 | M1 末 |
| G2 | **可控**：无人值守运行不失控 | 连续 8 小时无人值守运行中：①预算耗尽必停 ②终止条件（budget/patience/threshold/dry、连续 crash 熔断）必生效 ③kill switch 触发后 ≤5 秒停止领取新迭代，进行中迭代在单步超时上限（默认 600s，Q-05 已确认）内收尾 `[估算，M2 实测后替换为实测值]` | M2 末 |
| G3 | **省心**：从安装到第一份对比报告 ≤ 30 分钟 | 新用户在 Windows/macOS 上从 `pip install` 到看到第一份对比报告的中位耗时 `[估算]` 30 分钟内（含评测集构建引导） | M2 末 |
| G4 | **跨平台**：Windows 一等公民 | 核心闭环（内核/评测门/控制面/CLI）在 Windows 原生通过全部冒烟测试，不依赖容器与 bash | M1 末起持续 |

G4 是差异化定位：上游调研证实六个同类候选在 Windows 上全部存在缺口（agent-eval-loop 状态 UNKNOWN、loopx 桌面不支持、loop-engineering 曾出打包问题）`[已核实]`（调研报告 §7 部署分析；rel E-065、lx E-039、le E-041）。

### 1.4 项目背景：为什么现在做

**行业趋势**（调研报告 §4）：2025-2026 agent loop 领域出现四条并行技术路线——运行时内核（agent-runtime）、确定性控制面（loopx）、评测门控（agent-eval-loop/single-agent-loop-kit）、循环资产化（Agent-Loop-Skills/loop-engineering）。四条路线各自成立但**没有一个产品把它们合成为一个整体**：内核库不管长程编排，控制面不管评测真实性，评测插件不管 loop 资产复用，模式库没有运行时。

**已证实的痛点**（均 `[已核实]`，证据见括号）：

1. **失控**：无人监督的 agent loop "以永远旋转并自信交付垃圾著称"（Agent-Loop-Skills README 自述；其 4 个 autoresearch loop 干脆设计为 NEVER STOP，只靠人工中断，与其"显式终止"卖点自相矛盾）（als E-015、als E-039）；
2. **不可信**：agent 改进的数字可以被轻易作弊——改测试、种分数文件、调参泄漏（agent-eval-loop 为此建了整套防作弊校验器，防的攻击面包括种 reward.json、陈旧 .pyc、符号链接测试目录等）（rel E-047）；
3. **无依据**：架构决策（如多代理折叠单循环）凭感觉而非分数（single-agent-loop-kit 的立身之本是"不预设单循环必胜，一切以测量说话"）（kit E-006）；
4. **不可复用**：每个团队重新发明自己的 loop 纪律，没有可分发的循环资产与模式库（als 25 个 loop、le 8 个 pattern 证明了资产化需求存在，但它们都寄生在特定宿主、无统一运行时）（als E-011、als E-004、le E-009）；
5. **平台缺口**：六候选四个存在停更/单点维护（rt 停更 5 个月、als 停更 6 个月、kit 官方死项目、le 真人核心 1 人），用户不敢把长期工作押上去（调研报告 §10 生态表）。

**机会**：把这四层合成一个自洽产品，取各家已验证的最优机制（调研报告 §14 M1-M12 可复用模块表），避开各家已记录的坑（§13 风险登记 R1-R12），并以 Windows 一等支持补齐全员短板。

### 1.5 三视角诊断摘要

| 视角 | 结论 |
|---|---|
| 用户角度（真实存在吗） | 存在。目标用户正在用/想用上述六候选或自建脚本，痛点 1-5 均有仓内证据与社区叙事支撑 `[已核实]`（调研报告 §1.4） |
| 商业角度（值得做吗） | 开源获客 + 可选商业化（open-core 路径参照 loopx：企业治理面远期另立 `[推断]`，Q-09 待拍板）。短期不以营收为目标，以形成"可信 loop"品类认知为目标 |
| 开发角度（做得出来吗） | 做得出来。四层全部有已验证的机制蓝本与可复用资产（调研报告 §14 M1-M12），无需要从零发明的核心技术问题；主要风险是范围控制（见第 8 章 R-02） |

---

## 2. 用户与场景

### 2.1 目标用户画像

| 画像 | 描述 | 技术水平 | 典型环境 | 核心诉求 | 优先级 |
|---|---|---|---|---|---|
| P-A 独立开发者 / AI 工程师 | 让 agent 夜里跑优化/实验/重构类长任务，白天人只看报告做裁决 | 高（Python 日常，懂 git/测试） | Windows 或 macOS 笔记本 + 1-2 个 provider API key | 别失控、别烧钱、早上有可复算的证据链 | P0 |
| P-B 小团队 tech lead / 平台工程师 | 给团队仓库配长期运维 loop（triage/PR/依赖），并管理团队 agent 改进的度量 | 中高 | 混合平台 + CI（GitHub Actions） | 渐进自动化（先报告后行动）、审批门、成本限额 | P0 |
| P-C 平台/工程效能团队 | 多团队治理：审计、配额、合规 | 高 | 企业环境 | 多租户/RBAC/集中审计 | P2（远期，本期不做） |

### 2.2 典型使用场景

#### 场景 1：无人值守实验优化（画像 P-A，对标 als autoresearch 场景）

> 深夜，开发者给 MLoop 一个目标：「把这份模型的验证准确率在固定算力预算内提上去」。MLoop 建 Goal → 引导构建/绑定一个冻结评测（固定 5 epoch 预算 + val_acc 判据）→ 按 loop 模板（实验循环）迭代：每轮提议一个改动→在本地跑→信号门控决定 keep/revert→写台账→自校准评审器学习。早上开发者看到：曲线图 + 台账（7 keep/4 revert，每轮都有 val_acc delta 与评审器预测偏差）+ 最终 best 迭代的复现命令。预算耗尽或连续无改进时自动停止——不存在 NEVER STOP。

- 现有方案差距：Agent-Loop-Skills 能做其中大部分，但停更 6 个月、无终止条件兜底、无控制面（预算/审批/断点恢复）`[已核实]`（als E-010、E-039）。

#### 场景 2：仓库长期运维（画像 P-B，对标 le 模式库场景）

> 团队给仓库启用 daily-triage 模式：第一个星期 MLoop 只出报告不动手（report-only 强制期）；人审后逐级解锁行动权限（机读 denylist 门 F2.7 + 审批门兜底）。每天早上 STATE 报告列出高优先级事项；loop 提的小修复走独立 worktree + 产出复核（第二上下文验证，F5.5，M3 起可选）+ 最多 3 次修复尝试的台账强制；预算超 80% 自动降级回 report-only；出问题一键 kill switch 全停。

- 现有方案差距：loop-engineering 有完整方法论与工具，但无自有运行时（完全寄生宿主 cron/skills）、Windows 曾出打包问题（le E-041，D 级线索）、bot 提交占 51% 维护存疑 `[已核实]`（le E-009、le E-003）。

#### 场景 3：agent 系统改进与架构迁移（画像 P-A/B，对标 rel+kit 场景）

> 团队想验证「把路由器+六个子代理折叠成单循环是否值得」：MLoop 先审计现有系统产出清单与合并候选（耦合分析）→ 引导构建冻结评测（正确解必须通过、错误解必须失败、独立复审、内容摘要冻结）→ 每次折叠一个子代理都在同一评测上出对比报告（任务完成数 + Wilson 95% 置信区间 + 路由漂移清单）→「结果不清晰」时自动建议双侧加重复数。人按证据裁决 keep/revert。

- 现有方案差距：kit 有方法论但官方死项目且绑 Claude Code；rel 是通用评测插件但重依赖容器、Windows UNKNOWN `[已核实]`（kit E-002、rel E-065）。MLoop 把两者合成产品能力并补 Windows。

### 2.3 用户痛点优先级

| # | 痛点 | 来源证据 | 对应能力 | 优先级 |
|---|---|---|---|---|
| 1 | loop 失控烧钱/交付垃圾 | als E-015/E-039 | 显式终止三件套 + 预算 + kill switch（F1.4/F2.3/F2.6） | P0 |
| 2 | 改进数字不可信/可作弊 | rel E-047 | 冻结评测 + 防作弊 + 统计置信（3.3） | P0 |
| 3 | 长程任务状态丢失、断点难恢复 | lx E-032（其自身已解，但重、学习曲线陡 lx E-021） | Goal/Todo/断点恢复（F2.1/F2.2/F2.5） | P0 |
| 4 | loop 纪律不可复用、每次重来 | als E-014、le E-009 | loop 模板资产 + 健康评分（F4.1/F5.3） | P1 |
| 5 | Windows/环境摩擦 | rel E-065、lx E-039、le E-041（D 级线索） | Windows 一等支持（G4） | P0（差异化） |
| 6 | 多 agent 冗余、上下文浪费 | kit E-006 | 折叠审计工具（P1，借 kit 脚本思路） | P1 |


## 3. 功能设计

### 3.1 功能清单（树状，P0=MVP 必须 / P1=重要增强 / P2=远期规划）

```text
MLoop
├── F1 loop 运行内核 ─────────────────────────────── P0
│   ├── F1.1 loop 执行器：提议→执行→验证→保留/回滚→记录 主循环
│   ├── F1.2 Provider 抽象：中立消息/请求/响应类型 + openai-compatible、anthropic 双适配
│   ├── F1.3 工具注册与分发：ToolSpec + 副作用分级（read_only/…/repo_mutating/external_mutating）
│   ├── F1.4 迭代预算与终止：轮次预算、plateau patience、阈值、显式 termination 四型齐备
│   ├── F1.5 重试与错误遏制：模型调用退避重试；工具异常→结构化错误消息（不静默）
│   ├── F1.6 HITL 暂停与优雅中断：工具请求人工输入→暂停；用户中断→干净退出
│   └── F1.7 上下文管理：token 估算（CJK 感知，吸取 rt 教训）+ 阈值压缩
├── F2 确定性控制面 ─────────────────────────────── P0
│   ├── F2.1 Goal 生命周期：注册/激活/修订提案/关闭/归档
│   ├── F2.2 Todo 结构化工作项：认领/执行/验证/回写，状态机见 6.2
│   ├── F2.3 Quota 预算：per-goal 轮次/token/费用限额 + should-run 确定性门
│   ├── F2.4 审批门：危险动作 typed preview + 显式确认（写操作、外部发布）
│   ├── F2.5 状态持久化与断点恢复：SQLite 权威 + 操作日志 + 重启续跑
│   ├── F2.6 Kill switch：`mloop halt` 一键全停（触发后 ≤5s 停止领取新迭代 `[估算，M2 实测]`；进行中迭代按单步超时上限（默认 600s）收尾）
│   └── F2.7 路径 denylist 门：机读 YAML 硬 denylist，命中即拒、不可审批越过 ── P0
├── F3 评测门（差异化核心）──────────────────────── P0
│   ├── F3.1 Eval 定义：任务集 + 判据（确定性检查或 LLM judge）+ 对照组
│   ├── F3.2 有效性检查：正确解必须通过 / 错误解必须失败 / 「最廉价捷径」用例必须失败
│   ├── F3.3 冻结与受控修复：内容摘要冻结 → 改动检测 → `--reason` 受控修复 → 复审
│   ├── F3.4 评测运行：本地进程 runner（M1，跨平台零容器）；容器 runner（M2 可选，强隔离场景）
│   ├── F3.5 对比报告：任务完成数、Wilson 95% 置信区间、路由漂移清单、「结果不清晰」加重复数协议
│   └── F3.6 防作弊基线：禁改评测本体（写门）、结果文件完整性校验、分数文件防植入
├── F4 loop 资产库 ──────────────────────────────── P0（首批）/ P1（机制增强）
│   ├── F4.1 五要素模板规范：program/artifact slot/feedback signal/run ledger/termination
│   ├── F4.2 首批 6 个模板：optimize-loop、auto-experiment、data-analysis、claim-verify、daily-triage、pr-babysitter
│   ├── F4.3 运行台账：append-only ledger + 「报告 best 而非最后」规则
│   ├── F4.4 自校准评审器：评审器预测 vs 实际效果台账 + 有界权重微调 ── P1
│   └── F4.5 模板分发与市场（skills 目录分发起步；市场远期）── P2
├── F5 运维模式与安全资产 ───────────────────────── P1
│   ├── F5.1 运维 pattern：daily-triage、pr-babysitter 两个 pattern 的编排配置（P0 首批模板已含，此项指 pattern 机制化）── P1
│   ├── F5.2 安全资产增强：超预算自动降级 report-only、修复尝试上限台账（默认 3 次；与 F1.4 熔断为两个机制——台账计改动尝试、熔断计运行崩溃）、guardrail 注入演练 ── P1（硬 denylist 本体在 F2.7 为 P0）
│   ├── F5.3 doctor 健康评分：机检「是否适合交给 loop」+ top-3 改进行动
│   ├── F5.4 worktree 隔离执行：无人值守写操作独立 worktree + 验证失败即弃 ── P1
│   └── F5.5 产出复核：第二上下文（独立会话）验证 loop 产出，REJECT 即弃 ── P1（场景 2 依赖项）
├── F6 开发者界面
│   ├── F6.1 CLI 全套（P0，完整清单见 6.3）：init/doctor/eval/goal/run/compare/status/approve/budget/halt/audit
│   ├── F6.2 本地看板（P1）：只读投影——Goal 看板、台账曲线、对比报告、审批队列
│   └── F6.3 宿主集成（P1）：Claude Code 插件 + skills 分发；MCP 只读工具（should_run/goal 查询）
└── F7 企业能力 ─────────────────────────────────── P2（本期明确不做，边界声明）
    ├── F7.1 多租户 / RBAC / SSO
    ├── F7.2 云同步与团队协作
    └── F7.3 集中审计与合规报告
```

**不做什么**（边界，与 F7 呼应）：

1. 不做通用 agent 框架/模型网关——模型调用始终经 provider API，MLoop 不代理、不缓存模型响应本体 `[推断]`（与 lx「不替换宿主执行器」同一边界哲学，lx E-047）；
2. 不做全自动无门控自主运行——所有写操作与外部发布必须过审批门；命中硬 denylist（F2.7）的动作一律拒绝、不可被审批越过，denylist 之外的危险动作走审批门（回应调研报告 R6 教训：无人监督 loop 必须终止+预算+kill switch 三件套）；
3. 不做评测集内容本身的生产——MLoop 提供 eval 的构建引导与校验，任务内容由用户领域决定；
4. 本期不做多租户与企业治理（F7 全部 P2）；
5. 默认零遥测：MLoop 不上传任何使用数据；采纳/留存度量仅靠本地计时脚本与自愿开启的匿名统计开关（Q-11 已确认：默认关，2026-12-31）。

### 3.2 核心流程一：Goal 主流程（发起→门控→迭代→裁决→收尾）

```mermaid
graph TD
    A[用户发起 Goal<br/>mloop goal new] --> B{评测门检查<br/>goal 是否绑定冻结 eval?}
    B -->|无 eval| C[评测构建引导<br/>F3.1-F3.3]
    C --> D[冻结 eval<br/>记录摘要]
    B -->|已有| E[quota should-run 检查<br/>预算/审批门/降级状态]
    D --> E
    E -->|拒绝| F[停止并给出原因<br/>预算耗尽/待审批/降级 report-only]
    E -->|允许| G[loop 迭代一轮<br/>提议→执行→信号验证]
    G --> H{信号门控判定}
    H -->|改进| I[keep：保留变更<br/>写台账与证据]
    H -->|持平/退化| J[revert：回滚变更<br/>写台账]
    H -->|错误/崩溃| K[记 crash 跳过<br/>连续崩溃触发熔断]
    I --> L{终止条件检查<br/>budget/patience/threshold/dry}
    J --> L
    K --> L
    L -->|继续| E
    L -->|停止| M[收尾报告<br/>best 迭代+完整台账+复现命令]
    M --> N[用户裁决<br/>采纳/丢弃/继续下一目标]
```

### 3.3 核心流程二：评测构建与冻结（evals-first，无分数不合并）

```mermaid
graph TD
    A[用户描述要改进什么] --> B[MLoop 引导：找已有测试/评测<br/>或按任务模板生成]
    B --> C[构建 eval：任务集+判据+对照]
    C --> D[有效性检查<br/>F3.2 三项]
    D -->|任一项失败| E[判据过弱警告<br/>返回修判据]
    D -->|全部通过| F[独立复审<br/>新鲜上下文对照 brief 检查]
    F --> G[用户 sign-off<br/>预览每个检查的打分]
    G --> H[冻结：内容摘要落盘 frozen.json]
    H --> I[此后任何编辑触发检测]
    I --> J{改动来源}
    J -->|受控修复 --reason| K[暂停优化→调查→记录<br/>→重建基线→重新冻结]
    J -->|未声明改动| L[硬门拦截：<br/>该 eval 上的分数全部标记无效]
```

**机制性规则**（回应 G1）：没有绑定冻结 eval 的 Goal 不允许进入 keep 状态；`mloop compare` 只对冻结 eval 的运行结果出报告。此规则实现为内核硬门（见 4.2），不是运营约定。

### 3.4 loop 模板的五要素规范（资产格式）

每个 loop 模板资产必须写全五要素，缺一不可发布 `[已核实：该模型来自 als authoring rubric，239 行可检查清单，als E-014]`：

| 要素 | 含义 | MLoop 落点 |
|---|---|---|
| Program | 编排指令（步骤序列） | 模板 YAML 的 `steps` 段 |
| Artifact slot | 被改进物的命名绑定（禁止硬编码任务） | 模板 `bindings` 段，运行时绑定用户目标 |
| Feedback signal | 决定 keep/revert 的信号（优先客观、本地可运行） | 模板 `signal` 段：命令+解析器+阈值 |
| Run ledger | append-only 台账格式 | 统一写 `.mloop/ledgers/<goal_id>/ledger.jsonl` |
| Termination | 显式停止条件 | 模板 `termination` 段：budget/patience/threshold/dry 四型，**必须至少一个，NEVER STOP 禁止** |

首批 6 个模板（M2 交付）：

| 模板 | 用途 | 信号 | 终止 | 素材来源 `[已核实]` |
|---|---|---|---|---|
| optimize-loop | 代码/查询优化 | 正确性 gate（必须过）+ 目标 metric（必须降） | plateau(3) 或 budget(8) | als optimize-loop（als E-039） |
| auto-experiment | ML 实验迭代 | 单标量 metric + 基线对照 | budget 或 threshold | als karpathy（als E-039，**补上终止**） |
| data-analysis | 数据验证分析 | 每条 finding 复现数值+效应量 | 无新 verified finding 或 budget | als data-analysis（als E-021） |
| claim-verify | 结论对抗核验 | claim 状态 verified/fragile/refuted | 全部 verified 或 budget | als claim-verify（als E-021） |
| daily-triage | 仓库日常巡检 | 事项清单（report-only 起步） | 每日一次 | le daily-triage（le E-011） |
| pr-babysitter | PR 护送 | CI/review 状态 | PR 合并或放弃 | le pr-babysitter（le E-011） |

### 3.5 界面结构

三个界面形态，按里程碑交付（详见第 5 章线框）：

1. **CLI（P0，M1-M2）**：主界面。`mloop <command>` 子命令族；所有状态查询可 `--json` 机器可读；
2. **本地看板（P1，M3）**：只读 Web 投影（Goal 看板/台账曲线/对比报告/审批队列），本地回环启动，不引入云端依赖；
3. **宿主集成（P1，M3）**：Claude Code 插件 + Agent Skills 分发；MCP 只读工具暴露 should_run/goal 状态给宿主 agent。


## 4. 技术设计

### 4.1 系统架构（四层）

技术路线为**三案中的案 B「核心自研+资产移植」**：自研统一内核与产品面，机制级移植六候选已验证的最优设计（映射表见 4.4）。三案对比与被否原因见 10.4；Q-01 已确认案 B（2026-12-31）。

```mermaid
graph TB
    subgraph L4["L4 资产层（可分发知识资产）"]
        TPL[loop 模板库<br/>五要素规范]
        PAT[运维 pattern<br/>daily-triage / pr-babysitter]
        DOC[authoring 规范<br/>与失败故事库]
    end
    subgraph L3["L3 质量门层"]
        EV[评测引擎<br/>构建/校验/冻结]
        RUN[评测运行器<br/>本地进程 / 容器可选]
        CMP[对比与统计<br/>Wilson CI / 不清晰协议]
    end
    subgraph L2["L2 控制面层"]
        GOV[Goal / Todo / Quota<br/>确定性门 no-LLM]
        AUD[审批门 / 审计日志<br/>/ kill switch]
        STO[状态权威<br/>SQLite + 操作日志]
    end
    subgraph L1["L1 内核层"]
        LOOP[loop 执行器<br/>预算/重试/中断/HITL]
        PROV[Provider 抽象<br/>中立类型 + 双 wire 适配]
        TOOL[工具注册分发<br/>副作用分级]
        CTX[上下文管理<br/>估算(CJK 感知)/压缩]
    end
    TPL -->|绑定运行| LOOP
    EV -->|分数门控| LOOP
    GOV -->|should-run / 预算| LOOP
    LOOP --> PROV
    LOOP --> TOOL
    LOOP --> CTX
    GOV --> STO
    EV --> RUN
    RUN --> CMP
    LOOP -->|台账与证据写入| STO
    AUD --> GOV
```

**架构原则**（每条有调研出处 `[已核实]`）：

| # | 原则 | 出处 |
|---|---|---|
| A1 | 确定性门优于 LLM 判断：控制面（should-run/预算/状态机）不调用模型 | lx 确定性门哲学（lx E-027） |
| A2 | 机制非策略：内核不含具体协作模式/工具/提示词，产品层组合注入 | rt 端口-适配器（rt E-011、rt E-012） |
| A3 | 无分数不合并：评测门是内核硬门而非运营约定 | rel evals-first（rel E-014）+ kit 度量纪律（kit E-009） |
| A4 | 终止三件套强制：termination + budget + kill switch，任何 loop 模板缺一不可发布 | als NEVER STOP 反面教训（als E-039）+ le 预算资产（le E-026） |
| A5 | local-first：默认零云依赖，状态全在本地（SQLite+文件），离线可用（除模型调用） | lx local-first（lx E-029、lx E-016） |
| A6 | Windows 一等：核心闭环不依赖容器与 bash（容器 runner 为可选增强） | G4；六候选 Windows 缺口（rel E-065、lx E-039） |
| A7 | 不可信输入是数据不是指令：外部文本（issue/PR/网页）永不直接进入指令通道 | le 不可信输入纪律（le E-029、le E-030）+ rel 原则 33（rel E-063） |

### 4.2 核心模块说明

| 模块 | 职责 | 关键设计 | 素材来源 |
|---|---|---|---|
| `mloop.kernel` | L1 内核：loop 主循环、预算、重试、中断、HITL、流式 | 四协议注入（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy）+ Noop 默认，内核可零接线单测 | rt（rt E-012、rt E-014） |
| `mloop.providers` | 中立类型 + openai-compatible / anthropic wire 转换器 | 转换器纯函数、永不反向依赖；reasoning 签名回放；CJK 感知 token 估算（rt 的 chars/4 算法已证实〔rt E-034〕，对中文低估的后果为画像推断〔rt E-043，E 级〕，MLoop 直接做 CJK 感知估算规避） | rt（rt E-024、rt E-027） |
| `mloop.tools` | 工具注册、副作用五级、JSON 信封返回 | effect 分级 + 协作模式双维封锁（名字+effect 类） | rt（rt E-029、rt E-032） |
| `mloop.control` | L2 控制面：Goal/Todo/quota/should-run 确定性门 | hard lease（TTL/幂等/CAS）；SettlementIdentity 防重（同轮重试不重复扣费） | lx（lx E-030、lx E-032） |
| `mloop.evals` | L3 质量门：eval 构建引导、有效性三检查、冻结摘要、受控修复 | 冻结=全任务内容 digest；三对照（参考解满分/起点最低分/首命令可跑）；「最廉价捷径」必败用例 | rel（rel E-043、rel E-019） |
| `mloop.runner` | 评测执行：本地进程 runner（M1）/容器 runner（M2 可选） | 本地 runner：子进程+超时+资源限额；容器 runner：「容器内 init 进程」自检+残留进程清理（仅容器形态） | rel（rel E-047） |
| `mloop.stats` | 对比报告：完成数、Wilson 95% CI、路由漂移、不清晰协议 | trial 分类互斥（scored/judge_pending/evaluator error/runtime failure/unscored 五态永不合并）；judge 花费单列累计；<10 任务自动警告 | kit（kit E-047）+ rel（rel E-044、rel E-046） |
| `mloop.assets` | L4 资产：模板加载校验（五要素齐备性）、ledger 读写、best-not-last 报告 | 模板缺 termination 拒绝加载（A4 硬门） | als（als E-014）+ le（le E-017） |
| `mloop.safety` | 两级安全门：硬 denylist（命中即拒、不可审批越过）与软危险动作（送审批门）；预算降级、修复尝试台账、注入演练、报告注入防御 | denylist 机读（YAML，文件名 `.mloop/safety.yaml` `[推断]`）；数据出名字进报告前转义 | le（le E-024、le E-027）+ kit（kit E-030） |
| `mloop.cli` | CLI 全套 + `--json` 机器可读输出 | 退出码契约：0 成功/1 有发现/2 用法或环境错误 | le doctor（le E-016）+ rel 检查器（rel E-048） |
| `mloop.board` | 本地看板（P1）：只读 HTTP 投影 | 回环绑定；零写入（写操作只经 CLI/审批门） | lx status 投影（lx E-002） |
| `mloop.hosts` | 宿主集成（P1）：Claude Code 插件、skills 分发、MCP 只读工具 | MCP 仅暴露只读查询与 should_run；写操作收束到审批门 | lx MCP（lx E-027）+ als 分发（als E-049） |

### 4.3 数据流：一次受门控 loop 迭代的时序

```mermaid
sequenceDiagram
    participant U as 用户/宿主
    participant C as mloop control(控制面)
    participant K as mloop kernel(内核)
    participant P as Provider(LLM API)
    participant E as mloop evals(评测门)
    participant S as SQLite/台账

    U->>C: mloop goal new（目标+绑定模板）
    U->>C: mloop run（显式启动迭代）
    C->>E: 检查冻结 eval 绑定
    E-->>C: 已冻结 eval X
    C->>C: quota should-run（确定性判定）
    C->>K: 放行一轮迭代（带预算票根）
    K->>P: 提议改动（LLM 调用，重试/退避内建）
    P-->>K: 改动 diff
    K->>K: 执行改动（工具分发，副作用分级）
    K->>E: 请求打分（runner 跑冻结 eval）
    E-->>K: 信号值 + trial 记录
    K->>K: 门控判定 keep/revert/crash
    K->>S: 写台账（变更/信号/裁决/证据哈希）
    K->>C: 回写结算（SettlementIdentity 防重）
    C->>C: 终止条件检查
    C-->>U: 报告或继续下一轮
```

**写路径纪律**：看板只读；写仅经 CLI 与审批门，台账与状态写操作全部发生在 `mloop` 进程内；`settlement` 携带幂等键，进程崩溃重启后重放不重复扣预算（借 lx journal 思路，lx E-032；`[推断]` 实现细节以 M1 设计为准）。

### 4.4 技术选型与可复用资产映射

| 选型项 | 决定 | 理由 | 状态 |
|---|---|---|---|
| 产品路线 | 案 B：核心自研+资产移植 | 用户已确认「全新统一产品」；案 A 异构集成面大（四语言三套状态模型），案 C 丢弃全部已验证资产（调研报告 §15） | ✅ 已确认（Q-01，2026-12-31） |
| 主语言 | Python 3.12（≥3.12），全仓单语言 | 与全部机制蓝本同语言（rt/rel/kit 均 Python）；单语言消 lx 双语过渡期债务（lx E-028） | ✅ 已确认（Q-02，2026-12-31） |
| 状态存储 | SQLite（标准库 `sqlite3`）+ JSONL 台账文件 | 零部署、local-first、事务与 CAS 可用（lx sqlite authority store 四表结构可参考，lx E-015） | ✅ 已确认（Q-02，2026-12-31） |
| CLI 框架 | argparse（标准库） | 用户确认运行时零第三方依赖路线（Q-02） | ✅ 已确认（Q-02，2026-12-31） |
| HTTP 客户端 | 标准库 urllib（运行时零第三方依赖） | rt 零依赖先例（rt E-008、rt E-025）；第三方依赖白名单机制见 8.2 | ✅ 已确认（Q-02，2026-12-31） |
| 容器 runner | 可选组件，默认不安装 | Windows 一等优先（A6）；强隔离场景 M2 后按需启用 | ✅ 已确认不进 MVP（Q-06，2026-12-31） |
| 看板前端 | M3 开工前定（推荐任意可单文件构建的轻栈） | 只读投影复杂度低 | ✅ 已确认延后至 M3 开工前（Q-02，2026-12-31） |
| License | Apache-2.0（含 NOTICE；企业闭源兼容） | 六候选三家用 Apache-2.0 先例 | ✅ 已确认（Q-08，2026-12-31） |

**可复用资产映射**（移植方式：机制/模板移植为主，代码级引入仅限零依赖脚本）——承接调研报告 §14：

| MLoop 模块 | 移植来源 `[已核实]` | 移植方式 | 许可 |
|---|---|---|---|
| kernel | rt 四协议/loop/预算/中断（rt E-012~E-020） | 架构蓝本+代码参考（Apache-2.0 可直接引入） | Apache-2.0 |
| providers | rt wire 转换器与流式（rt E-025~E-028） | 代码参考/引入 | Apache-2.0 |
| control | lx hard lease/quota/SettlementIdentity 语义（lx E-030/E-032） | 语义参考+自研实现（lx 实现过重） | Apache-2.0 |
| evals/runner/stats | rel 冻结/三对照/防作弊/五态（rel E-043~E-047）+ kit Wilson/裁决/不清晰协议（kit E-029/E-031/E-047） | 机制移植+stdlib 脚本借鉴 | Apache-2.0 |
| assets | als 五要素 rubric/台账/自校准（als E-014/E-036/E-038）+ als 模板 6 个 | 模板移植+规范改写 | MIT |
| safety/doctor | le denylist/预算/演练/33 信号评分（le E-024/E-026/E-027/E-017） | 模板+机制移植（评分重设计信号集） | MIT |
| 折叠审计工具（P1） | kit coupling_map/chain_coverage（kit E-030/E-031） | 脚本直接借用（零依赖） | Apache-2.0 |
| 文档工程 | le 失败故事库（le E-037）+ kit 诚实清单（kit E-064） | 流程规范移植 | MIT/Apache-2.0 |

**引入纪律**：任何代码级引入必须 (1) 保留原 LICENSE 与版权头；(2) 登记进 `THIRD_PARTY.md`；(3) pin 到调研冻结 commit 或更新 tag；不引入停更候选的可变部分（只引机制与模板，不引其维护负担——回应调研 R1/R2）。


## 5. 交互与体验

### 5.1 用户操作流程（主流程 + 首次使用）

主流程见 3.2 时序。此处补**首次使用动线**（回应 G3「30 分钟跑通」）：

```mermaid
graph TD
    A[pip install mloop] --> B[mloop init<br/>交互式问 4 个问题]
    B --> C[选择场景模板<br/>优化/实验/运维/核验]
    C --> D{已有测试或评测?}
    D -->|有| E[mloop eval adopt<br/>接入已有测试作判据]
    D -->|没有| F[mloop eval new<br/>任务模板引导生成 5-10 个任务]
    E --> G[有效性检查+预览打分]
    F --> G
    G --> H[用户 sign-off 冻结]
    H --> I[mloop goal new 绑定模板与 eval]
    I --> J[mloop run 首轮<br/>report-only 模式先跑一轮]
    J --> K[mloop compare 看第一份对比报告]
```

场景→模板映射：优化→optimize-loop、实验→auto-experiment、运维→daily-triage、核验→claim-verify。

首次使用引导四问（`mloop init`）：① 改进什么（artifact 绑定）② 怎么算变好（信号类型）③ 跑在哪（本地命令；worktree 为 M3 能力，此前一律本地执行）④ 预算上限（默认保守：8 轮或等价 token 上限 `[估算]`）。四问全部有推荐默认值，一路回车即可（默认值已确认，Q-05：8 轮/200k tokens，2026-12-31）。

### 5.2 异常情况处理方案

| # | 异常 | 系统行为 | 用户看到 | 恢复方式 |
|---|---|---|---|---|
| X1 | 模型 API 超时/断连 | 指数退避重试（默认 2 次封顶 4s `[估算]`）→ 仍失败则本轮记 crash、护栏预算不扣（已发生的 API 消耗如实记账，护栏账与实际账分列） | 台账行 `status=crash` + 原因；Goal 状态 paused（pause_reason=provider_error） | `mloop run --resume` 续跑 |
| X2 | 评测 runner 自身失败（非被测系统失败） | trial 记 `evaluator error`，**不计入对比分数**（五态互斥纪律） | compare 报告单列「基础设施错误」区 | 修 runner 后重跑：原 error 行标记 superseded、新增 rep 行（幂等只补缺失，保审计） |
| X3 | 预算耗尽 | 立即停止迭代；追加一轮「禁工具总结轮」输出当前结论 | 收尾报告标注「预算截断，当前 best=第 N 轮」 | 提预算或开新 Goal |
| X4 | 连续 crash（默认 3 次，Q-05 已确认） | 熔断（计数窗口默认 Goal 生命周期累计，见 Q-05）：Goal 转 `blocked`，停止消耗预算 | 状态 + 最近 3 次 crash 原因聚合 | 人排查后 `mloop goal unblock` |
| X5 | 冻结 eval 被意外改动 | 硬门：该 eval 分数全部标记无效；CLI 拒绝在此 eval 上 compare | 红色警告 + 改动 diff + `mloop eval repair --reason` 指引；失效自改动时刻起向后生效，历史报告保留原文并加盖「判据已失效」戳 | 受控修复流程（3.3） |
| X6a | 工具请求命中硬 denylist（F2.7） | 机械拒绝、不可审批越过 | 拒绝原因 + denylist 条目 | 调整 safety.yaml 后重试（入审计） |
| X6b | 危险动作（未命中 denylist 的写/外部发布） | 拦截 + 审批门（typed preview） | 预览内容 + `[y] 允许一次 / [n] 拒绝 / [a] 本 Goal 永远拒绝` | 审批记录入审计日志 |
| X7 | 进程被杀/断电 | SQLite 事务保证状态一致；重启后 `mloop status` 显示断点 | 「检测到未完成迭代（恢复凭据 R-xxxx）」 | `mloop run --resume` 从断点续 |
| X8 | kill switch 触发时正在运行 | 立即停止领取新迭代（≤5s）；进行中迭代不中断单步内部操作、在单步超时上限（默认 600s）内收尾 | `PAUSED (kill switch)` 状态与时间戳 | `mloop unhalt` |
| X9 | 信号值非数值/解析失败 | 本轮记 `unscored`，不参与判定；连续 3 次（Q-05 已确认）转 blocked | 台账行 `status=unscored` + 解析器报错 | 修信号解析配置后 `mloop eval check` 重校验 |
| X10 | 并发运行同一 Goal | hard lease CAS：第二个运行者被拒绝 | 「Goal 已被 <id> 租约持有至 <TTL>」 | 等待或 `mloop goal lease --force`（审计留痕） |

### 5.3 操作反馈与文案规范

**双受众纪律**：开发者面向的 CLI 输出与文档（技术口径）与面向最终用户的报告文案（业务口径）分开定义；报告文案不出现内部术语（settlement/lease/wire）。

| 场景 | 文案规范 | 示例 |
|---|---|---|
| 成功 | 一句话结果 + 证据指针 | `✓ 第 6 轮保留（val_acc 0.734 → 0.741，CI 见报告）` |
| 失败 | 原因 + 下一步动作（不含借口性措辞） | `✗ 第 7 轮回滚：3/19 任务回归（详见 mloop compare --last）` |
| 加载中 | 显示阶段与预计规模 | `正在运行冻结评测（19 任务 × 2 变体，预计 4-9 分钟 [估算]）` |
| 空状态 | 说明空白原因 + 引导 | `暂无 Goal——运行 mloop goal new 开始，或 mloop doctor 检查仓库就绪度` |
| 危险操作 | 必须预览影响面再确认 | 见 X6 三选项 |
| 截断/降级 | 明示降级原因与恢复条件 | `预算已用 82%，自动降级为 report-only（恢复：mloop budget raise）` |

**术语双语约定**：CLI 命令与代码标识符用英文；面向用户的报告正文默认跟随系统语言（首版简体中文 + 英文），术语首次出现时给英文原词。文案禁止营销词与修辞堆砌（借 rel 平实语言纪律，rel E-061）`[已核实：出处为 rel AGENTS.md 工程纪律]`。

### 5.4 关键界面线框（ASCII）

**CLI 主输出（`mloop status`）**：

```text
$ mloop status
MLoop v0.1.0 ｜ 3 goals ｜ 1 running ｜ 预算健康（per-goal）

GOAL                    状态       轮次   预算     best        下一步
cifar-tune              running      6/8   82%   0.741 (+0.007)  等待评测运行
repo-triage             report-only  14    31%   —（报告模式）    08:00 下次巡检
sql-opt                 done         8/8   100%  1.055ms (-99.9%) 已收尾，待裁决

⚠ repo-triage 检测到 1 个待审批动作：close-issue #482（预览：mloop approve show 482）
```

**对比报告（`mloop compare`）**：

```text
$ mloop compare goal:cifar-tune baseline v6
变更 v6（提示词加入梯度分析步骤） vs baseline

  任务完成数   17/19 → 18/19   Δ +1
  Wilson 95% CI Δ ∈ [-0.08, +0.19]   ⚠ 区间跨零，判定「不清晰」
  路由漂移     t10 现在直接调用工具（原经子代理）——检查是否符合预期
  基础设施错误 0   unscored 0

建议：结果不清晰 → 按「加重复数」协议双侧各加 4 reps？[y/N]
（每个裁决必须引用证据；无分数的变更是观点，不是结论）
```

**本地看板（P1，M3）**：

```text
┌──────────────────────────────────────────────────────────────┐
│ MLoop 看板（127.0.0.1，只读）                    [Goals][台账][审批] │
├──────────────────┬───────────────────────────────────────────┤
│ GOALS            │  cifar-tune —— 迭代曲线                    │
│ ● cifar-tune 6/8 │   0.80┤                    ╭─○ 0.741 best    │
│ ○ repo-triage    │   0.75┤        ╭──╮   ╭──╯                  │
│ ○ sql-opt ✓      │   0.70┤ ●──╯    ╰─╯  keep=绿 revert=灰     │
│                  │   0.65┤                                      │
│ 审批队列 (1)      │       └──┬──┬──┬──┬──┬──┬──→ 轮次          │
│ □ close-issue#482│  [查看第6轮台账] [查看对比报告] [导出 JSON]      │
└──────────────────┴───────────────────────────────────────────┘
```

### 5.5 可用性纪律（借质量清单反推）

1. 一切 CLI 破坏性操作（goal delete、goal archive、budget raise）必须二次确认并留审计记录；
2. 所有长操作（评测运行）可 `Ctrl-C` 优雅中断——已完成 trial 保留，不重跑（幂等恢复）；
3. `--json` 全命令覆盖，机器可读输出与人类输出同源（同一数据两种渲染）；
4. 错误消息一律带「下一步动作」（见 5.3），不允许出现裸堆栈（堆栈进 `--verbose` 与日志文件）；
5. 新用户路径（G3）每一步都有默认值与跳过选项；`mloop doctor` 在任何卡壳场景给出 top-3 修复建议（借 le doctor 交互，le E-016）`[已核实]`；
6. 审批裁决（approve y/n）仅接受交互式终端（TTY）执行，宿主 agent 的非交互调用一律拒绝——「人裁决」由机制保证而非仅字段声明。


## 6. 数据与接口

### 6.1 核心数据实体及字段规范

存储：SQLite（权威状态）+ 文件台账（JSONL，append-only）。以下字段规范为规划级口径，M1 详设时允许增补非破坏性字段 `[推断]`；标 `*` 的必填为条件必填，规则见行内说明。首版预算仅 per-goal（无全局预算池），多 Goal 并行调度属后续里程碑详设范围。

**Goal（目标）**——表 `goals`

| 字段 | 类型 | 必填 | 默认值 | 校验规则 |
|---|---|---|---|---|
| goal_id | TEXT UUIDv7 | 是 | 自动 | 全局唯一 |
| title | TEXT | 是 | — | 1-200 字符 |
| template_id | TEXT | 是 | — | 必须是已加载模板 ID |
| eval_id | TEXT | 是* | — | *首次 keep 前必须绑定冻结 eval（硬门）；report-only Goal 免绑，但解锁行动权限（act）前必须绑定冻结 eval；允许建 Goal 时暂空 |
| status | TEXT 枚举 | 是 | `draft` | draft/running/paused/blocked/report_only/done/archived（状态机见 6.2） |
| budget_rounds | INTEGER | 是 | 8 | 1-1000（默认 8 已确认，Q-05） |
| budget_tokens | INTEGER | 是 | 200000 | 上限 10,000,000 |
| budget_state | TEXT 枚举 | 是 | `ok` | ok/warn(≥80%)/exhausted |
| lease_owner | TEXT | 否 | NULL | 持有运行租约的运行者 ID |
| lease_until | INTEGER unix | 否 | NULL | TTL 到期自动释放 |
| kill_flag | INTEGER 0/1 | 是 | 0 | 1=kill switch 生效 |
| pause_reason | TEXT 枚举 | paused 时必填 | NULL | provider_error/kill_switch/manual/eval_invalid |
| paused_at | INTEGER unix | paused 时必填 | NULL | — |
| created_at / updated_at | INTEGER unix | 是 | 自动 | — |

**Todo（结构化工作项）**——表 `todos`

| 字段 | 类型 | 必填 | 默认值 | 校验规则 |
|---|---|---|---|---|
| todo_id | TEXT UUIDv7 | 是 | 自动 | goal 内唯一 |
| goal_id | TEXT FK | 是 | — | 存在性校验 |
| kind | TEXT 枚举 | 是 | `iterate` | iterate/verify/report/approve（approve 类 todo 与 approvals 表记录一一对应） |
| title | TEXT | 是 | — | 1-200 字符 |
| status | TEXT 枚举 | 是 | `open` | open/claimed/done/blocked/skipped |
| claimed_by | TEXT | 否 | NULL | 软路由：须是登记的运行者 |
| settlement_id | TEXT | 否 | NULL | 幂等键：同 settlement 重复回写不重复计费 |

**Eval（评测）**——表 `evals` + 目录 `.mloop/evals/<eval_id>/`

| 字段 | 类型 | 必填 | 默认值 | 校验规则 |
|---|---|---|---|---|
| eval_id | TEXT slug | 是 | — | `^[a-z0-9-]{3,40}$` |
| signal_type | TEXT 枚举 | 是 | — | tests/metric/scalar/rubric/claims（与模板信号段一致） |
| task_count | INTEGER | 是 | — | ≥5（有效性统计下限，Q-05 已确认） |
| freeze_digest | TEXT sha256 | 冻结后必填 | NULL | 全任务内容摘要；非 NULL 即冻结 |
| frozen_at | INTEGER unix | 冻结后必填 | NULL | — |
| repair_reason | TEXT | 受控修复时必填 | NULL | 修复原因，入审计 |
| validity | TEXT 枚举 | 是 | `draft` | draft/valid/frozen/invalid（状态机见 6.2） |

**Trial（一次评测运行记录）**——表 `trials`

| 字段 | 类型 | 必填 | 默认值 | 校验规则 |
|---|---|---|---|---|
| trial_id | TEXT UUIDv7 | 是 | 自动 | (eval_id, variant, task_id, rep) 唯一；重跑=原行标 superseded + rep+1 新行（保审计） |
| eval_id / variant / task_id / rep | TEXT/TEXT/TEXT/INT | 是 | — | 联合唯一；rep 从 1 起 |
| outcome | TEXT 枚举 | 是 | — | scored/judge_pending/evaluator_error/runtime_failure/unscored 五态互斥、永不合并；judge 类判据未完成记 judge_pending，judge 花费单列累计 |
| score | REAL | outcome=scored 时必填 | NULL | 判据定义的边界内 |
| latency_ms / tokens_in / tokens_out | INTEGER | 是 | 0 | ≥0；crash 行也记录已知消耗（护栏账/实际账分列） |

**LedgerEntry（迭代台账行）**——文件 `.mloop/ledgers/<goal_id>/ledger.jsonl`

| 字段 | 类型 | 必填 | 默认值 | 校验规则 |
|---|---|---|---|---|
| iter | INTEGER | 是 | 自增 | goal 内单调 |
| change | TEXT | 是 | — | 一句话变更描述（禁逗号歧义，JSON 转义） |
| signal_value | TEXT | 是 | — | 信号原始值（可复算格式） |
| decision | TEXT 枚举 | 是 | — | keep/revert/crash/unscored |
| evidence_ref | TEXT | decision=keep 时必填 | — | 指向对比报告与 trial id |
| best_pointer | INTEGER | 否 | NULL | 该行写入时的 best 迭代号快照（不回改历史行；报告 best-not-last） |

**Approval（审批记录）**——表 `approvals`

| 字段 | 类型 | 必填 | 默认值 | 校验规则 |
|---|---|---|---|---|
| approval_id | TEXT UUIDv7 | 是 | 自动 | — |
| goal_id / action | TEXT/TEXT | 是 | — | action 如 close_issue/merge_pr/write_file |
| preview_payload | TEXT JSON | 是 | — | typed preview 内容 |
| decision | TEXT 枚举 | 是 | — | approved/denied/always_deny |
| decided_by / decided_at | TEXT/INTEGER | 是 | — | 人裁决，非 agent |

### 6.2 关键状态机

**Goal**：

```mermaid
stateDiagram-v2
    [*] --> draft: goal new
    draft --> running: run（eval 已绑定+quota ok）
    draft --> paused: eval 未绑定（引导构建）
    running --> paused: X1/X8/人工暂停
    running --> blocked: X4 连续 crash / X9 解析失败
    running --> report_only: 预算 warn 降级（F5.2）
    running --> report_only: 模式性 report-only（运维类 Goal 常驻）
    running --> blocked: eval invalid（X5）
    running --> done: 终止条件满足+收尾报告
    report_only --> running: budget raise（人）
    report_only --> done: 人裁定收尾
    report_only --> paused: 人工暂停
    paused --> running: resume
    blocked --> running: unblock（人）
    blocked --> archived: 人裁定放弃
    done --> archived: goal archive
    paused --> archived
    done --> [*]
```

**Eval**：`draft → valid（有效性三检查过）→ frozen（sign-off+摘要落盘）`；frozen 后任何内容改动 → `invalid`（分数全失效）→ 受控修复 → 重新走 valid→frozen。

**Todo**：`open → claimed（认领）→ done（验证回写）`；分支 `blocked`（前置失败）/ `skipped`（人裁定跳过）。

### 6.3 接口矩阵

**CLI 命令（P0 全表；`--json` 全覆盖）**

| 命令 | 描述 | 退出码约定 |
|---|---|---|
| `mloop init` | 交互式初始化（四问）+ 生成 `.mloop/` 骨架 | 0 成功 / 2 环境错误 |
| `mloop doctor` | 健康评分（0-100）+ top-3 改进行动 | 0 健康 / 1 有警告 / 2 阻断 |
| `mloop eval new / adopt / check / freeze / repair --reason <text>` | 评测构建、接入、有效性检查、冻结、受控修复 | 同上 |
| `mloop goal new / list / show / pause / resume / unblock / archive / delete（需二次确认）/ lease --force（审计留痕）` | Goal 生命周期 | 同上 |
| `mloop run [--goal X] [--resume]` | 运行迭代（默认受 quota 门控） | 同上 |
| `mloop compare <goal> <variantA> <variantB>`（goal 寻址 `goal:<id>`；`--last` 看最近一轮对比） | 对比报告（含不清晰协议提示） | 0 / 1（不清晰或有回归）/ 2 |
| `mloop status` | 总览看板（5.4 线框） | 0 / 1 |
| `mloop approve list / show / y / n`（y/n 仅交互式 TTY，非 TTY 拒绝） | 审批队列操作（人裁决由 TTY 机制保证） | 0 / 2 |
| `mloop budget show / raise` | 预算查看与调整（raise 需确认） | 0 / 2 |
| `mloop halt` | kill switch 总闸（全停；触发后 ≤5s 停止领取新迭代） | 0 |
| `mloop unhalt` | 解除 kill switch（Goal 级恢复用 `mloop goal resume`，注意区分） | 0 |
| `mloop audit` | 审计日志导出 | 0 / 2 |

**MCP 工具（P1，暴露给宿主 agent，只读+门控）**：`should_run(goal_id)`（确定性门决策）、`goal_status(goal_id)`、`ledger_tail(goal_id, n)`。**不含任何写工具**——写路径收束到 CLI 审批门（A1/A7 纪律）。

**本地 HTTP（P1，看板）**：回环绑定只读投影（`/api/goals`、`/api/goals/{id}/ledger`、`/api/approvals`、`/api/reports/{goal}/{variant}`）；无认证需求（仅回环；token 需求 M3 详设复核）；端口默认值 M3 详设定案（Q-02/Q-05 已确认参数集，端口为其遗留子项）。

**Provider API（外部）**：openai-compatible（含自建 base_url）与 Anthropic Messages 两族；MLoop 不代理不缓存模型响应本体（1.4 边界）。密钥经环境变量按名引用，永不写入日志/台账/报告（借 rel 密钥纪律，rel E-048）`[已核实]`。

### 6.4 第三方依赖

| 依赖 | 用途 | 引入里程碑 | 退出成本 |
|---|---|---|---|
| LLM provider API（2 家） | 模型调用 | M1 | 低——provider 中立抽象，可加第三家 |
| typer（CLI 框架，推荐） | CLI | M1 | 低（Q-02 若选 argparse 则零第三方） |
| pytest / ruff / mypy | 开发工具链（非运行时依赖） | M0 | 零 |
| 容器引擎（Docker/Podman 兼容） | 可选容器 runner | M2 可选 | 高（可选组件，默认不装即无此依赖） |

**运行时依赖纪律**：核心运行时第三方依赖目标 ≤3 个（typer + 无其他 `[估算]`）；每加一个需在评审中说明理由（借 rt 零依赖 invariant 精神，rt E-008）`[已核实]`。


## 7. 项目规划

### 7.1 MVP 范围

MVP = M0 + M1 + M2（CLI 即完整产品：内核 + 评测门 + 控制面 + 资产库；看板与宿主集成在 M3 增强）。MVP 完成时用户可以：装好 → 建/接入冻结评测 → 跑受门控的优化循环 → 得到可复算的对比报告 → 按证据裁决。

**明确不在 MVP**：容器 runner（Q-06 默认裁掉）、本地看板、宿主集成、自校准评审器、worktree 隔离执行、6 模板中的运维类 pattern 机制化（F5.1）。

### 7.2 迭代计划

| 里程碑 | 内容 | 人日 `[估算]` | 前置条件 | 完成定义（DoD） |
|---|---|---|---|---|
| **M0 骨架** | 仓库+CI（Windows/Linux 双跑）+ 目录骨架 + THIRD_PARTY.md + ADR 0001-0003（路线/技术栈/license） | 5-8 | 无 | CI 全绿含 Windows job；产品自身 lint/type 门接入（prd_tools 为本文档工装，不入产品 CI） |
| **M1 内核+评测门** | F1 全部 + F3.1-3.6（本地进程 runner）+ CLI（init/eval/goal/run/compare 骨架）+ 首个模板 optimize-loop 跑通（Q-10：演示与验收样例围绕场景 1 优化/实验） | 15-25 | M0；provider API key 各 1（测试用 mock 为主，真实调用显式开关） | G1 注入测试通过（伪造无分数 keep 被拦截）；G4 Windows 冒烟全绿；单测覆盖内核协议注入与评测冻结/受控修复；一条端到端演示（示例库 optimize-loop 出对比报告） |
| **M2 控制面+资产** | F2 全部 + F4.1-4.3（6 模板）+ doctor 健康评分 + F2.7 denylist 门 + F5.2（预算降级/修复台账）+ halt/unhalt | 18-30 | M1 | G2 演练通过（①预算耗尽必停 ②终止条件必生效〔含 dry 与连续 crash 熔断〕③kill switch ≤5s 停止领取，三项留痕）；G3 新机 30 分钟跑通演练通过；三个状态机（Goal/Eval/Todo）合法流转与不可达态测试全绿；断点恢复演练（进程强杀 kill -9 / taskkill /F 后 --resume 正确，双平台） |
| **M3 看板+宿主** | F6.2 本地看板（只读）+ F6.3 宿主集成（Q-04：Claude Code 先行 + Codex CLI）与 skills/MCP 只读工具 + F4.4 自校准评审器 + F5.4 worktree 隔离 | 16-26 `[估算]` | M2 | 看板零写路径验证（只读断言）；两个宿主实装冒烟（Claude Code 先行，Codex CLI 随后）；MCP 工具无写接口断言 |

合计 MVP 约 38-63 人日 `[估算]`（Q-03 已确认单人全职：约 8-13 周；M3 约 16-26 人日另计）。

### 7.3 范围可裁项（时间不够时的精简版边界）

| 里程碑 | 可裁项 | 裁剪代价 |
|---|---|---|
| M1 | CJK 感知估算（回退 chars/4 + 人工阈值） | 中文场景压缩阈值或失准——chars/4 算法已证实（rt E-034，A 级），CJK 低估后果为画像推断（rt E-043，E 级）`[推断]` |
| M1 | claim-verify/data-analysis 等后续模板（M2 模板数 6→3：optimize/auto-experiment/daily-triage） | 场景覆盖收窄到优化+实验 |
| M2 | 预算降级 report-only（保留硬停） | 少「优雅降级」，超预算即停 |
| M2 | doctor 健康评分 | 少自助排障，改文档指引 |
| M3 | 看板（保留 CLI+`--json`） | 无可视化，台账用 `mloop status`/导出 |
| M3 | 宿主集成（双宿主） | 无插件，纯 CLI 使用 |

**裁剪红线**（任何情况下不裁）：评测冻结与防作弊基线（F3.3/F3.6）、终止三件套（F1.4/F2.6）、审批门（F2.4）、审计日志。

### 7.4 验收标准汇总（对应第 1 章 G1-G4）

| 目标 | 验收方式 | 里程碑 |
|---|---|---|
| G1 可信 | 注入测试：构造无对比证据的 keep 请求×≥20 种攻击变体（伪造台账行/绕过 compare/直写 keep 状态/复用 settlement id/篡改 evidence_ref 等，完整清单由 M1 验收脚本 `tests/acceptance/test_g1_injection.py` 承载），100% 拦截 `[口径来自 F3.3/F3.6 设计，实现后实测]` | M1 |
| G2 可控 | 无人值守 8h 演练脚本：①预算耗尽必停 ②终止条件必生效（含 dry 与连续 crash 熔断）③kill switch ≤5s 停止领取——三项全部触发且留痕 | M2 |
| G3 省心 | 全新 Windows/macOS 环境 → 第一份对比报告 ≤30 分钟（计时脚本） | M2 |
| G4 跨平台 | CI Windows job + 核心闭环冒烟清单（init/eval/run/compare/status/pause）全绿、零容器零 bash 依赖 | M1 起持续 |

## 8. 风险与约束

### 8.1 技术风险（继承调研 R 登记并新增）

| # | 风险 | 概率 | 影响 | 缓解 | 来源 |
|---|---|---|---|---|---|
| R-01 | 移植走样：机制移植时丢失原防作弊/幂等细节（如 trial 五态互斥、冻结摘要覆盖范围） | 中 | 高——可信承诺失效 | 每个模块移植附「来源对照验收」：逐条对照原仓证据（rel E-047 等）写验收断言 | 新增（基于调研报告 §14 移植面） |
| R-02 | 范围失控：四层全做导致核心闭环难产 | 中 | 高 | MVP 严格 P0；7.3 可裁项表；评审每里程碑对照裁剪红线 | 新增 |
| R-03 | 单人/小团队维护重蹈六候选覆辙（停更/bus factor） | 中 | 高 | M0 起 CI 强制（不重蹈 als/rt 无 CI 教训）；文档与失败故事库从 M1 沉淀；工程纪律入 CONTRIBUTING | 调研 R1/R2 `[已核实]` |
| R-04 | provider API 破坏性变更（wire 格式/reasoning 语义） | 中 | 中 | wire 转换器隔离（单层）；roundtrip 语义一致性测试（rt 先例，rt E-041）`[已核实]` | 调研 R10 衍生 |
| R-05 | LLM judge 成本随规模线性上涨 | 高 | 中 | 判据默认确定性检查优先；judge 调用数计入预算与报告（借 rel 成本记账，rel E-054）`[已核实]` | 调研报告 R 教训（judge 成本，rel E-052） |
| R-06 | Windows 原生细节坑（路径分隔/编码/进程树清理/长路径） | 高 | 中 | M0 起 Windows CI；已知坑清单入错题本；容器 runner 不作为 Windows 逃生门（A6） | 新增（六候选 Windows 缺口反推） |
| R-07 | 防作弊对抗升级（针对 MLoop 校验器的新攻击面） | 中 | 中 | 校验器信任模型文档化 + 演练机制常设（借 le drill，le E-027）`[已核实]`；security.md 收漏洞报告 | rel 先例 |
| R-08 | 评测集质量差导致「有分数但分数无意义」 | 中 | 高 | 有效性三检查强制 + 独立复审 + 小样本警告（rel/kit 机制，3.3）`[已核实]` | rel E-019/E-046 |
| R-09 | 与上游候选的理念/资产合规争议（其许可变更、商标） | 低 | 中 | 仅引机制+模板（非整仓 fork）；THIRD_PARTY.md 登记来源版本；跟踪上游 license 变更 | 新增 |

### 8.2 资源约束

| 约束 | 现状 | 说明 |
|---|---|---|
| 人力 | 单人全职（Q-03 已确认，2026-12-31） | MVP 约 8-13 周；M3 再延 3-5 周 `[估算]` |
| 预算 | 开发期 API 测试费 `[估算]` 低（mock 为主+真实调用显式开关）；评测运行费随 Goal 规模线性 | 预算默认值见 Q-05 |
| 平台 | Windows 10+ / macOS 13+ / Linux 主流发行版；Python ≥3.12（Q-02 已确认） | Windows 一等（G4） |
| 时间 | 开工日期 `[待补充]` | MVP 38-63 人日 ≈ 8-13 周（单人全职）`[估算]` |

### 8.3 已知限制（诚实清单，借 kit 知识诚实标准 kit E-064 `[已核实]`）

1. 本文全部数字（人日/耗时/生效时间）为估算或目标，未实测；
2. 六候选机制「已验证」指**在其仓内验证过**（源码级核实），移植到 MLoop 后仍需按 R-01 对照验收，不默认等效；
3. LLM judge 的判据可靠性依赖 rubric 质量，MLoop 只能强制「预览必含必须失败用例」等程序性保证，不能保证 judge 判得准；
4. 首版仅 2 家 provider；其他 openai-compatible 网关可用 base_url 接入但未经逐一测试 `[未实测]`。

### 8.4 依赖风险

LLM provider 政策/价格变化、容器引擎发行差异（可选组件故 MVP 无此依赖）、Claude Code 插件规范变化（M3 功能，降级路径=纯 CLI）。

## 9. 决策与问题表（Q 表）

| 编号 | 问题 | 选项 | 推荐默认 | 影响范围 | 必须何时前回答 | 状态 | 决定人 |
|---|---|---|---|---|---|---|---|
| Q-01 | 产品路线三案确认 | A 组合集成 / **B 核心自研+资产移植** / C 完全自研 | B | 全文档（4.1/4.4 基于 B） | M0 开工前 | ✅ 已确认：案 B（2026-12-31） | 用户 |
| Q-02 | 技术栈确认：Python 3.12 单语言 + SQLite + argparse（零运行时第三方依赖）+ urllib + 看板前端栈（延后） | 见 4.4 表 | 零依赖组合 | 第 4/6 章 | M0 | ✅ 已确认（2026-12-31） | 用户 |
| Q-03 | 人力与时间预算 | 单人业余 / 单人全职 / 2-3 人小团队 | 单人全职 | 7.2 换算、8.2 | M0 | ✅ 已确认：单人全职（2026-12-31） | 用户 |
| Q-04 | 首个宿主集成优先级 | Claude Code 先（推荐）/ Codex / 其他 | Claude Code 先行 + Codex CLI | F6.3、M3 | M3 开工前 | ✅ 已确认：双宿主（2026-12-31） | 用户 |
| Q-05 | 默认参数集：预算 8 轮 / 200k tokens、crash 熔断 3 次（窗口=Goal 生命周期累计）、unscored 熔断 3 次、修复尝试上限 3 次、eval 任务数下限 5、单步超时 600s、看板端口（M3 详设定案）、重试 2 次 | 接受 / 调整 | 默认 + 超时 600s | 6.1/6.3/5.2 多处 | M1 | ✅ 已确认（2026-12-31） | 用户 |
| Q-06 | 容器 runner 是否进 MVP | 否（推荐，Windows 一等优先）/ 是 | 否 | F3.4、6.4、7.3 | M1 | ✅ 已确认：不进 MVP（2026-12-31） | 用户 |
| Q-07 | 产品命名 | MLoop / LoopForge / Veriloop | MLoop | 全文、CLI 名 | M0 | ✅ 已确认：MLoop（2026-12-31） | 用户 |
| Q-08 | 开源 license | Apache-2.0（推荐）/ MIT | Apache-2.0 | ADR-0003 | M0 | ✅ 已确认：Apache-2.0（2026-12-31） | 用户 |
| Q-09 | 商业化路径 | 纯开源（推荐首期）/ open-core 预留 | 纯开源首期，架构上不阻塞 open-core | F7 边界 | V2 规划前 | ✅ 已确认：纯开源首期（2026-12-31） | 用户 |
| Q-10 | M1 首个深做场景 | 场景 1 优化/实验（推荐，模板天然契合）/ 场景 2 运维 / 场景 3 迁移 | 场景 1 | M1 演示与验收样例（7.2 M1 行） | M1 开工前 | ✅ 已确认：场景 1（2026-12-31） | 用户 |
| Q-11 | 遥测与采纳度量：默认零遥测 + 可选匿名统计开关 | 开关默认关（推荐）/ 完全无开关 | 默认关 | 3.1 边界 5、8.2 | M2（G3 度量前） | ✅ 已确认：零遥测+可选开关（2026-12-31） | 用户 |

## 10. 附录

### 10.1 标记统计表

（由 `prd_tools markers --table` 从正文重算；口径说明：阅读指南图例行与本节已从统计中排除）

| 分段 | 待补充 | 待确认 | 估算 | 已核实 | 未实测 | 未查到 | 推断 | 合计 |
|---|---|---|---|---|---|---|---|---|
| 00 | 0 | 0 | 2 | 7 | 0 | 0 | 1 | 10 |
| 01 | 0 | 0 | 1 | 2 | 0 | 0 | 1 | 4 |
| 02 | 0 | 0 | 0 | 2 | 0 | 0 | 2 | 4 |
| 03 | 0 | 0 | 3 | 2 | 0 | 0 | 0 | 5 |
| 04 | 0 | 0 | 1 | 2 | 0 | 0 | 1 | 4 |
| 05 | 1 | 0 | 6 | 7 | 1 | 0 | 1 | 16 |
| **合计** | **1** | **0** | **13** | **22** | **1** | **0** | **6** | **43** |

### 10.2 评审记录

| 轮次 | 日期 | 评审方式 | 总体评分 | 结论 | 处理 |
|---|---|---|---|---|---|
| R1 | 2026-12-31 | 分段独立 subagent 评审（3 代理×2 段，并发 2） | 8.2 / 7.5 / 8.0 | 62 条发现（高 1，已修） | 全部处理，见 qa/report-R1-*.md 处理记录 |

### 10.3 下游路由声明

**本 PRD 为规划级**：驱动开发前需经 `dev-specs-align` 收敛为 AI 可执行规格（八要素），或升级为开发级（补五要素：逐功能验收条目/迁移清单/端点+错误码契约表/里程碑切片表绑定 harness/范围可裁项）。Q 表 11 项已于 2026-12-31 全部确认关闭（见第 9 章状态列），下游前置条件已满足。

### 10.4 三案对比与被否方案（保留备查，承接调研报告 §15）

| 案 | 做法 | 优势 | 被否/保留原因 |
|---|---|---|---|
| A 组合集成 | rt 内核 + lx 控制面 + rel 评测 + le 模式拼装 | 最快可用 | 作为 MLoop 路线被否：四语言异构、三套状态模型需桥接、四个停更/单点依赖叠加（调研 R1/R2/R12 `[已核实]`）；但其结论保留——若用户只要「现成能用」，直接采用 loopx 单品仍是有效选项（调研 §15 速查表） |
| **B 核心自研+资产移植（推荐，本文基础）** | 自研统一内核，机制级移植 M1-M12 | 概念自洽、单语言、无外部维护风险 | 与用户「全新统一产品」确认一致；代价是研发投入与 R-01 移植走样风险（以来源对照验收缓解） |
| C 完全自研 | 不引任何代码/模板 | IP 最干净 | 作为 MLoop 路线被否：丢弃全部已验证资产、重复踩已记录的坑（调研 §15 案 C）；仅在强合规要求时启用 |

### 10.5 参考资料

- 《agent loop 六项目深度对比调研报告》：`docs/research/mloop-deep-compare-report.md`（2026-12-31，已审查）
- 六份候选画像（证据登记表）：`docs/research/profiles/{agent-runtime,loopx,loop-engineering,agent-eval-loop,Agent-Loop-Skills,single-agent-loop-kit}.md`
- 画像证据 ID 引用约定：与调研报告一致，`rt/lx/le/rel/als/kit` 前缀 + E 编号（如 als E-039 = Agent-Loop-Skills 画像 E-039 号证据）
- 本文风险编号 R-01..R-09（带连字符）是本文 8.1 的登记；调研报告 §13 的 R1-R12（无连字符）是另一套编号，互不相干
