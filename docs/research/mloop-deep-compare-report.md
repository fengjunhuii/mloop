# agent loop 六项目深度对比调研报告

日期：2026-12-31 ｜ 版本冻结时间：见 §3 各候选 commit ｜ 状态：已审查（阶段 10 独立核查 0 Critical，1 Major+6 Minor 已修复，见附录二）
评分预设：standard（12 组权重，冻结后打分；敏感性分析切换 architecture 预设）

---

## 0. 执行摘要 ◆

**调研对象**：`C:\fengjunhuii\mloop` 下 6 个同主题（agent loop）不同层级的项目。

**一句话结论**：六候选是同一个问题空间（如何让 agent 持续、可验证地迭代）在四个不同层级的解答，**互补远大于竞争**；任何"谁最好"的全局排名都必须绑定层级与口径才有意义。

**核心发现**：

1. **层级分四档**：运行时内核库（agent-runtime）、控制面产品（loopx）、方法论+工具混合资产（loop-engineering、agent-eval-loop、single-agent-loop-kit）、纯技能包/方法论库（Agent-Loop-Skills）。四档之间是依赖/组合关系，不是同位竞争。
2. **standard 预设评分**（可复算，见 §12）：loopx 78.3（K=W=100，唯一满分覆盖率）＞ agent-eval-loop 69.4 ＞ Agent-Loop-Skills 62.3 ＞ single-agent-loop-kit 59.6；agent-runtime 暂定分 76.3（区间 [76.3, 89.9]，performance 组 unknown）；loop-engineering 暂定分 67.7（区间 [67.7, 81.4]，performance 组 unknown）。**跨层排名仅作参考**；同层（方法论/技能资产层）内部：agent-eval-loop 与 loop-engineering 区间重叠不可强分，agent-eval-loop 对 Agent-Loop-Skills / single-agent-loop-kit 为确定优势。
3. **敏感性**：切换 architecture 预设后 agent-runtime（72.5→区间上探 86.2）反超 agent-eval-loop（73.9）——**架构/算法权重是排名翻转的最大杠杆**；loopx 在两种预设下均居首，领先稳健。
4. **硬门槛全部通过**：license 全部为 Apache-2.0 / MIT（读原文核实）；无强制云依赖、无遥测声明（agent-eval-loop 明文无遥测）；均可进排名。
5. **最大共性风险**：六候选中四个存在单点维护/停更（agent-runtime bus factor=1 且停更 5 个月；Agent-Loop-Skills 停更 6 个月；single-agent-loop-kit 官方声明死项目；loop-engineering bot 提交占 51%、真人核心 1 人）；只有 loopx（106 贡献者）与 agent-eval-loop（7 周龄但 455 测试+CI+论文）工程活力较好。**残余风险同样显著**：loopx 近半提交来自机器账号（8,997/17,748），审阅与回归风险依赖其未经外部验证的 canary/ratchet 体系 [lx E-007]；agent-eval-loop 默认路线重依赖容器（Harbor+Docker 兼容引擎）且 Windows 支持状态 UNKNOWN [rel E-009][rel E-065]。
6. **对"全新统一产品 PRD"的素材结论**（§15 三案）：推荐**核心自研+资产移植**路线——以 agent-runtime 的端口-适配器内核形态为架构蓝本、Agent-Loop-Skills 的五要素 loop 模型为编程模型、agent-eval-loop 的冻结评测/防作弊体系为质量门、loop-engineering 的安全资产（denylist/预算/kill-switch/演练）为运维纪律、loopx 的确定性门/lease/quota 为控制面语义、single-agent-loop-kit 的度量纪律为方法论——六者理念可融为一个产品，代码级直接整仓复用均不理想（层级异构、维护风险）。

**最大证据缺口**：全部 benchmark 均为官方自报口径（loopx LHTB、agent-eval-loop MergeReady-Bench 论文分数未提取、Agent-Loop-Skills showcase provenance 无法独立核实），**无任何第三方或本调研实测数据**；§6 给出可复现实验计划。

---

## 1. 调研背景与目标

- **目标用户**：需要为"全新统一 agent loop 产品"（工作名 MLoop）立项的产品/研发团队。
- **业务**：对 mloop 工作区下 6 个项目做横向深度对比，回答各自是什么、差异、谁适合什么，并以对比结论为素材产出详细 PRD（PRD 主体已经用户确认为"全新统一产品"）。
- **预算/手段约束**：纯本地只读调研（不执行候选代码、不装依赖、不调收费 API、不联网），因此全部实测类维度只能给"官方/计划"口径与可复现实验计划。
- **决定事项**（本报告供其输入，不拍板）：① MLoop 的架构蓝本与编程模型选型；② 各候选代码/理念资产的复用策略；③ 质量门与安全纪律的取舍。
- **完成判据**（承接 Phase 0）：冻结档案 ✓（§3）；功能树+架构+调用链 ✓（六份画像文件，§5 摘要引用）；≥20 项横评矩阵 ✓（§11，实际 30 维）；可复算评分 ✓（§12）；三案素材 ✓（§15）；详细 PRD → 后续 dev-to-prd 阶段交付。

## 2. 调研范围与方法 ◆

| 项 | 口径 |
|---|---|
| 研究日期 | 2026-12-31（单一日完成，全部 git 统计同时点执行） |
| 版本冻结 | Agent-Loop-Skills `f1169e6`（2026-06-30）｜agent-eval-loop `eb7e7bd`（2026-12-27）｜agent-runtime `a9447bb`（2026-07-23）｜loop-engineering `df4eb56`（2026-12-31）｜loopx `071a2eaf77`（2026-12-31）｜single-agent-loop-kit `c437962`（2026-10-21） |
| 深度档位 | 深度档（18 节骨架全跑；§6 无执行能力只交可复现计划，属模板允许的声明性缺项） |
| 数据来源 | 全部为本地源码/文档/git 元数据（A 级）与仓内官方文档（B 级）；**零外部网络来源**——外部统计（GitHub star/issue 活性）不在口径内 |
| 证据协议 | 每候选画像含独立 E-xxx 登记表（合计 329 条：rt 44 / lx 50 / le 45 / rel 65 / als 55 / kit 70）；本报告引用形如 `[rt E-008]`，登记表见各画像文末与 §18 |
| 方法 | 六候选并行 fork 深读（一候选一代理，源码+文档+git 三源交叉），主会话汇总矩阵与评分；§10 独立审查轮另派审查者视角代理 |
| 假设与降级记录 | ① 未执行任何候选代码 → 所有"运行行为"结论实为"代码/文档结构结论"；② benchmark 全部官方口径未实测；③ loopx 部分次要宿主、capabilities/packages 为目录级核实（画像已标 partial）；④ agent-eval-loop 论文 PDF 数值未提取；⑤ Agent-Loop-Skills showcase 的"真实运行" provenance 仓内不可独立核实 |

## 3. 候选清单与技术分类 ◆

| project_id | 层级 | 地址 | 冻结版本 | 规模 | License（读原文） | 一句话定位 |
|---|---|---|---|---|---|---|
| **agent-runtime** (rt) | L1 运行时内核库 | github.com/easylink-ai-open/agent-runtime | `a9447bb`（2026-07-23） | 50 文件 / ≈6,200 行 Python | Apache-2.0 [rt E-004] | 零依赖、provider 中立的 agent loop 内核库 |
| **loopx** (lx) | L2 控制面产品 | github.com/loopx-project/loopx | `071a2eaf77`（2026-12-31） | 10,516 文件；Python 62,684 行 + TS 46,580 行 | Apache-2.0（≤v0.4.7 MIT 历史）[lx E-011] | local-first、runtime-neutral 的长程 agent 控制面 |
| **loop-engineering** (le) | L3a 方法论+CLI 工具族 | github.com/cobusgreyling/loop-engineering | `df4eb56`（2026-12-31） | 730 文件；17 npm 包 | MIT [le E-004] | 围绕代码库运营 agent 的模式库+机检工具 |
| **agent-eval-loop** (rel) | L3b 评测插件+技能包 | github.com/relai-ai/agent-eval-loop | `eb7e7bd`（2026-12-27） | 144 文件；插件 v0.1.4 | Apache-2.0 [rel E-006] | eval 驱动的 agent 改进循环（RELAI） |
| **Agent-Loop-Skills** (als) | L3c 纯技能包/方法论库 | github.com/gaasher/agent-loop-skills | `f1169e6`（2026-06-30） | 153 文件；25 个 loop | MIT [als E-006] | 通用验证门控循环做成 Agent Skills |
| **single-agent-loop-kit** (kit) | L3d 参考实现+方法论套件 | github.com/anthropics/single-agent-loop-kit | `c437962`（2026-10-21，唯一 commit） | 215 文件；Python ≈3,233 行 | Apache-2.0（Anthropic PBC）[kit E-003] | 多代理系统折叠为单循环的度量式迁移套件 |

**竞合关系判定**（先分类后比较）：

```mermaid
graph TB
    subgraph L1["L1 运行时内核（代码资产）"]
        rt[agent-runtime]
    end
    subgraph L2["L2 控制面产品（代码资产）"]
        lx[loopx]
    end
    subgraph L3["L3 方法论/技能资产（知识资产为主）"]
        le[loop-engineering]
        rel[agent-eval-loop]
        als[Agent-Loop-Skills]
        kit[single-agent-loop-kit]
    end
    lx -->|"组合消费（宿主内嵌 loop 内核或自带 turn driver）"| rt
    le -->|"方法论寄生宿主，理念与 lx 互补"| lx
    rel -.->|"eval 门控可服务于 lx 编排的 goal"| lx
    kit -.->|"同为 eval-first 谱系（理念同源）"| rel
    als -->|"loop 五要素可跑在 rt 类内核上"| rt
```

- **竞争关系**：几乎没有同位竞争。唯一场景重叠是 loopx 与 loop-engineering（都管"长期运营 agent"），但层级不同（产品 vs 模式库），按红线不混排。
- **替代关系**：single-agent-loop-kit 的 reference_loop（282 行教学内核）与 agent-runtime 是"教学极简版 vs 生产内核"的替代关系 [kit E-033][rt E-002]。
- **依赖/互补**：als 的 loop 假设"宿主即引擎"，rt 是独立内核——互补；rel 评测任意 agent——与所有正交；lx 控制宿主——与宿主类工具互补 [rel E-013 推断]。
- **同名/分叉/归档区分**：无同名候选；kit 官方声明"not maintained, not accepting contributions"（功能性归档）[kit E-002]；als 停更 6 个月（事实性停更，无归档声明）[als E-010]。

## 4. 行业技术路线与生态分析

六个候选映射出 2025-2026 agent loop 领域的四条技术路线：

1. **内核路线（rt）**：把 loop 做成可嵌入的纯代码库——机制非策略、端口-适配器、provider 中立。受益者是下游产品（同组织 samantha-agent/agent-cloud 以精确 pin 消费 [rt E-010]）。
2. **控制面路线（lx）**：模型与工具留给宿主 harness，自己只持有跨会话状态（Goal/Todo/quota/evidence），用**确定性门（no-LLM 控制面）**替代 transcript 判断 [lx E-027]。代表"控制面与执行面分离"的趋势。
3. **评测门控路线（rel、kit）**：先建冻结评测再做改进——rel 把它做成通用插件（防作弊校验器+统计置信 [rel E-017][rel E-046]），kit 把它用于"多代理折叠单循环"的架构迁移决策 [kit E-005]。代表"eval-first"趋势（rel 有 arXiv 论文背书 [rel E-021]）。
4. **循环即资产路线（als、le）**：把 loop 本身做成可分发的知识资产——als 是 25 个"loop-as-skill"（五要素模型 [als E-014]），le 是 8 个运维 pattern+机读注册表+评分工具 [le E-011][le E-017]。代表"loop 设计的模式化/商品化"趋势。

**生态位互补图**：一个"理想的长期 agent 产品"需要全部四层——内核管单轮正确、控制面管长程推进、评测门管质量真实、模式/技能资产管可复用打法。这正是 §15 三案的组织原则。

## 5. 各候选独立深度分析

> 完整画像（功能树/架构图/调用链/算法/数据模型/证据登记表）见 `docs/research/profiles/<id>.md`，此处为决策摘要。

### 5.1 agent-runtime（rt）——零依赖运行时内核库

- **定位与理念**：六候选唯一纯代码级运行时库。"机制，不是策略"——内核拥有 loop/预算/协作机制/hooks，产品层填内容；`dependencies=[]`、provider 客户端用标准库 urllib 实现 [rt E-008][rt E-011][rt E-025]。
- **功能成熟度**：Agent 入口（ask/continue_turn）、迭代预算（默认 8 步+耗尽禁工具收尾轮）、模型重试退避、工具异常遏制、HITL 暂停、优雅中断、重复工具调用折叠、双 provider（OpenAI/Anthropic）wire 转换器+reasoning signature 回放+流式 SSE、Anthropic cache_control 滚动断点缓存、阈值压缩（tool-pair 安全）、子代理控制面（v0.2.0+：spawn/mailbox/8 工具/深度广度上限）——全部有测试（82 测试函数）[rt E-013~E-041]。
- **架构**：教科书式端口-适配器——4 个 Protocol 注入点（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy）+Noop 默认；分层单向依赖，转换器永不反向 [rt E-012][rt E-027]。
- **关键数据**：中立 Message/四 Part/LLMRequest/Response/StreamEvent；TurnResult 含 tokens/cache_usage/context_usage [rt E-022][rt E-024][rt E-040]。
- **短板**：版本漂移已证实（pyproject 0.2.7 vs `__version__` 0.2.6 vs tag 最深 v0.2.6）；bus factor=1 且停更 5 个月；无 CI；全同步阻塞、串行工具执行；chars/4 token 估算对 CJK 低估；无 docs/CHANGELOG [rt E-001][rt E-005][rt E-007][rt E-038][rt E-039][rt E-043][rt E-044]。

### 5.2 loopx（lx）——确定性控制面产品

- **定位与理念**：local-first、runtime-neutral 控制面；宿主（Codex/Claude Code/DSH 等 12+）供模型与工具，LoopX 持久化 Goal/Todo/quota/evidence 跨会话推进；**控制面本身 no-LLM**，用 MCP `should_run` 确定性门替代 transcript 判断 [lx E-001][lx E-027]。
- **功能规模**：182 个 CLI 命令 .py 模块 + 1 个契约 JSON（`ls cli_commands/` 计 183 项）[lx E-018]；6 宿主进 turn driver 标准集；43 个 capabilities；27 个可选发行包；9-10 个随包 Agent Skills；Workbench（实验）+Desktop Tauri 壳（实验）[lx E-016][lx E-017][lx E-018][lx E-030][lx E-031]。
- **工程纪律**：72 篇双语 RFC（同 PR 强制）、61 个 Lean 4 定理规格（regression/）、导入边界测试、public-safe 四级凭证扫描、maintainability ratchet、hard lease（TTL/幂等/CAS/转移）+SettlementIdentity 防重+operation journal 断点恢复 [lx E-021][lx E-020][lx E-026][lx E-030][lx E-032]。
- **benchmark 资产**：官方 LHTB 五臂研究（46 任务，均值奖励 0.4948，自报 +17.3% vs Plain Codex；单 trial 限制自述）[lx E-010]。
- **短板**：`LoopX Agent` 机器账号占近 3 月 commits 一半（8,997/17,748）——审阅带宽与回归风险依赖其 canary/ratchet 体系（外部未验证）；TS-first 双语言过渡期（.py 门面+.ts 权威并存）；实验面广（Workbench/Desktop/9 次要宿主）；Windows 支持打折（NSIS 无 Authenticode、stable/MSI 无回滚）；Node≥24.21 硬门槛；学习曲线陡（72 RFC）[lx E-007][lx E-028][lx E-030][lx E-031][lx E-039][lx E-004][lx E-021]。

### 5.3 loop-engineering（le）——模式库+机检工具族

- **定位与理念**："Stop prompting. Design the loop. Get a score."——把"调度+状态+验证链"的外围纪律做成 8 个 pattern（daily-triage/pr-babysitter/thin-loop 等）+17 starters+7 skills+17 npm 包；六原语模型（Scheduling/Worktrees/Skills/Plugins/Sub-agents/Memory）+Intent Debt 等概念词汇表 [le E-008][le E-011][le E-009]。
- **独有能力**：Loop Ready 0-100 评分（33 信号加权，源码可复算；L1=38/L2=58/L3=78 阈值+升级门）；loop-cost 成本估算器（pattern×cadence×level×maker-checker×prompt 缓存 stable_fraction）；真 dogfooding（参考仓 daily-triage 每工作日真实运行，run-log JSONL 更新至冻结日）[le E-017][le E-034][le E-028]。
- **安全纵深同类最厚**：gate.yaml 机读 denylist+maxFiles+autoMerge 白名单、loop-drill.json 熔断器注入演练、不可信输入纪律（STATE.md 外部文本=数据非指令）、loop-ledger.json 机械强制 3 次修复上限、loop-pause-all kill switch、loop-budget.md 每日限额（超 80% 降级 report-only）[le E-024][le E-027][le E-029][le E-025][le E-026]。
- **短板**：bus factor——756 commits 中 bot 占 51%，真人核心仅 Cobus Greyling 190 提交；版本双轨（仓库 tag v1.6.0 vs 主 CLI v0.2.0 vs 16 子包独立 v1.x）；npm 发布链曾出不可安装 bug（#659）与 Windows 打包问题（#879，D 级线索）；无 runtime——全依赖宿主工具能力；Loop Ready 分衡量结构就绪度而非产出质量 [le E-003][le E-007][le E-041][le E-009][le E-017]。

### 5.4 agent-eval-loop（rel）——eval 驱动改进循环（RELAI）

- **定位与理念**：evals-first——"Build evals first, then improve the agent against them"；discover→eval→improve 三段循环由 loop skill 组合；**插件自身零 LLM**（宿主 agent 就是运行时）；冻结标尺（freeze.py 摘要冻结+受控修复+新鲜上下文独立复审）[rel E-014][rel E-015][rel E-017][rel E-018]。
- **评测有效性工程**（六候选最深）：三对照（reference 满分/start 最低分/first-command 可跑）+"必须失败的捷径"grader 预览+held-out/final splits 三分+test.sh PID-1 容器自检+防作弊校验器（一次性 git 仓、SHA-256 保护清单还原、种 reward.json/陈旧 .pyc 等攻击面逐项封堵）[rel E-043][rel E-019][rel E-049][rel E-047]。
- **统计诚实**：trial 五态分类永不合并（不信 Harbor 退出码）、Wilson 噪声报告、verdict 分层贝叶斯后验置信（<10 任务自动警告）、"太少的尝试无法分辨"是合法结论 [rel E-044][rel E-046]。
- **工程质量超同龄**：455 测试函数+CI+六文件版本一致性发布校验+42 条设计原则自查；MergeReady-Bench 论文（arXiv 2612.02506）+公开数据集 [rel E-059][rel E-042][rel E-003][rel E-021]。
- **短板**：默认路线重依赖容器（Harbor+Docker 兼容引擎+uv），test.sh 为 bash、文档零 Windows 支持声明（状态 UNKNOWN [rel E-065]）；项目仅 7 周龄、2 名人类维护者、单一机构；judge 成本真实（code-review judge 每 attempt ≈20 次 LLM 调用）；宿主能力落差（Codex hooks 只能警告、Skills CLI 安装缺 hooks/examples）[rel E-009][rel E-010][rel E-052][rel E-030][rel E-055]。

### 5.5 Agent-Loop-Skills（als）——loop-as-skill 技能包

- **定位与理念**：25 个通用验证门控循环（autoresearch×6、文献写作×7、数据×4、代码优化×4、红蓝紫队×3、功效分析×1）做成 Agent Skills 开放标准技能，零依赖纯 Markdown+stdlib Python 工具（≈1,922 行），宿主即引擎；五要素模型（program/artifact slot/feedback signal/run ledger/termination）+239 行可检查 authoring rubric [als E-007][als E-014]。
- **信号工程**：13 类反馈信号（tests exit 0/单标量 metric/复杂度三元组/median_ms+sha256 行多重集指纹/新 failure class 数/rubric 分/ScholarEval grade/peer-review 分/功效/矩阵饱和增量/judge hit-rate/契约违规数）；自校准 Judge（predicted-vs-realized 台账+有界 rubric 权重微调，评审器自身被评测）[als E-044][als E-036][als E-038]。
- **防作弊细节**：禁改 ground truth（"editing what measures you to move the number defeats the loop"）；swe-loop Engineer⇄QA 写权限不相交；指纹基准防 ORDER BY 作弊（行序不敏感但需单独 eyeball）[als E-040][als E-041][als E-035]。
- **showcase**：9 个台账自洽（CIFAR 0.734→0.798=7keep/4discard；SQL 1131.754→1.055ms；复杂度 23→15）但 provenance 不可独立核实（partial）[als E-054][als E-055]。
- **短板**：停更 6 个月+bus factor=1（121 commits 单人 16 天冲刺）；无 CI 无入库测试（CONTRIBUTING"CI green"表述与现实冲突，记 conflicted [als E-051]）；**NEVER STOP 与卖点自相矛盾**——4 个 autoresearch loop 明示 loop forever 仅靠人工中断；多角色真隔离仅 Claude Code 验证，其余宿主 inline 降级 [als E-008][als E-010][als E-052][als E-039][als E-016]。

### 5.6 single-agent-loop-kit（kit）——多代理折叠单循环套件

- **定位与理念**：Anthropic 官方文章配套参考实现（"Reference implementation. Not maintained and not accepting contributions."）；Measure→Combine→Fold 三步法，"The kit does not assume a single loop always wins. It measures."——保留子代理是一等裁决 [kit E-002][kit E-005][kit E-006]。
- **度量纪律**（六候选最完整的度量子方法论）：四检入点、一次变更一次 eval、链路覆盖门（chain_coverage.py exit 1 阻断变更）、结果不清晰协议（双侧各加 4 reps+worktree 旧代码侧+配对变体名）、破坏图谱八类、读路由不只读分数 [kit E-009][kit E-010][kit E-011][kit E-031]。
- **机械脚本小而硬**：4 个零依赖脚本共 848 行——裁决规则（"变更版完成任务数变少→变更不成立"）、耦合分析（0.5/0.05 阈值出合并候选）、Wilson 95% CI、报告注入防御（clean() 转义）[kit E-029][kit E-030][kit E-031][kit E-032]。
- **知识诚实标准罕见**：README 明列"什么没真跑过"（6 步仅 fold/as-tool 两步真跑）、write-up 移除测量发现只留可复算文件、假模型分数明示"说明不了应用" [kit E-064][kit E-045][kit E-047]。
- **安全**：写门（所有改状态工具必须过 approve 回调，无门不执行）、所有权绑定（"别人的记录读起来和不存在一模一样"）、路由/工具最小权限、48 个无 key 测试锁死全部安全机制 [kit E-033][kit E-052][kit E-044][kit E-054]。
- **短板**：官方死项目（单 commit、无 tag、无人维护）；验证面窄（merge/upkeep 步零真跑）；Anthropic/Claude Code 生态绑定（6 个宿主命令+anthropic SDK）；方法论假设被迁系统可离线跑+有裁判，缺一则阻塞 [kit E-001][kit E-064][kit E-028][kit E-015]。

---

## 6. Benchmark 与实测 ◆

**环境冻结清单（声明）**：本调研无执行授权（不运行候选代码、不调收费 API），因此**零实测数据**。以下全部为官方/计划口径，五种口径禁止混算。

### 6.1 各候选既有 benchmark 资产（全部 official 自报口径）

| 候选 | 资产 | 口径 | 自报结果 | 已知限制 |
|---|---|---|---|---|
| loopx | LHTB 五臂研究（GPT-5.6 Sol/max reasoning、46 任务匹配） | official [lx E-010] | Heartbeat 均值奖励 0.4948，比 Plain Codex（0.4218）+17.3%、比 Native Codex Goal（0.4475）+10.6%；严格通过 7/46 与 Plain Codex 持平 | 每任务每模式单 trial；部分臂替换预算更长；无第三方复现 |
| loopx | 上下文投递研究（213 wakes；3.0%/5.0% first-read） | official [lx E-044] | 单层渐进视图 32.5% | 官方博客口径 |
| agent-eval-loop | MergeReady-Bench 论文（arXiv 2612.02506）+HuggingFace 公开数据集 | official [rel E-021] | README 称"results from six coding agents"；**具体分数在论文 PDF 内未提取** | 作者=维护者本人；本画像未解析 PDF |
| Agent-Loop-Skills | 9 个 showcase 台账 | official（self-consistent）[als E-054][als E-055] | CIFAR val_acc 0.734→0.798（11 迭代 7 keep）；SQL 1131.754→1.055ms；复杂度 23→15；ScholarEval 45→84；red-team 找齐 5/5 预埋弱点 | 台账数字内部自洽可复算，但"真实模型运行"的 provenance 仓内不可独立核实 |
| loop-engineering | Loop Ready score（本仓自评 100/L3）+loop-drill guardrail 演练录制 | official [le E-017][le E-027] | 自评 100；breaker/gate 注入测试 outcome=passed | **评分衡量结构就绪度，不衡量 loop 产出质量**；自评非第三方 |
| single-agent-loop-kit | 出厂两轮真跑存档（claude-opus-5） | official [kit E-056~E-059] | Run 1（returns fold）baseline 22/24→v1 23/24；Run 2（diagnostics as-tool）baseline 32/34，16 会话复核后人拍板 keep | 单人单模型两轮；write-up 刻意移除测量发现只留可复算文件 |

### 6.2 可复现实验计划（本调研建议的最低实测集）

> 原则：同黄金问题集防泄漏、五口径标注、样本量与误差可核验。以下命令均可本地执行，预估成本按各候选官方成本口径。

| # | 实验 | 冻结环境 | 步骤（可执行） | 度量 |
|---|---|---|---|---|
| E1 | loopx LHTB 复现 | commit 071a2eaf77 + GPT-5.6 Sol + 46 任务集（benchmark/LHTB/studies/five-arm-gpt56sol-max/ 公开 data.json） | 按 benchmark 目录 preregistered arms 重跑 Heartbeat vs Plain Codex 两臂；每任务 ≥3 trial（原计划仅 1） | 均值奖励、严格通过率、trial 间方差 |
| E2 | rel 评测有效性自检 | commit eb7e7bd + Harbor + 任一 Docker 兼容引擎 | 对 3 个自带示例跑 `controls.py` 三对照 + 故意植入作弊（种 reward.json/改 hidden tests）验证校验器拦截 | 拦截率/误报率；judge 调用数与花费 |
| E3 | als showcase 复算 | commit f1169e6 | 对 optimize-loop sql 案例重放 ledger（1131.754→1.055ms 可复算）；对 tournament 台账复算 judge hit-rate | 复算偏差；一次真实 Sonnet 重跑的 keep 率对比 |
| E4 | le Loop Ready 区分度 | commit df4eb56 | 对 6 仓各跑 `npx @cobusgreyling/loop audit .` + `doctor`，记录分数；人为拆除 verifier/stateFile 验证阈值门 | 各仓得分矩阵；阈值门触发正确性 |
| E5 | rt 内核行为验证 | commit a9447bb | `pip install agent-runtime` + 跑 tests/（82 函数）；用 FakeModelClient 实测预算耗尽收尾轮与重复工具折叠 | 测试通过率；预算收尾行为与文档一致性 |
| E6 | kit 冒烟复算 | commit c437962 | `cd examples/support-desk && KIT_MODEL=fake python3 evals/run_eval.py --variant smoke`（零 API 成本）+ 复算 example-run 两轮 results.jsonl | 19 行冒烟输出；22/24→23/24、32/34 复算一致 |

**优先级**：E6（零成本）> E5 > E4 > E3 > E2 > E1（成本最高，单独立项）。

## 7. 部署与运维分析

| 维度 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|
| 安装形态 | pip（零依赖）[rt E-001] | pip + Node≥24.21 + 可选 Workbench/Desktop [lx E-003][lx E-004] | npx 脚手架 / Claude Code 插件市场 / MCP [le E-006][le E-023] | 5 类路径 9+ 宿主（插件市场/Skills CLI/手动）[rel E-055] | 4 途（插件市场/npx skills add/gh skill install/cp -r）[als E-049] | cp -r skill 到目标仓 [kit E-002] |
| 前置依赖 | Python≥3.11 仅此 | Python≥3.11 + Node 24.21+（pip 不能代装）[lx E-004] | Node≥18（工具）；宿主 cron/skills 能力（运行）[le E-005] | Python≥3.11 + Harbor 路线需 uv+容器引擎 [rel E-009] | Python≥3.9（工具）+任意 Agent Skills 宿主 [als E-004] | Python≥3.10；真模型需 anthropic SDK [kit E-069] |
| 升级/回滚 | 换 pin 版本；tag 齐全但 0.2.7 漂移 [rt E-007] | `loopx update plan/apply` + `--rollback previous`（Todo 可读性预检+inode 校验）[lx E-037][lx E-038] | per-package 独立 tag（版本碎片化）[le E-007] | 插件升级与项目副本升级双轨（副本不随插件打补丁）[rel E-056] | 重装/gh skill update；建议 pin [als E-018] | 无升级通道（复制即用）[kit E-004] |
| 进程模型 | 进程内库，无常驻 | CLI 基线+可选 daemon+Workbench（Node）+Tauri 桌面 [lx E-009][lx E-030] | 无进程（寄生宿主 cron/Actions）[le E-009] | 无后台无服务，状态全在项目文件 [rel E-039] | 无 daemon，寄生宿主 [als E-050] | 无 daemon |
| Windows | 未声明（纯 Python 大概率可用） | 打折：NSIS 无 Authenticode、stable/MSI 无回滚、Workbench 不支持 [lx E-039][lx E-030] | 曾出打包问题 #879（D 级）[le E-041] | UNKNOWN（test.sh 为 bash、文档无 Windows 字样）[rel E-065] | 未声明（stdlib 工具大概率可用） | 未声明 |
| 可观测性 | TurnResult 结构化字段+事件常量，无 metrics/tracing [rt E-040] | status/history/JSON 导出契约/dash/workbench/doctor [lx E-002] | run-log JSONL+last-run 徽章+`loop status` 仪表盘 [le E-028][le E-015] | STATUS.md 看板+summarize 观测口径（只报观测不预测）[rel E-057] | ledger.tsv+plot_progress.py [als E-043] | trace JSON+run.json 溯源+PLAN.md 决策史 [kit E-047] |
| 硬件要求 | N/A（纯 CPU，模型在远端） | N/A 特殊要求未声明；Node 进程内存开销 | N/A | 容器引擎资源（Docker） | N/A | N/A |

## 8. 安全与商业化分析

### 8.1 许可矩阵（固定版本，读 LICENSE 原文）

| 候选 | License | 商用 | 二开/再分发 | 注意项 | 硬门槛 |
|---|---|---|---|---|---|
| rt | Apache-2.0 全文 201 行 [rt E-004] | ✅ | ✅ | 版本漂移影响 pin 复现 | **pass** |
| lx | Apache-2.0 + NOTICE；≤v0.4.7 为 MIT（LICENSE-MIT 保留）；apps/workbench 独立 MIT [lx E-011] | ✅ | ✅ | open-core：企业面（RBAC/SSO/多租户/PG authority）在闭源 loopx-cloud [lx E-029] | **pass**（开源面） |
| le | MIT（Cobus Greyling and contributors）[le E-004] | ✅ | ✅ | 17 子包同 MIT | **pass** |
| rel | Apache-2.0 全文 [rel E-006] | ✅ | ✅ | 机构（RELAI/马里兰系）研究项目背景 | **pass** |
| als | MIT（Gabriel Asher 2026）[als E-006] | ✅ | ✅ | 无 | **pass** |
| kit | Apache-2.0；**版权行占位未填**，实际版权头 Anthropic PBC [kit E-003] | ✅ | ✅ | AS IS 无任何担保；官方不维护 | **pass**（法务复核建议：版权行占位） |

隐私/数据驻留/离线硬门槛：六候选全部本地优先、无强制云依赖；rel 明文无遥测、密钥按名引用宿主永不读值 [rel E-058]；als 密钥永不读值只读 presence-booleans [als E-032]；lx 本地 SQLite/File 权威零外部基础设施（企业 PG 在闭源侧）[lx E-029]——**三项硬门槛全部 pass（开源头文件证据）**。

### 8.2 安全机制对比

| 机制 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|
| 权限分级 | ToolEffect 五类+CollaborationMode 双维封锁 [rt E-029][rt E-032] | owner/safety/publication/private-data 四类门 [lx E-015] | gate.yaml 机读 denylist+maxFiles+autoMerge 白名单 [le E-024] | 冻结测试编辑守卫（hooks）[rel E-030] | 禁改 ground truth+写权限不相交（swe-loop）[als E-040][als E-041] | 写门（无 approve 不执行）+所有权绑定 [kit E-033][kit E-052] |
| 预算/熔断 | 迭代预算 8 步+收尾轮 [rt E-015] | quota/spend/should-run 决策 [lx E-032] | loop-budget.md 限额+超 80% 降级+kill switch 标签 [le E-026] | 花费对照预算记录、超预算须批准 [rel E-054] | budget 默认 8/patience 3；**4 个 loop NEVER STOP 例外** [als E-045][als E-039] | Budget(max_turns/max_tokens 含子代理 charge) [kit E-033] |
| 注入防御 | 工具结果 JSON 信封结构化 [rt E-017] | public-safe 四级凭证扫描 [lx E-026] | STATE.md 外部文本=数据非指令+Pre-Flight Check [le E-029][le E-030] | 导入内容不可信原则+校验器信任模型 [rel E-063][rel E-047] | 沙箱禁 ../ 逃逸；密钥不进对话 [als E-026][als E-032] | 报告 clean() 转义+工具描述禁真实 id [kit E-030][kit E-036] |
| 演练/审计 | 82 测试（本地手跑）[rt E-041] | 61 Lean 定理+导入边界测试+verify_tree 防重测试 [lx E-048][lx E-020] | loop-drill.json 注入演练录制 [le E-027] | 455 测试+防作弊攻击面逐项封堵 [rel E-059][rel E-047] | 无 CI/无入库测试（conflicted）[als E-051] | 48 无 key 测试锁死安全机制 [kit E-054] |
| 明确非目标 | 无沙箱（产品层职责）[rt E-003] | 非 autonomous production controller [lx E-015] | 无 runtime [le E-009] | 非沙箱（不防 root 级攻击者）[rel E-064] | 人工监督定位、授权测试边界 [als E-012][als E-023] | AS IS 无支持 [kit E-068] |

### 8.3 商业化能力

- **lx** 最接近商业化产品：open-core 结构清晰（Apache 开源核心+闭源 cloud 企业面）、DCO、ADOPTERS.md、多语言文档、Discord 社区、dsh-plugin.org 收录 [lx E-029][lx E-050]。
- **rt** 定位为内部内核外溢的开源库（下游 samantha-agent/agent-cloud 精确 pin），版本纪律成文但执行已有漂移 [rt E-010][rt E-001]。
- **le/als** MIT 可自由商用，但都无商标/支持/托管服务层。
- **rel** 有论文+数据集的学术商业化路径，产品化程度 v0.1.x。
- **kit** 官方声明不维护不收贡献——商业化只能 fork 自担 [kit E-002][kit E-068]。

## 9. 成本与投入产出分析 ◆

> 全部为**估计（estimated）口径**——基于各仓官方声明的成本模型推算，无实测。币种：模型 token 计费以各 provider 牌价为准（本报告不引用具体价格，避免时效失效）。

**TCO 结构模型**（统一公式）：

```
TCO(方案) = 一次性(安装/脚手架/评测集构建)
          + 运行成本(每 loop/每 turn 的模型调用 × 频率) 
          + 判官成本(judge/reviewer LLM 调用，如有)
          + 人的介入成本(审批/检入/修复)
          + 维护成本(依赖升级/兼容修复/停更风险对冲)
```

| 成本项 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|
| 一次性 | 极低（pip 即用） | 中（Node 24 环境+概念学习曲线 72 RFC） | 低（npx init 5 分钟） | 中高（eval 集构建+容器环境） | 低（cp -r） | 低-中（eval 契约两要素前置） |
| 运行成本控制 | 无内建（产品层职责）；缓存断点可降本 [rt E-031] | quota/spend 全链类型化+should-run 门 [lx E-032] | **独有成本估算器** loop-cost（stable_fraction 缓存建模）+每日限额+超 80% 降级 [le E-034][le E-026] | 诚实记账但 judge 贵（code-review ≈20 调用/attempt）[rel E-052][rel E-054] | budget/patience 默认保守；文献工具有免费档，Sonar/bgpt 付费 [als E-045][als E-032] | probe→估算→两档有效数字防假精度；fake 冒烟零成本 [kit E-032][kit E-045] |
| 人的介入 | 产品层自定 | 四类审批门+typed preview [lx E-015] | week one 强制 report-only+每 pattern human_gates [le E-008][le E-033] | 用户 sign-off 冻结+每改动裁决 [rel E-017] | 人工监督是定位前提（NEVER STOP 靠人停）[als E-012] | 四检入点停轮等答 [kit E-009] |
| 维护风险成本 | **高**（停更 5 月+版本漂移，接入后自担） | 中（活跃但 AI 生成巨量，ratchet 体系有效性未验证） | 中（真人核心 1 人，但 dogfooding 活着） | 中低（7 周新项目，节奏快但年轻） | **高**（停更 6 月） | **极高**（官方死项目） |

**分组结论**（个人/小团队/中企业口径，低中高三档）：
- 个人/小团队最低门槛：als（cp -r 即用）、le（npx 5 分钟）、kit（复制+冒烟零成本）；最高门槛：lx（Node 24+概念体系）、rel（容器+eval 构建）。
- 规模化（多团队/长程运行）：只有 lx 提供企业化路径（open-core→cloud；quota/lease/审计）；其余候选无多租户/治理层。
- 成本治理能力排序（估计口径）：le（估算器+预算+降级）＞ lx（quota 全链）＞ kit（估算纪律）＞ rel（记账诚实但判官贵）＞ als（保守默认）＞ rt（无内建）。

## 10. 开源生态与成熟度分析

> 统计时间窗：全部 git 统计执行于 2026-12-31（与冻结同日），窗口声明见各画像。

| 维度 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|
| commit 总数 | 11（6.5 周窗口）[rt E-007] | 26,492（7 个月）[lx E-008] | 756（7 个月）[le E-002] | 96（7 周）[rel E-010] | 121（16 天冲刺）[als E-008] | **1** [kit E-001] |
| 贡献者 | 1 人 [rt E-007] | 106（近 3 月；机器账号占近半）[lx E-006][lx E-007] | ≥9（bot 51%，真人核心 1）[le E-003] | 6（人类 5+release bot）[rel E-012] | 1 人（两署名判定同人）[als E-008] | 1 [kit E-001] |
| 最近提交 | 2026-07-23（停更≈5 月） | 2026-12-31（冻结日） | 2026-12-31（冻结日；run-log 当日更新）[le E-028] | 2026-12-27 | 2026-06-30（停更≈6 月） | 2026-10-21（唯一 commit） |
| 版本健康 | **漂移**（0.2.7/0.2.6/tag 不一致）[rt E-001][rt E-005] | v2.4.10，发布说明链完整 [lx E-009] | 双轨（仓 tag vs CLI vs 子包）[le E-007] | v0.1.4，六文件一致性机器校验 [rel E-003] | 全部 0.1.0 无 tag [als E-007] | 无版本号无 tag [kit E-004] |
| CI | 无 [rt E-038] | 有（ruff/mypy/canary premerge/双语门）[lx E-024][lx E-036] | 有（22 workflows）[le E-035] | 有（ci.yml+release 校验）[rel E-042] | **无**（CONTRIBUTING 声明与现实冲突 conflicted）[als E-051] | 无 [kit E-004] |
| 测试 | 82 函数（手跑）[rt E-041] | 1,961 test 文件+playwright e2e [lx E-019] | ≈498 用例/37 文件 [le E-036] | 455 函数+4 行为验收文档 [rel E-059][rel E-034] | 无（sandbox 案例 gitignored）[als E-052] | 48 方法/770 行 [kit E-054] |
| 文档 | README+AGENTS.md（无 docs/）[rt E-044] | 72 RFC 双语+课程+协议文档 [lx E-021] | 28 篇 docs+12 失败故事 [le E-030][le E-037] | DESIGN+42 原则+4 指南+论文 [rel E-007][rel E-061] | 4 docs+authoring rubric 239 行 [als E-014] | README+RUNBOOK+答案钥+诚实清单 [kit E-064] |
| 形态定位 | 内部内核外溢 | 社区产品（open-core） | 个人方法论项目（dogfooding） | 机构研究项目 | 个人实验项目 | 官方参考实现（死） |

**流行度≠质量**的显式声明：lx 的 26k commits 中近半为机器账号——高活性不等于高审阅质量；kit 的 1 个 commit 背后是 Anthropic 官方与完整测试——低活性不等于低工程质量。生态分按"可持续获得修复与演进的概率"给出。

## 11. 多维度横向对比矩阵 ◆

> 30 维（evaluation-dimensions 全集）；每格：状态（✓=verified / ◐=partial / ?=unknown / N/A=与场景无关+理由）｜事实｜证据号。层级差异见 §3；本矩阵是事实对照，不是排名。

### 11.1 功能与定位组

| # | 维度 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|---|
| 01 | 项目概况 | ✓ 独立内核库，11 commits 单人 [rt E-007] | ✓ 产品级控制面 v2.4.10 [lx E-003] | ✓ 模式库+17 npm 包 v1.6/v0.2 双轨 [le E-007] | ✓ RELAI 插件 v0.1.4 [rel E-001] | ✓ 25 loop 技能包 0.1.0 无 tag [als E-007] | ✓ 官方参考实现无版本 [kit E-004] |
| 02 | 核心理念 | ✓ 机制非策略/零依赖/provider 中立 [rt E-011] | ✓ 确定性门 no-LLM 控制面 [lx E-027] | ✓ 设计 loop 替代手打 prompt+六原语 [le E-009] | ✓ evals-first+冻结标尺 [rel E-014][rel E-017] | ✓ loop-as-skill+五要素 [als E-014] | ✓ 度量优先的架构迁移（单循环不预设必胜）[kit E-006] |
| 03 | 产品定位 | ✓ 库（被组合消费）[rt E-003] | ✓ 长程 agent 控制面+工作区 [lx E-001] | ✓ 围绕代码库的运维模式 [le E-008] | ✓ 任意 agent 的评测改进 [rel E-050] | ✓ 通用迭代循环资产 [als E-003] | ✓ 自有多代理系统的折叠迁移 [kit E-002] |
| 04 | 功能体系 | ◐ 内核面全/产品面有意为零 [rt E-013~E-035] | ✓ 182 CLI 模块+契约 JSON+43 capabilities+12 宿主（次要宿主 ◐）[lx E-018][lx E-032] | ✓ 8 pattern+17 starter+7 skill+17 工具 [le E-011][le E-014] | ✓ 8 skills+4 hooks+16 检查器 [rel E-022~E-032] | ✓ 25 loop×6 组+13 信号类 [als E-019~E-024][als E-044] | ✓ 6 步方法论+4 脚本+可运行示例 [kit E-008][kit E-029] |
| 15 | 前端设计 | N/A 库无 UI（与场景无关：定位即无 UI） | ◐ Workbench experimental+Tauri desktop 预览 [lx E-030][lx E-031] | ✓ GitHub Pages 展示站+pattern picker [le E-008] | ◐ trace-review 用项目自有栈（非自带 UI）[rel E-024] | N/A 技能无 UI | N/A 套件无 UI |
| 18 | 扩展性 | ✓ 4 Protocol+3 注入件 [rt E-012] | ✓ CapabilityRegistry+extension 轴+namespace 注册 [lx E-002] | ✓ registry.yaml 机读驱动+--with-foundry 预设 [le E-011][le E-021] | ✓ runner/judge/mock/栈四扩展点 [rel E-038] | ◐ fork loop 自定义（rubric 支持）；宿主适配器未实现 [als E-053] | ✓ skill 按步文件可手工执行降级 [kit E-028] |
| 19 | 集成能力 | ◐ 2 provider（Gemini 等未实现）[rt E-024] | ✓ 12+ 宿主/6 进标准集+MCP+hooks+Lark/GitHub 扩展 [lx E-016][lx E-017] | ✓ 4 一等工具+10 示例+MCP server+插件 [le E-020][le E-038][le E-022] | ✓ 9+ 宿主形态+Harbor 可换 native runner+agent-neutral MCP sidecar [rel E-055][rel E-037][rel E-051] | ◐ Agent Skills 标准≈30 宿主宣称；子代理真隔离仅 Claude Code 验证 [als E-016] | ◐ Claude Code 深度绑定（6 宿主命令），有降级路径 [kit E-028] |

### 11.2 技术与数据组

| # | 维度 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|---|
| 05 | 系统架构 | ✓ 端口-适配器分层单向 [rt E-012][rt E-027] | ✓ 六层控制面+导入边界测试强制 [lx E-002] | ✓ thin umbrella CLI+注册表驱动五层 [le E-015][le E-011] | ✓ 双层解耦（template/relai 项目自有）[rel E-036] | ✓ 自包含技能布局硬约束 [als E-027] | ✓ 三层松耦合（方法论/机械/载体）[kit E-007][kit E-011] |
| 06 | 技术栈 | ✓ Python≥3.11 零依赖+urllib [rt E-008][rt E-025] | ✓ Python+TS 6.0.3 双语 TS-first 过渡；pip 仅 tzdata [lx E-004][lx E-040] | ✓ TS ESM Node≥18；根 devDeps 仅 ajv+yaml [le E-005] | ✓ Python≥3.11 stdlib-only+可选容器 [rel E-040][rel E-009] | ✓ 纯 Markdown+stdlib Python≥3.9 [als E-004] | ✓ 纯 stdlib Python≥3.10+可选 anthropic SDK [kit E-062][kit E-069] |
| 07 | 模块设计 | ✓ 模块地图成文+依赖方向纪律 [rt E-011][rt E-027] | ✓ TS 单一权威不变量（禁长期双语）[lx E-028] | ✓ readiness-core 共享内核+PASS_THROUGH 直通 [le E-019][le E-015] | ✓ 16 检查器单一职责+退出码契约 [rel E-031][rel E-048] | ✓ 五子目录布局+一层引用规则 [als E-027][als E-028] | ✓ 步骤文件一次读一步+脚本零依赖铁律 [kit E-008][kit E-062] |
| 08 | 源码分析 | ✓ src 26/26 全读，4 调用链 [rt E-014~E-036] | ✓ 3 调用链+规模实测（62,684+46,580 行）[lx E-022][lx E-016] | ✓ 4 调用链+评分公式逐行 [le E-017][le E-020] | ✓ 5 调用链+校验器逐行 [rel E-043~E-047] | ✓ 25 loop 全盘点+3 机制解剖 [als E-036][als E-039][als E-041] | ✓ 3 调用链+4 脚本逐行 [kit E-029~E-033] |
| 09 | 核心算法 | ✓ 预算收尾/退避/压缩/缓存断点/重复折叠 [rt E-015][rt E-016][rt E-034][rt E-020] | ✓ SettlementIdentity 防重/hard lease CAS/verify_tree [lx E-032][lx E-030][lx E-020] | ✓ 33 信号加权评分+成本估算模型 [le E-017][le E-034] | ✓ 冻结 digest/三对照/分层贝叶斯/trial 五态 [rel E-043][rel E-046][rel E-044] | ✓ 自校准 judge/去偏 pairwise/MAP-Elites 变体 [als E-036][als E-038] | ✓ 耦合度算法/链路覆盖门/Wilson CI [kit E-030][kit E-031][kit E-047] |
| 10 | 数据架构 | ◐ 内存态中立模型，无持久化（设计取舍）[rt E-003] | ✓ SQLite 权威四表+registry/journal [lx E-015][lx E-033] | ✓ STATE.md 三段+run-log JSONL+drill 记录 [le E-029][le E-028][le E-027] | ✓ relai/ 文件契约+frozen.json digest [rel E-048][rel E-043] | ◐ ledger.tsv append-only（薄）[als E-042][als E-043] | ✓ results.jsonl+run.json 溯源+PLAN 恢复 [kit E-047][kit E-016] |
| 11 | 数据流 | ✓ 请求→工具→回填→finalize（TurnResult）[rt E-014] | ✓ effect interpreter：model→effect→observation→model [lx E-002][lx E-013] | ✓ cron→triage 脚本→STATE→badge→run-log 链 [le E-032] | ✓ build→validate→freeze→run→summarize→verdict [rel E-043][rel E-044] | ✓ propose→run→score→keep/revert→log 五步循环 [als E-036][als E-039] | ✓ audit→baseline→变更→compare→裁决 [kit E-008][kit E-023] |
| 12 | 工作流 | ✓ 预算循环+终态四型+子代理 7 态状态机 [rt E-014][rt E-035] | ✓ turn route×result kind 双枚举+lease 状态+恢复路径 [lx E-016][lx E-032] | ✓ pattern phases+escalation+3 次修复台账强制 [le E-033][le E-025] | ✓ eval 生命周期 draft→frozen→repair→refreeze [rel E-017] | ✓ 迭代 10 步（tournament）/8 步 checklist（karpathy）[als E-036][als E-039] | ✓ 六步严格一次一步+四检入点+恢复规则 [kit E-008][kit E-009] |
| 13 | AI 能力 | ✓ 2 provider/流式/多模态/reasoning 回放/缓存/子代理 [rt E-025][rt E-026][rt E-031][rt E-035] | ✓ 自身 no-LLM；宿主矩阵 12+；attached/managed 双模式 [lx E-027][lx E-009] | N/A 无模型调用（方法论仓，与场景无关）[le E-009] | ✓ 插件零 LLM；judge 双轨+校准+独立复审 [rel E-015][rel E-052][rel E-053] | ✓ judge=宿主模型+自校准；文献 5 源降级链 [als E-038][als E-031] | ✓ KIT_MODEL 抽象+fake 冒烟防误读 [kit E-046][kit E-045] |
| 14 | API 体系 | ✓ 117 导出符号/4 协议/公开 API 矩阵 [rt E-005][rt E-012] | ✓ 182 CLI 模块+契约 JSON+MCP 三工具+本地 HTTP+hooks+protocols 文档 [lx E-018][lx E-027][lx E-002] | ✓ 13 前门命令+MCP 3 tools+4 resources [le E-015][le E-022] | ✓ 检查器 CLI 全--help+16 脚本退出码契约+runner 契约 [rel E-048][rel E-037] | ✓ frontmatter+tools CLI+run.yaml 绑定+JSON Schema [als E-046][als E-037] | ✓ 脚本统一 CLI --help 全文档化 [kit E-029] |
| 16 | 性能分析 | ? 无任何 benchmark（unknown） | ◐ LHTB 官方自报+17.3%（无第三方复现）[lx E-010] | ? 评分≠性能，无产出质量度量（unknown） | ◐ 论文存在分数未提取 [rel E-021] | ◐ showcase 自报可复算，provenance ◐ [als E-054] | ◐ 两轮真跑官方记录（n=2 轮窄）[kit E-056] |
| 17 | 准确性 | ? 未测 | ? 无准确性口径（任务级 23 升/13 平/10 降是官方口径）[lx E-010] | ? 未测 | ✓ 防作弊+统计置信机制在（效果未实测）[rel E-047][rel E-046] | ◐ 信号防作弊设计在；showcase 数字自洽 [als E-040][als E-055] | ◐ 出厂两轮+16 会话复核（官方口径）[kit E-057] |

### 11.3 工程与安全组

| # | 维度 | rt | lx | le | rel | als | kit |
|---|---|---|---|---|---|---|---|
| 20 | 部署能力 | ✓ pip 零依赖即用 [rt E-001] | ✓ 三档安装+doctor+update/rollback [lx E-037][lx E-038] | ✓ npx/插件市场/MCP 三分发 [le E-006][le E-023] | ✓ 5 类安装 9+ 宿主（Windows ？）[rel E-055][rel E-065] | ✓ 4 途安装 [als E-049] | ✓ 复制即用（无升级通道）[kit E-002] |
| 21 | 硬件要求 | N/A（CPU 库） | N/A 未声明特殊要求 | N/A | ◐ 需容器引擎资源 | N/A | N/A |
| 22 | 成本分析 | ◐ 缓存可降本，无内建预算 [rt E-031] | ✓ quota/spend 类型化全链 [lx E-032] | ✓ 估算器+限额+降级+kill switch [le E-034][le E-026] | ✓ 记账诚实+judge 贵 [rel E-052][rel E-054] | ✓ budget/patience 默认 [als E-045] | ✓ 估算纪律+免费冒烟 [kit E-032][kit E-045] |
| 23 | 安全体系 | ◐ ToolEffect 分级无沙箱 [rt E-029][rt E-003] | ✓ 四类门+worktree 铁律+minisign（Windows 签名缺）[lx E-015][lx E-036][lx E-039] | ✓ denylist+演练+不可信输入+约束台账（最厚）[le E-024][le E-027][le E-029] | ✓ 防作弊校验器+信任模型+非沙箱声明 [rel E-047][rel E-064] | ✓ 禁改 ground truth+密钥卫生+授权边界（NEVER STOP 例外）[als E-040][als E-032][als E-039] | ✓ 写门+所有权绑定+注入防御 [kit E-033][kit E-052][kit E-030] |
| 24 | 稳定性 | ◐ 重试/中断/折叠在；全同步串行 [rt E-016][rt E-039] | ✓ journal+checkpoint+恢复路径+回滚预检 [lx E-032][lx E-038] | ◐ 熔断器概念+演练录制（宿主侧行为 ?）[le E-027] | ✓ 幂等恢复（只补缺失 attempt）[rel E-044] | ✓ plateau/budget 终止+best-not-last（NEVER STOP 例外）[als E-039][als E-045] | ✓ 续跑/错误分离/崩溃阻裁决 [kit E-047][kit E-029] |
| 25 | 测试与质量 | ◐ 82 测试无 CI [rt E-041][rt E-038] | ✓ 1,961 文件+Lean 定理+ratchet（AI 提交审阅风险 ？）[lx E-019][lx E-007] | ✓ 498 用例+22 workflows+失败故事 [le E-036][le E-037] | ✓ 455 函数+行为验收+CI+发布校验 [rel E-059][rel E-034][rel E-042] | ✗ 无 CI 无入库测试（conflicted 声明）[als E-051][als E-052] | ✓ 48 测试+出厂真跑留档 [kit E-054][kit E-056] |
| 26 | 可观测性 | ◐ 结构化字段+事件 Sink [rt E-040] | ✓ status/history/JSON 契约/视图 [lx E-002] | ✓ JSONL run-log+徽章+仪表盘 [le E-028] | ✓ STATUS 看板+五态观测 [rel E-057][rel E-044] | ✓ ledger+绘图 [als E-043] | ✓ 全链路留痕（trace/run.json/PLAN/change.md）[kit E-047] |
| 27 | 开源生态 | ✗ 单人停更 5 月 [rt E-007] | ✓ 106 贡献者 7 个月（机器账号近半 ◐）[lx E-006][lx E-007] | ◐ bot 51% 真人核心 1，dogfooding 活着 [le E-003][le E-028] | ◐ 7 周龄 6 人，节奏快但年轻 [rel E-010] | ✗ 单人停更 6 月 [als E-010] | ✗ 官方死项目 [kit E-002] |
| 28 | 商业化能力 | ◐ Apache-2.0 可嵌入；下游 pin 生态 [rt E-010] | ✓ open-core+多语言+社区（企业面闭源）[lx E-029][lx E-050] | ◐ MIT 自由；无服务层 | ◐ Apache-2.0+论文/数据集路径 [rel E-021] | ◐ MIT 自由；无服务层 | ◐ Apache-2.0 但 AS IS 死项目 [kit E-068] |
| 29 | 优缺点与风险 | 见 §5.1：停更/漂移/无 CI/同步串行/CJK 估算 | 见 §5.2：AI 提交审阅/双语过渡/实验面/Windows 折扣 | 见 §5.3：bus factor/版本双轨/npm 事故/无 runtime | 见 §5.4：容器重依赖/Windows ？/judge 成本/7 周龄 | 见 §5.5：停更/无 CI/NEVER STOP 矛盾/宿主绑定 | 见 §5.6：死项目/验证面窄/生态绑定 |
| 30 | 发展潜力 | ◐ 架构优秀但无社区动力；下游产品矩阵是其生命力 | ✓ 高频演进+TS-first 迁移+benchmark 工程化（E0-E4 计划）[lx E-028][lx E-035] | ◐ 模式库可持续（dogfooding），工具链碎片化待整 | ◐ 学术+工程双轮，7 周即 455 测试，潜力高但早期 [rel E-059] | ✗ 停更；理念被广泛引用的价值仍在 | ✗ 官方冻结；价值=方法论与教学资产 |

## 12. 综合评分与场景排名 ◆

### 12.1 评分口径声明

- 预设：**standard**（权重冻结：function 12 / architecture 12 / technology 10 / performance 12 / data 8 / integration 10 / deployment 7 / security 8 / ux 5 / ecosystem 5 / cost 5 / commercial 6，合计 100）。
- 锚点：0=已证实完全缺失 … 5-6=满足一般需求 … 9=显著领先（评分看证据，不为宣传加分）。
- 状态三分：verified（有证据 ID）/ unknown（证据不足，**不计 0 分**，进入区间）/ not_applicable（给与场景无关的理由）。
- 本调研的 N/A 口径：仅 §11 矩阵中 4 处（rt 前端、als/kit 前端、le AI 能力、各候选硬件 N/A），且不进入评分（评分维度不涉及前端与硬件组）。
- **层级声明**：rt 是库、lx 是产品、其余四者是方法论/技能资产——全局排序仅作"资产价值"参考；同层可比集只有 L3 四候选（rel/le/als/kit）。

### 12.2 逐组评分表（0-10）

| 评分组（权重） | rt | lx | le | rel | als | kit | 主要依据 |
|---|---|---|---|---|---|---|---|
| function (12) | 5 | 9 | 6 | 7 | 7 | 5 | lx 产品面最全 [lx E-018]；als 25 loop 广度 [als E-007]；rel 三循环+专项 [rel E-016]；rt/kit 范围窄但完整 [rt E-013][kit E-008] |
| architecture (12) | 9 | 8 | 7 | 8 | 7 | 7 | rt 教科书端口-适配器 [rt E-012]；lx 边界测试强制但双语过渡 [lx E-002][lx E-028]；rel 双层解耦 [rel E-036] |
| technology (10) | 8 | 9 | 7 | 9 | 8 | 8 | lx SettlementIdentity/lease [lx E-032]；rel 防作弊+贝叶斯 [rel E-047][rel E-046]；rt 压缩/缓存算法 [rt E-034] |
| performance (12) | **unknown** | 6 | **unknown** | 5 | 5 | 4 | 全员无实测；lx 官方 benchmark 计 6（自报口径）；rel 论文在分数缺计 5；als showcase 自报计 5；kit n=2 轮计 4 |
| data (8) | 6 | 9 | 6 | 7 | 5 | 7 | lx SQLite 权威+journal+lease [lx E-015]；kit 溯源完整 [kit E-047]；als 仅 TSV 台账 [als E-042] |
| integration (10) | 8 | 9 | 8 | 9 | 7 | 5 | rel 9+ 宿主+runner/judge 中立 [rel E-055]；lx 12+ 宿主+MCP [lx E-017]；kit Claude 绑定 [kit E-028] |
| deployment (7) | 8 | 7 | 6 | 5 | 8 | 7 | rt/als 零依赖即用；rel 容器门槛+Windows ？[rel E-009][rel E-065]；lx Node 硬门槛+Windows 折扣 [lx E-004][lx E-039] |
| security (8) | 6 | 8 | 8 | 9 | 6 | 8 | rel 防作弊纵深 [rel E-047]；le 演练+kill switch [le E-027]；kit 写门+48 测试锁死 [kit E-033][kit E-054]；lx 四类门（Windows 签名缺）[lx E-039]；rt 无沙箱声明 [rt E-003] |
| ux (5) | 5 | 7 | 7 | 6 | 6 | 7 | kit RUNBOOK 10 分钟+答案钥 [kit E-061]；le 5 分钟起步+doctor top-3 [le E-008][le E-016]；lx 陡学习曲线 [lx E-021] |
| ecosystem (5) | 2 | 7 | 5 | 4 | 2 | 1 | §10 生态表：lx 唯一可持续社区；rt/als 停更；kit 官方死 |
| cost (5) | 8 | 6 | 8 | 5 | 5 | 7 | le 估算器独有 [le E-034]；kit 免费冒烟+估算纪律 [kit E-032]；rel judge 成本 [rel E-052] |
| commercial (6) | 6 | 7 | 6 | 6 | 6 | 5 | lx open-core 结构完整 [lx E-029]；kit AS IS 死项目 [kit E-068] |

### 12.3 可复算综合分

**公式**：V=Σ(权重×分数)/10；W=去 N/A 后权重和；K=verified 权重和；覆盖率=K/W；暂定分=100V/K；区间=[100V/W, 100(V+U)/W]，U=W−K。

**agent-runtime**（performance 组 unknown，W=K=88）：
V=(12×5+12×9+10×8+8×6+10×8+7×8+8×6+5×5+5×2+5×8+6×6)/10=(60+108+80+48+80+56+48+25+10+40+36)/10=**67.1**
暂定分=100×67.1/88=**76.3**；区间=[76.3, 76.3+100×12/88]=[**76.3, 89.9**]；覆盖率 0.88 ✓（≥0.8，进排名，报区间）

**loopx**（K=W=100）：
V=(108+96+90+72+72+90+49+64+35+35+30+42)/10=**78.3**；综合分=**78.3**；覆盖率 1.0 ✓

**loop-engineering**（performance unknown，W=K=88）：
V=(72+84+70+48+80+42+64+35+25+40+36)/10=**59.6**
暂定分=100×59.6/88=**67.7**；区间=[**67.7, 81.4**]；覆盖率 0.88 ✓

**agent-eval-loop**（K=W=100）：V=(84+96+90+60+56+90+35+72+30+20+25+36)/10=**69.4**；综合分=**69.4**；覆盖率 1.0 ✓

**Agent-Loop-Skills**（K=W=100）：V=(84+84+80+60+40+70+56+48+30+10+25+36)/10=**62.3**；综合分=**62.3**；覆盖率 1.0 ✓

**single-agent-loop-kit**（K=W=100）：V=(60+84+80+48+56+50+49+64+35+5+35+30)/10=**59.6**；综合分=**59.6**；覆盖率 1.0 ✓

### 12.4 排名（含三选一判定：确定优势/无显著差别/待验证）

**同层 L3（方法论/技能资产层）正式排名**：

| 排名 | 候选 | 分数 | 判定 |
|---|---|---|---|
| 1（并列区间） | agent-eval-loop | 69.4（点） | 与 le 区间 [67.7,81.4] 重叠 → **与 le 无显著差别（待验证）** |
| 1（并列区间） | loop-engineering | 67.7 点 / [67.7, 81.4] | 若其 performance 实测良好可上探至第一 |
| 3 | Agent-Loop-Skills | 62.3（点） | 被 rel 确定优势压过（62.3 < 69.4 无重叠）；与 kit 差 2.7——两点分排序在公式下确定，但差距小，判**弱确定优势**（公式外的保守判断，待 performance 实测复核） |
| 4 | single-agent-loop-kit | 59.6（点） | — |

**跨层参考（非正式，仅供"资产价值"比较，不做全局冠军宣称）**：
- lx 78.3（覆盖率 1.0）> rt 暂定 76.3（上探 89.9）> rel 69.4 > le 67.7 [67.7,81.4] > als 62.3 > kit 59.6。
- lx 对 rel/als/kit 为**确定优势**（点分无重叠）；lx 对 rt **待验证**（rt 上探区间覆盖 78.3）。

### 12.5 敏感性分析

切换 **architecture 预设**（architecture 20 / technology 18 / performance 12 / data 10 / integration 12 / function 8 / deployment 4 / security 5 / ux 2 / ecosystem 3 / cost 2 / commercial 4 = 100）：

| 候选 | standard | architecture 预设 | 变化 |
|---|---|---|---|
| loopx | 78.3 | **80.7** | 保持第一，领先扩大 |
| rt | 76.3 [76.3,89.9] | 72.5 [72.5, 86.2] | 点分降（W=88 不变） |
| rel | 69.4 | **73.9** | 升，反超 rt 点分 |
| le | 67.7 [67.7,81.4] | 68.5 [68.5, 82.1] | 微升 |
| als | 62.3 | 64.8 | 微升 |
| kit | 59.6 | 62.1 | 微升 |

**影响最大的指标**：architecture/technology 权重放大后 **rt 与 rel 排名互换**（点分口径：rel 73.9 > rt 72.5，但 rt 区间 [72.5, 86.2] 仍覆盖 73.9，不可下确定结论；rt 架构最强但缺评测/性能证据，rel 防作弊算法权重受益）。**领先不反转的结论**：loopx 两预设均第一；kit 两预设均垫底；als 始终低于 rel/le。硬门槛（license/安全/隐私）不随权重变化，全部 pass。

---

## 13. 优缺点及风险分析

### 13.1 风险登记表（概率/影响/缓解）

| # | 风险 | 涉及 | 概率 | 影响 | 缓解 | 适用条件 |
|---|---|---|---|---|---|---|
| R1 | 停更/死项目：rt（5 月）、als（6 月）、kit（官方死） | rt/als/kit | 已发生 | 采纳后修复无门 | fork 自维护；仅取理念/资产不依赖其演进；pin 死版本 | 直接采用代码时 |
| R2 | bus factor=1 或 bot 占比过高：rt/als 单人；le 真人核心 1 人；lx 机器账号近半 | rt/als/le/lx | 已发生 | 演进与审阅质量不可持续 | 关键依赖需二次审阅；参与上游或自建维护 | 长期嵌入产品时 |
| R3 | 版本漂移：rt 0.2.7/0.2.6/tag 不一致；le 三轨版本 | rt/le | 已证实 | pin 复现失败、升级混乱 | 接入前先修版本；自建 CHANGELOG | 以 pin 方式消费时 |
| R4 | AI 生成巨量提交的审阅风险：lx `LoopX Agent` 8,997/17,748 | lx | 中 | 回归/隐蔽缺陷漏网 | 依赖其 canary/ratchet 前先抽样验证；关键路径自测 | 深度采用 lx 时 |
| R5 | 无实测背书：全员 benchmark 均官方自报 | 全部 | 已发生 | 选型依据偏乐观 | 执行 §6.2 实验计划（E1-E6）后再做重量级决策 | 立项拍板前 |
| R6 | NEVER STOP 循环失控：als 4 个 loop 无终止条件 | als | 中 | token 燃烧/垃圾交付 | 采纳其 loop 模型时强制补 termination；借 le 预算+kill switch | 复用 als loop 设计时 |
| R7 | Windows 支持缺口：rel UNKNOWN、lx 打折、le 曾出 #879 | rel/lx/le | 中 | 目标平台部署失败 | Windows 是目标平台时优先验证 rel（E2 实验） | Windows 环境落地时 |
| R8 | 宿主能力落差：rel 在 Codex hooks 降级为警告、Skills CLI 安装缺 hooks；als 多角色仅 Claude Code 真隔离 | rel/als | 高（跨宿主时） | 保证体系降级 | 锁定宿主清单并逐宿主验证；关键保证不依赖 hooks | 多宿主策略时 |
| R9 | 学习曲线与认知成本：lx 72 RFC；le 28 docs；版本多轨 | lx/le | 高 | 上手慢、采纳阻力 | 配套培训/上手卡；PRD 中定义最小概念集 | 团队采纳时 |
| R10 | lock-in：kit 绑 Anthropic/Claude Code；als 多角色绑 Claude Code；rt 绑两家 provider 协议 | kit/als/rt | 中 | 更换宿主/模型成本 | 抽象宿主接口（PRD 层面要求 harness-neutral） | MLoop 架构设计时 |
| R11 | 技术债：lx 双语言过渡期双文件并存；le npm 发布链曾不可安装 | lx/le | 中 | 阅读与集成混乱 | 认权威侧文件清单；npm 包接入前本地验证 | 阅读源码/装包时 |
| R12 | 迁移成本：六仓形态异构（库/产品/技能/模式），无统一接口 | 全部 | 已发生 | 组合集成摩擦大 | 三案对比（§15）后明确集成边界 | MLoop 立项时 |

### 13.2 债务与迁移/锁定成本小结

- **最低锁定**：als/le/kit（复制即用的知识资产，弃用零成本——代价是也得不到演进）。
- **中等锁定**：rt（库 API 依赖，但零依赖+协议注入使替换成本低）；rel（项目内 relai/ 副本脱插件自持，弃用留评测资产 [rel E-036]）。
- **最高锁定**：lx（概念体系+状态格式+宿主集成全面绑定；但其 local-first File/SQLite 权威与 CLI-only 模式提供退出路径 [lx E-016][lx E-033]）。

## 14. 最佳实践与可复用模块

> 按"能力→来源→复用方式→许可→集成难度→验收"登记。这是给 MLoop PRD 的直接素材。

| # | 能力 | 来源候选/版本 | API/模块 | 复用方式 | 许可 | 集成难度 | 验收标准 |
|---|---|---|---|---|---|---|---|
| M1 | agent loop 内核形态（协议注入+中立类型+预算/重试/中断） | rt a9447bb | `protocols.py` 四 Protocol、`loop.py`、`messages.py` | **代码级参考或直接引入**（零依赖） | Apache-2.0 | 低 | §6.2 E5 全过 |
| M2 | loop 五要素编程模型（program/artifact/signal/ledger/termination）+authoring rubric | als f1169e6 | `docs/skill-authoring-rules.md`（239 行）、25 个 loop 范例 | **理念+模板移植** | MIT | 低 | 新 loop 通过 rubric 自检 |
| M3 | 冻结评测+防作弊校验范式（三对照/必须失败捷径/新鲜上下文复审/trial 五态） | rel eb7e7bd | `freeze.py`、`controls.py`、`summarize.py`、`coding_checks.py` | 理念移植+检查器代码借鉴（stdlib 可拆） | Apache-2.0 | 中 | §6.2 E2 拦截率验证 |
| M4 | 统计诚实对比（Wilson CI/分层贝叶斯/"结果不清晰"协议） | kit c437962 + rel eb7e7bd | `run_eval.py:wilson`、`verdict.py`、SKILL.md §不清晰协议 | 理念+脚本借鉴 | Apache-2.0 | 低 | 任何变更对比必须出 CI 与判定 |
| M5 | 安全运维资产（denylist 门/预算降级/kill switch/注入演练/不可信输入纪律） | le df4eb56 | `gate.yaml`、`loop-budget.md`、`loop-drill.json`、`docs/safety.md` | 模板+机制移植 | MIT | 低 | 演练录制通过；denylist 生效 |
| M6 | Loop Ready 式机检评分（33 信号/阈值门/doctor top-3 行动） | le df4eb56 | `tools/loop-audit/src/auditor.ts:72-110` | 算法参考（重写为自有信号集） | MIT | 中 | 评分可复算+区分度验证（E4） |
| M7 | 确定性控制面语义（no-LLM 门/hard lease/quota/SettlementIdentity 防重） | lx 071a2eaf | `turn_driver`、`quota/effect_program.py`、`sqlite_authority_store.ts` | **语义参考**（实现过重不宜直接搬） | Apache-2.0 | 高（概念体系庞大） | 重试不重复扣费、lease 冲突 CAS 正确 |
| M8 | 自校准评审器（predicted-vs-realized 台账+有界 rubric 微调） | als f1169e6 | `loops/tournament-autoresearch/roles/Judge.md`、`calibration.tsv` | 理念移植 | MIT | 中 | hit-rate 台账可复算 |
| M9 | 耦合分析+链路覆盖门（折叠/合并决策的机械化） | kit c437962 | `skill/scripts/coupling_map.py`、`chain_coverage.py` | 脚本直接借用（零依赖） | Apache-2.0 | 低 | exit 1 门在缺口时阻断 |
| M10 | 多代理折叠方法论（Measure→Combine→Fold+五去向表+挣得上下文判据） | kit c437962 | `skill/steps/00-05.md` | 方法论移植 | Apache-2.0 | 低 | 折叠决策全部引用 eval 证据 |
| M11 | 失败故事/反模式文档工程 | le df4eb56 | `stories/`（12+ 篇）、`docs/anti-patterns.md` | 文档实践借鉴 | MIT | 低 | MLoop 文档含失败案例节 |
| M12 | 知识诚实标准（"什么没真跑过"清单/write-up 只留可复算文件） | kit c437962 | `README.md:137-160`、`CLAUDE.md` | 流程规范移植 | Apache-2.0 | 低 | 每次发布附已验证/未验证清单 |

## 15. 选型建议与三案素材 ◆

> 本节只产素材，拍板归用户/aligning-solution。场景锚点：**为全新统一 agent loop 产品（MLoop）选择实现策略**。

**分场景速查（不推荐条件显式给出）**：

| 你的场景 | 推荐 | 不推荐/条件 |
|---|---|---|
| 只要一个能跑长程任务的现成产品 | 直接用 lx（pip+宿主插件） | Windows Workbench 需求 / 不接受 Node24 / 需要企业多租户开源版（在闭源侧） |
| 要给现有 agent 建评测再改进 | rel（+容器环境） | 无容器条件 / Windows 原生（状态 ？，先跑 E2） |
| 要把自研多代理系统折叠 | kit 方法论（自担维护） | 期待升级/支持（官方死项目） |
| 要给宿主加通用迭代循环技能 | als（人工监督场景） | 无人监督自动化（NEVER STOP 风险+停更） |
| 要给仓库配长期运维 loop | le 模式库 | 无宿主 cron/skills 能力时退化 |
| 要自研产品的 loop 内核 | rt 架构蓝本（或直接引入） | 需要异步/并行工具/Gemini provider（需自研补齐） |

**三案素材**：

### 案 A：组合集成（直接采用现成组件拼装 MLoop）
- **做法**：rt 为内核 + lx 为控制面 + rel 为评测门 + le 模式库为运维 + als 技能为打法层。
- **场景**：验证期/概念验证，要求最快可用。
- **代价**：四语言形态异构（Python 库/Python+TS 产品/TS CLI/Markdown 技能）集成面大；状态模型三套（rt 内存态、lx SQLite、rel 项目文件）需桥接；四依赖的维护风险叠加（R1/R2）。
- **风险**：R1-R4、R8、R11、R12 全命中；license 合规无碍（全 pass）。
- **证据**：[rt E-008][lx E-003][rel E-009][le E-005][als E-004]。

### 案 B：核心自研+资产移植（推荐素材）
- **做法**：MLoop 自研统一内核与产品面，但**移植而非重明六项最优机制**——架构抄 rt（M1）、编程模型抄 als（M2/M8）、质量门抄 rel（M3/M4）、运维安全抄 le（M5/M6）、控制面语义抄 lx（M7）、迁移方法论抄 kit（M9/M10/M12）。
- **场景**：正式立项，目标是一个概念自洽、harness-neutral、带冻结评测门的统一产品。
- **代价**：研发投入最大；机制移植需要二次设计与测试；lx 语义（M7）集成难度高。
- **风险**：R5（先跑实验计划降低）、R10（设计期解耦）；其余六仓风险转为"理念来源"后不命中。
- **证据**：§14 M1-M12 全表。

### 案 C：完全自研（六仓仅作理念参考）
- **做法**：不引任何代码/模板，仅按 §4 四路线理解后从零设计。
- **场景**：强 IP/合规要求，或对六仓维护状态完全不信任。
- **代价**：丢失全部可复用模块（M1-M12），研发周期最长；重复踩六仓已记录的坑（六仓失败故事/反模式文档价值归零）。
- **风险**：R5 仍在（无实测基线对比）；进度风险最高。
- **证据**：§4 路线分析；le E-037（失败故事价值）。

## 16. 未解决问题与后续验证计划

| # | 开放问题 | 影响 | 验证路径 | 优先级 |
|---|---|---|---|---|
| Q1 | lx 的 canary/ratchet 体系对 AI 巨量提交的实际拦截率 | 深度采用 lx 的信心 | 抽样 20 个 `LoopX Agent` commit 人工审阅+跑其 verify_tree 测试 | 高 |
| Q2 | rel 在 Windows 原生（无容器）可用性 | Windows 落地方案 | E2 实验+native runner 契约实测 [rel E-037] | 高 |
| Q3 | rel MergeReady-Bench 论文具体分数 | 六 agent 横向基线 | 解析 docs/papers/coding-agent-evals.pdf | 中 |
| Q4 | als showcase 的真实运行 provenance | 理念有效性的证据强度 | E3 重放复算+一次真实重跑对比 | 中 |
| Q5 | rt 子代理面（v0.2.0 新增）生产成熟度（竞态/等待语义仅 6 测试） | 是否采用其子代理面 | 压测+代码评审 | 中 |
| Q6 | le 六个未深读工具包（context/swarm/sandbox/drill/metrics/action）细节 | 工具族完整评估 | 补读（约 1 fork 工作量） | 低 |
| Q7 | lx 12 宿主中 9 个次要宿主的接入深度 | harness-neutral 广度宣称 | 逐宿主 tests 抽查 | 低 |
| Q8 | kit 配套文章正文（未随仓） | 方法论原始语境 | 抓取 claude.com 文章页 | 低 |
| Q9 | als「~30 宿主」宣称的外部核实 | 兼容广度 | 按 Agent Skills 标准宿主清单逐个验证 | 低 |
| **放弃核实项** | 各候选 GitHub star/issue 响应等外部生态数据（本调研零联网口径）；kit/als 作者背景 | 生态画像完整性 | 如需可另起联网补查轮（遵守并发≤2） | — |

## 17. 最终研究结论 ◆

1. **四层互补结构成立**（§3/§4）：MLoop 若立项，六候选恰好覆盖"内核-控制面-质量门-打法资产"四层，无一处需要从零发明问题定义。
2. **评分结论**（§12，可复算）：lx 78.3 稳居第一（两预设均然）；同层 L3 内 rel 与 le 并列区间第一（重叠不可强分），als/kit 随后；rt 区间 [76.3, 89.9] 待 performance 实测收窄；kit 垫底但其**方法论价值与工程分数背离**——度量纪律（M4/M9/M10/M12）是六仓中最完整的。
3. **给 aligning-solution / PRD 的输入清单**：
   - §14 M1-M12 可复用模块表（案 B 的直接素材）；
   - §15 三案（A 组合集成 / B 核心自研+移植（推荐素材）/ C 完全自研）各自的场景/代价/风险/证据；
   - §13 R1-R12 风险登记（PRD 的非功能性需求来源）；
   - §6.2 E1-E6 实验计划（PRD 验收门素材）；
   - §8 安全机制对比（PRD 安全需求的横向基准）。
4. **停止条件**：本报告不自动触发实现；MLoop 是否立项、走哪一案，由用户拍板（下一步：dev-to-prd 产出 PRD 草案后再决策）。

## 18. 完整参考资料与证据清单 ◆

### 附录一：证据登记表（总对账）

本报告引用的全部 329 条证据**分别登记于六份候选画像文末的登记表**（每条含：ID/主张/来源路径:行号/等级 A-E/核验状态），本报告不重复誊抄，按前缀索引：

| 前缀 | 候选 | 画像文件 | 证据数 | A 级占比 | 登记表位置 |
|---|---|---|---|---|---|
| rt | agent-runtime | docs/research/profiles/agent-runtime.md | 44 | 41/44（93%） | 画像 §12 |
| lx | loopx | docs/research/profiles/loopx.md | 50 | 24/50（48%，partial 字段已标注） | 画像 §13 |
| le | loop-engineering | docs/research/profiles/loop-engineering.md | 45 | 38/45（84%） | 画像 §13 |
| rel | agent-eval-loop | docs/research/profiles/agent-eval-loop.md | 65 | 40/65（62%） | 画像 §13 |
| als | Agent-Loop-Skills | docs/research/profiles/Agent-Loop-Skills.md | 55 | 42/55（76%） | 画像 §13 |
| kit | single-agent-loop-kit | docs/research/profiles/single-agent-loop-kit.md | 70 | 47/70（67%） | 画像 §13 |

报告级补充证据（本报告直接产生）：无外部来源；git 统计口径统一为"2026-12-31 于本地各仓执行"。

### 附录二：审查登记（阶段 10 产出）

> 完整审查记录见 `report-review.md`。结论：未解决 Critical = 0；Major 1 项 + Minor 6 项全部当场修复。

| 问题 ID | 严重性 | 位置 | 影响 | 修复动作 | 状态 |
|---|---|---|---|---|---|
| M-01 | Major | §0 第 5 点 | 执行摘要缺 lx/rel 残余风险（机器账号审阅风险、容器依赖+Windows UNKNOWN） | 已补 | 🔧 已修复 |
| m-01/m-05 | Minor | §3/§5.2/§11 + lx 画像 | 183 CLI 口径（实为 182 .py+1 JSON） | 已改 6 处 | 🔧 已修复 |
| m-02 | Minor | §0/§12.3 | 舍入并存（76.25/76.3） | 统一 76.3 | 🔧 已修复 |
| m-03 | Minor | §12.4 | als vs kit 判定超公式 | 改「弱确定优势」并标注 | 🔧 已修复 |
| m-04 | Minor | §12.5 | 「反超」仅点分成立 | 加点分口径限定 | 🔧 已修复 |
| m-06 | Minor | le 画像 | L3 升级门条件被简化 | 画像已补全 | 🔧 已修复 |

### 附录三：复用清单

见 §14 M1-M12（能力/来源/接口/复用方式/许可/难度/验收七列全）——即本报告的复用清单本体，不重复。

### 参考链接

本调研**零外部网络来源**（口径见 §2），无外部 URL 需列出；候选官方仓库地址见 §3（本地 .git remote 读得 [rt E-006]，其余见各画像 §1）。

---

*报告结束。下一步：①阶段 10 独立事实核查（另派审查者视角）；②核查通过后按 dev-to-prd 产出 MLoop 产品 PRD（主体已经用户确认为"全新统一产品"）。*
