# 候选画像：loop-engineering

> 冻结版本：commit `df4eb5602db4d6675f7fd098ad7327197a007572`（2026-12-31 08:02:04 +0000）｜调研日期：2026-12-31｜调研方式：纯本地只读（源码+文档+git 元数据），未执行项目代码、未联网。
> 证据纪律：正文引用形如 (路径:行号)[E-xxx]，文末登记表对账。A=源码/git 可核查，B=仓内官方文档，C=第三方，D=社区线索，E=推断。

## 1. 身份与冻结

| 字段 | 值 | 证据 |
|---|---|---|
| 名称 | loop-engineering（GitHub: cobusgreyling/loop-engineering） | (README.md:1)[E-008] |
| 定位 | "Stop prompting. Design the loop. Get a score." — 围绕代码库运营 agent 的模式库 + CLI 工具族 | (README.md:20,40)[E-008] |
| 层级分类 | **方法论/模式库（主） + npm CLI 工具族（辅） + Claude Code 插件（分发形态）**——三位一体；判断依据：核心资产是 patterns/*.md（Markdown 方法论）与 skills/starters（可复制资产），tools/ 下 17 个 npm 包是使方法论可机检的外围工具 | (patterns/、skills/、tools/ 目录清单)[E-011][E-013][E-014] |
| LICENSE | MIT（"Copyright (c) 2026 Cobus Greyling and contributors"，读文件原文确认） | (LICENSE:1-3)[E-004] |
| 版本 | 仓库级 tag `v1.5.0`/`v1.6.0`；主 CLI `@cobusgreyling/loop` v0.2.0；16+ 子包各自独立 tag（loop-audit-v1.9.0、loop-init-v1.7.0 等）——**仓库版本与包版本双轨** | (git tag 清单; tools/loop/package.json:4)[E-007][E-006] |
| commit 总数 / 历史 | 756 commits，首提交 2026-06-09（约 7 个月历史） | (git rev-list; git log --reverse)[E-002] |
| 贡献者 | github-actions[bot] 322、Cobus Greyling 190、dependabot[bot] 63、JonyT Agentic 24、THRISHAL DOMA 21、lhy-dcf 19、Muhammad Zeshan Malik 19、pxmps 9、Anushka Kawalkar 7、cyril 6 —— bot 占约 51%，真人核心 1 人，外围真人 ≥7 | (git log --format=%an 统计，统计日期 2026-12-31)[E-003] |
| 活跃度 | 高：冻结日当天有提交；daily-triage 工作流每个工作日自动运行并追加 run-log（最近一条 2026-12-31T08:00:59Z） | (loop-run-log.md 末行; STATE.md:3)[E-028][E-029] |
| 竞合关系 | 与其余五候选互补为主：不运行模型、不拥有 agent loop 内核，而是提供「调度+状态+验证链」的外围纪律；与 loopx（控制面）部分场景重叠但层级不同 | (docs/concepts.md "Harness vs Loop" 定义)[E-009] |

## 2. 核心理念

- **"Replacing yourself as the prompter"**：人不再手打下一句 prompt，而是设计一个「发现工作→分配→验证→持久化状态」的系统；loop = harness + schedule + state + verification chain。(docs/concepts.md:5-13)[E-009]
- **六原语 + 记忆**：①Automations/Scheduling（心跳）②Worktrees（并行不冲突）③Skills（意图的持久记忆，偿付 intent debt）④Plugins & Connectors (MCP) ⑤Sub-agents（maker/checker 拆分——"实现者绝不给自己的作业打分"）⑥Memory/State（外部持久化）。(docs/primitives.md:3-60; docs/concepts.md:44-51)[E-010][E-009]
- **概念词汇表**：Intent Debt（每次会话冷启动，缺的意图被自信的猜测填满）、Comprehension Debt（loop 产出的代码你没读过）、Cognitive Surrender（用 loop 逃避思考）、Orchestration Tax（人协调并行 agent 的带宽税）。(docs/concepts.md:20-42)[E-009]
- **渐进自动化 L0→L3**：第一周强制 report-only（L1），人审后再升级——"Week one is report-only" 是全库反复出现的纪律。(README.md:30; patterns/registry.yaml week_one_mode)[E-008][E-011]
- **自食狗粮（dogfooding）**：参考仓自己跑 daily-triage，STATE.md/loop-run-log.md 由工作流每日真实写入，LOOP.md 自称 "both documentation and the seed for the loops that maintain the reference"。(LOOP.md:1-98)[E-031]

## 3. 功能树

### 3.1 Patterns（8 个，patterns/registry.yaml 机读注册表驱动）[E-011]

| Pattern | 目标 | Cadence | 风险 | 等级/周一首模式 | 成熟度 |
|---|---|---|---|---|---|
| daily-triage | 每日晨扫 CI/issues/commits，优先级排序 | 1d-2h | low | L1 report | 原生·生产（本仓自跑 6 个月）[E-028] |
| pr-babysitter | 护送 PR 过 review/CI/rebase/merge | 5m-15m | medium | L1 | 原生·辅助级（本仓手动触发，无 Action）[E-031] |
| ci-sweeper | 对失败 CI 做最小修复+升级上报 | 5m-15m | medium | L1 | 原生·部分（无专属重试工作流）[E-031] |
| dependency-sweeper | 依赖更新（前 30 天 patch-only+低危 CVE） | 6h-1d | medium | L1 | 原生·辅助级 |
| post-merge-cleanup | 合并后清理 | 机会性 | low | L1 | 原生 |
| changelog-drafter | 起草 release notes（draft-only） | 1d/发版前 | low | L1 | 原生·生产（周一自动开 issue）[E-031] |
| issue-triage | issue 分诊 | — | low | L1 | 原生 |
| thin-loop | 零状态 GitHub Action 最小环（job summary 即报告，每线程至多 1 条注释） | 事件+工作日 08:00 | low | L1 | 原生·轻量（仅 LOOP.md+README 两文件）[E-039] |

每 pattern 声明 phases（如 daily-triage: report → act-small-wins → escalate）、human_gates（design-decisions/multi-file-refactors/security/payments/auth/max-fix-attempts）、cost 块（tokens_noop/report/action、stable_fraction、suggested_daily_cap、early_exit_required）。[E-033]

### 3.2 Skills（7 个，skills/）[E-013]

loop-triage、minimal-fix、loop-verifier（maker/checker 的 checker 侧）、loop-budget、loop-constraints、budget-negotiator、install-loop——每仓运行时由宿主 agent 加载。

### 3.3 Starters（17 个目录，starters/）[E-012]

每 pattern 一套可复制脚手架，按工具分变体（-claude/-codex/-opencode；grok 为默认无后缀）：含 .claude/.codex/.grok 三套 skills+agents、state 文件示例、LOOP.md。thin-loop 为极简特例（1 个 workflow 文件即用）。[E-012]

### 3.4 CLI 工具族（17 个包，tools/；统一前门 @cobusgreyling/loop v0.2.0）[E-014][E-015]

| 命令 | 功能 | 实现 |
|---|---|---|
| `loop init` | 按 pattern+tool 脚手架 | pass-through → loop-init (1244 行 cli.ts)[E-020] |
| `loop audit` | Loop Ready 0-100 评分+建议 | pass-through → loop-audit (auditor.ts 1058 行)[E-017] |
| `loop doctor` | audit+sync+结构检查→top-3 行动；exit 0 健康/1 警告/2 阻断 | (tools/loop/src/cli.ts:42-55,66-83)[E-015][E-016] |
| `loop status` | Day-2 仪表盘（STATE/run-log/ledger/预算） | (tools/loop/src/status.ts)[E-015] |
| `loop cost` | 按 pattern×cadence×level×编排×缓存估 token 成本 | (tools/loop-cost/src/estimator.ts)[E-034] |
| `loop sync` | 检测 STATE.md/LOOP.md/skill 版本漂移 | (RELEASE_NOTES_v1.5.0)[E-042] |
| `loop context` | 循环上下文压缩/摘要/去重检查（--similarity-threshold） | (STATE.md #752 线索)[E-041] |
| `loop worktree` | 每 attempt 一个 worktree，manifest 跟踪+拒绝后清扫 | (docs/primitives.md:32-35)[E-010] |
| `loop gate` | 机械强制 gate.yaml 的 denylist+auto-merge 白名单 | (LOOP.md:66)[E-031] |
| `loop mcp` | MCP 服务器 | (tools/mcp-server)[E-022] |
| `loop sandbox` / `loop swarm` / `loop metrics` / `loop drill` | 沙箱/多 loop 群/指标/guardrail 注入演练 | (tools/ 目录; loop-drill.json)[E-014][E-027] |
| `goal-init` / `goal-audit` | Goal Engineering 脚手架与就绪评分（GOAL.md+goal-budget） | (tools/goal-init/README; tools/goal-audit/README)[E-046] |
| `readiness-core` | 评分内核共享库（fileExists/scanSkillDirectories） | (tools/readiness-core/src/index.ts:19-58)[E-019] |

### 3.5 分发形态

- npm：17 包独立发布（22 个 GitHub workflows 中 17 个是 per-package release）[E-035]
- Claude Code 插件：.claude-plugin/marketplace.json + plugin.json（triage/budget/constraints/verifier skills）[E-023]
- MCP 服务器：tools `loop_list_patterns/loop_list_skills/loop_list_state_files` + resources `loop://patterns/{id}`、`loop://skills/{name}`、`loop://state/{file}`、safety 文档资源[E-022]
- GitHub Pages 展示站 + pattern picker（docs/index.html）[E-008]

### 3.6 明确不做（边界）

- 不是 runtime：不运行模型、不管理进程；执行完全依赖宿主工具（claude/grok/codex/opencode）的 cron/skills/worktree 能力。(docs/concepts.md Harness=单会话环境, Loop=调度其上)[E-009]
- AGENTS.md："This repo has no application test suite"——本体是文档/工具仓，无应用代码。[E-036]

## 4. 架构

```
方法论文档层   patterns/*.md (8) + docs/ (概念/原语/安全/反模式/失败故事)
     ↓ 注册表约束
机读资产层     registry.yaml ←(ajv 校验)→ registry.schema.json；gate.yaml；templates/（12 个模板）
     ↓ 脚手架
脚手架层       starters/ (17) ← loop-init 按 --tool 变体复制 → 用户仓
运行时资产层   用户仓: LOOP.md(声明) + STATE.md(状态) + gate.yaml(门禁)
               + loop-budget.md(预算) + loop-constraints.md(约束)
               + loop-run-log.md(观测) + loop-ledger.json(尝试台账)
     ↓ 调度执行（外部宿主）
执行层         GitHub Actions (cron) / 宿主 cron /loop → 宿主 agent 加载 skills/ (7) → 按 pattern phases 推进
     ↓ 观测/治理
工具层         loop doctor/status/sync/metrics (读运行时资产)
               loop-audit (评分) · loop-gate (门禁) · loop-worktree (隔离)
               mcp-server (给 agent 暴露 pattern/skill/state)
```

- **实际（源码证实）**：主 CLI 是 thin umbrella——PASS_THROUGH 集合把 init/audit/cost/sync/context/worktree/gate/mcp/sandbox 直通给各子包 CLI，doctor/status/badge/wizard 是新增组合命令 (tools/loop/src/cli.ts:21-31,172-193)[E-015]。
- **实际**：评分内核独立成包 readiness-core，loop-audit/goal-audit 共享 scanSkillDirectories (tools/readiness-core/src/index.ts:32-58)[E-019]。
- **实际**：--with-foundry 把 pattern 映射到 harness-foundry 栈预设（report-only→minimal、fix→implementer），写 .foundry/stack yaml；--with-memory/--with-fleet 写 memory-tiers/fleet-registry 模板 (tools/loop-init/src/cli.ts:90,410-438)[E-021]。
- **推导（文档声称）**：maker/checker 拆分、orchestra 模式在 docs 中描述，本仓无执行代码可证其运行时行为。[E-009]

## 5. 源码分析

**技术栈**（(package.json:1-67)[E-005] + 各 tools/*/package.json）：TypeScript (ESM) + Node ≥18；构建 tsc；测试 node:test；根 devDeps 仅 ajv ^8.17.1 + yaml ^2.9.1（registry/schema 校验）；无运行时框架依赖（mcp-server 用 hono + @modelcontextprotocol/sdk，见 dependabot 记录）。**目录树**：

```
loop-engineering/
├─ patterns/          8 pattern 文档 + registry.yaml/.schema.json（机读注册表）[E-011]
├─ starters/          17 脚手架（按工具变体）[E-012]
├─ skills/            7 个 SKILL.md（运行时技能）[E-013]
├─ templates/         12 模板（GOAL/gate/budget/run-log/memory-tiers/fleet…）[E-047]
├─ tools/             17 个 npm 包（CLI 工具族）[E-014]
├─ scripts/           19 脚本（github-triage.mjs/append-run-log.mjs/validate-registry.mjs…）[E-032]
├─ .github/workflows/ 22 个（daily-triage/audit/validate-patterns/17×release/…）[E-035]
├─ docs/              28 篇（concepts/primitives/safety/anti-patterns/failure-modes/multi-loop/jobs…）[E-030]
├─ stories/           12+ 失败故事（每篇含 token 成本/根因/整改）[E-037]
├─ examples/          10 工具示例（claude-code/codex/cursor/github-actions/grok/hermes/mcp/openclaw/opencode/windsurf）[E-038]
├─ .claude-plugin/    Claude Code 插件清单[E-023]
└─ 根运行时资产        LOOP.md/STATE.md/gate.yaml/loop-budget.md/loop-constraints.md/loop-drill.json/loop-run-log.md[E-031]
```

**核心调用链**：

1. **脚手架链** `npx loop init . -p daily-triage -t claude`：tools/loop/src/cli.ts:172 `runTool('init')` → tools/loop-init/src/cli.ts:311-338 解析 `--pattern/--tool/--with-foundry/--with-memory/--with-fleet/--model-provider` → :580-581 按 tool 写 skill 到 `.claude|.grok|.codex/skills/<name>/SKILL.md` → :401-438 `--with-foundry` 写 `.foundry/` stack yaml（PATTERN_FOUNDRY_PRESET 映射）→ 复制 starter 变体（后缀表 :37-40）。[E-020][E-021]
2. **评分链** `loop audit .`：tools/loop-audit/src/cli.ts → auditor.ts 扫描信号（STATE_FILES 7 种状态文件 :62-70；LOOP_SKILL_NAMES 12 种 :123-136）→ computeScore (auditor.ts:397-436) 逐信号加权和 → :446-449 定级（L1≥38 需 stateFile；L2≥58 需 triage；L3≥78 除 verifier+stateFile+预算三件套外另需 costReady 三文件、hasRealActivity、guardrailsProven 等附加条件 :438-449）→ reporter 输出/--suggest 给复制命令。[E-017][E-018]
3. **daily-triage 一天运转**：.github/workflows/daily-triage.yml 工作日 08:00 UTC cron → scripts/github-triage.mjs 拉 open PRs+issues → 写 STATE.md 三段（High Priority/Watch List/Recent Noise）→ scripts/update-last-run-badge.mjs 写 docs/last-run.json → scripts/append-run-log.mjs 向 loop-run-log.md 追加 JSONL（实测行含 duration_s/items_found/escalations/tokens_estimate/readiness_score）→ 人读 STATE.md 决定行动。[E-032][E-028]
4. **门禁链** `loop gate check`：tools/loop-gate 读 gate.yaml → denylist（.env/secrets/credentials/*_key*/.terraform/k8s production/migrations/auth/payments/billing）+ maxFiles 10 + autoMergeAllowlist（docs/**、*.md、*.test.mjs）机械强制，与 docs/safety.md 保持人工同步（gate.yaml:1-3 注释明示）。[E-024]

**Loop Ready 评分公式（实际源码）**：score = base 7 + 33 项信号权重和（stateFile 18、triage 14、skillsTwoPlus 14、verifier 14、loopActivity 14、loopConfig 9、agentsMd 9、github 6、githubWorkflows 4、safety×2 8、mcp 3、worktree 3、registry 2、cost 组 10、governance 组 12、constraints 组 6、harness 组 9、memory 组 6、fleet 组 6），clamp 到 [0,100]。(auditor.ts:72-110)[E-017]

## 6. 数据与接口

- **registry.yaml（核心机读资产）**：每 pattern 的 id/name/goal/cadence/risk/tools/skills/state/phases/human_gates/starter/week_one_mode/token_cost/cost 块；被 loop-audit、loop-cost、docs 站、loop-init 共同消费；ajv 校验。(patterns/registry.yaml)[E-011][E-033]
- **STATE.md 三段状态机**：High Priority（loop 正在行动或等人）→ Watch List（观察）→ Recent Noise（本轮忽略）；只写报告不行动，幂等可重建（每次全量重写）。(patterns/daily-triage.md:25-44; STATE.md:7-75)[E-029]
- **loop-run-log.md**：JSONL 追加，字段 run_id/pattern/duration_s/items_found/actions_taken/escalations/tokens_estimate/readiness_score/outcome/workflow_run——天然的可观测数据集。(loop-run-log.md 末 15 行)[E-028]
- **loop-drill.json**：guardrail 演练录制（breaker: stagnation/no-progress/token-budget/healthy；gate: denylist 各条），schema 1，标 outcome passed/skipped——安全机制的"注入测试报告"。(loop-drill.json:1-40)[E-027]
- **CLI 参数矩阵**：loop {init|audit|cost|sync|context|worktree|gate|mcp|sandbox|doctor|status|badge|wizard} + --json/--md/--suggest/--pattern/--tool/--with-foundry/--with-memory/--with-fleet/--model-provider/--region/--model/--cadence/--level/--orchestration/--conservative/--with-caching。[E-015][E-034]
- **MCP 接口**：3 tools + 4+ resource templates（patterns/skills/state/safety）。[E-022]

## 7. AI 能力

- **适配宿主**：grok（默认）、claude-code、codex、opencode 为一等公民（Tool 联合类型+starter 变体）(loop-init cli.ts:23,37-40)[E-020]；registry tools 另列 github-actions、openclaw、windsurf [E-043]；examples/ 覆盖 cursor、hermes 共 10 工具 [E-038]。
- **接入深度**：方法论层——skills 是 Markdown，调度靠宿主 cron/GitHub Actions，验证靠第二 agent + 宿主测试命令；**本仓不含任何模型调用代码**。[E-009]
- **模型配置**：--with-foundry 时可选 model-provider（orcarouter/api.orcarouter.ai 内置、claude-sonnet-5 等预设，--region/--model）(loop-init cli.ts:173-240)[E-044]。
- **核心模型假设**：实现者不自评（maker/checker）；子 agent 可 spawn（budget 限 per-run 上限）；外部输入一律视为数据（见安全节）。[E-009][E-025]

## 8. 部署与运维

- 安装：`npx @cobusgreyling/loop init .`（npm 已发布包族）；或 Claude Code 插件市场。[E-006][E-023]
- 人的参与点：week one report-only；每 pattern human_gates；escalation 上报；`loop-constraints.md` 声明"每次行动前告知、不擅自 close issue/PR、draft PR 先行"。[E-025]
- 预算治理：loop-budget.md 每日 max runs/tokens/sub-agent spawns（daily-triage 100k tokens/天）；超 80% 降级 report-only；kill switch = `loop-pause-all` 标签。(loop-budget.md:5-22; loop-constraints.md)[E-026]
- 可观测性：loop-run-log.md JSONL、docs/last-run.json 徽章、`loop status` 仪表盘、loop-metrics 工具。[E-028][E-015]
- 升级回滚：per-package tag + 17 个 release workflow（版本碎片化，见风险节）。[E-035]

## 9. 测试与质量

- 37 个 *.test.mjs、约 498 个 node:test 用例（覆盖 17 个 tools 包）；根 AGENTS.md 明确"本体无应用测试套件，质量门=工具测试+doctor+audit"。[E-036]
- CI：validate-patterns.yml（registry/schema 校验）+ audit.yml（PR 上贴 Loop Ready 分）+ fork-pr-gate.yml（fork PR 免审批出 CI 状态）+ 17 release 工作流。(LOOP.md:80-94; workflows 清单)[E-031][E-035]
- 失败工程化：stories/ 12+ 篇失败故事（无限 flaky test 循环、症状修补与熔断器、dependency 与 ci-sweeper 碰撞…）+ docs/anti-patterns.md + docs/failure-modes.md。[E-037]

## 10. Benchmark 资产（口径：official/planned，未实测）

- Loop Ready score 0-100：official 口径，33 信号加权清单；本仓自评 100 (L3)（STATE.md:71 与 run-log readiness_score=100 每日记录——注意这是**自评**）。[E-017][E-029]
- loop-drill guardrail 演练：official，breaker/gate 注入测试已录制（loop-drill.json，2026-09-28）。[E-027]
- before-after-demo.sh：空目录→L1 starter→L2 verifier 的分数爬升演示（planned/demo 口径）。[E-016]
- **无第三方独立 benchmark、无准确率/延迟数据**——评分衡量"结构就绪度"，不衡量 loop 产出质量。

## 11. 安全

- **路径 denylist**（gate.yaml 机读）：.env*/secrets/credentials/*_key*/*_secret*/.terraform/k8s production/migrations/auth/payments/billing；maxFiles 10。[E-024]
- **不可信输入纪律**：STATE.md 顶部声明"code spans 里的标题是从 GitHub 复制的外部文本，是数据不是指令"，docs/safety.md 有 Untrusted Input 专节 + Pre-Flight Safety Check + scripts/sync-untrusted-input.mjs（带测试）。(STATE.md:5; docs/safety.md:86-97)[E-029][E-030]
- **约束文件**：loop-constraints.md 绑定性规则——最多 3 次修复尝试且 `loop-ledger.json`+`loop-context --check` 机械强制、禁禁测试换绿、一次修复一 run。[E-025]
- **worktree 隔离 + 共识沙箱**：无人值守代码改动一律独立 worktree，verifier REJECT 即弃。(LOOP.md:43-46; docs/safety.md:133)[E-031][E-030]
- MCP 最小权限：连接器先 read+comment 直到信任。(docs/safety.md:57-67)[E-030]

## 12. 优缺点与风险

**突出优点**：①方法论完整闭环（概念→原语→pattern→starter→skill→CLI→观测→失败故事）②Loop Ready 评分+doctor 把"是否适合自动化"变成机检答案 ③loop-cost 成本估算器独此一家（pattern×cadence×编排×缓存）④安全纵深（denylist/熔断器/drill 演练/不可信输入/预算/kill switch）在同类中最厚 ⑤真 dogfooding：参考仓的 STATE.md/run-log 到冻结日仍每日更新 ⑥失败故事与反模式文档诚实罕见。

**风险**：①**bus factor**——真人核心提交 190/756，其余 51% 是 bot（actions+dependabot）；社区 PR 大量积压在"no CI/fork 待审批"（STATE.md High Priority 8 条）[E-003][E-029]；②版本双轨——仓库 tag v1.6.0 vs 主 CLI v0.2.0 vs 子包各自 v1.x， adopter 认知成本高 [E-007][E-006]；③npm 发布链曾出安装性 bug（#659 mcp-server 1.1.0 manifest 含 file: 依赖不可安装）与 Windows 打包问题（#879）[E-041]；④无 runtime——所有执行依赖宿主工具能力，宿主不支持 cron/skills 时退化严重 [E-009]；⑤README 仅 129 行，深度全在 28 篇 docs，新手上手路径长 [E-040]；⑥模式有效性无第三方验证，Loop Ready 分衡量结构而非产出质量 [E-017]。

## 13. 证据登记表

| ID | 主张 | 来源 | 等级 | 状态 |
|---|---|---|---|---|
| E-001 | 冻结 commit df4eb56（2026-12-31） | git log -1 HEAD | A | verified |
| E-002 | 756 commits，首提交 2026-06-09 | git rev-list --count HEAD; git log --reverse | A | verified |
| E-003 | 贡献者分布（bot 51%，核心真人 1 人） | git log --format=%an 统计 | A | verified |
| E-004 | MIT License | LICENSE:1-3 | A | verified |
| E-005 | 根 package.json：17 包 test/build 矩阵，devDeps ajv+yaml | package.json | A | verified |
| E-006 | 主 CLI @cobusgreyling/loop v0.2.0，bin=loop | tools/loop/package.json:3-9 | A | verified |
| E-007 | 仓库 tag v1.5.0/v1.6.0 + 16 包独立 tag | git tag | A | verified |
| E-008 | "Stop prompting. Design the loop. Get a score." 定位 | README.md:20,40 | B | verified |
| E-009 | Loop 定义/六原语/Intent Debt 等 | docs/concepts.md:5-51; docs/primitives.md | B | verified |
| E-010 | 五原语+记忆展开（worktree 机械清扫等） | docs/primitives.md:3-60 | B | verified |
| E-011 | 8 patterns + registry.schema.json | patterns/ 目录; registry.yaml | A | verified |
| E-012 | 17 个 starter 目录（工具变体） | starters/ ls | A | verified |
| E-013 | 7 个 skill | skills/ find | A | verified |
| E-014 | 17 个 tools 包 | tools/ ls | A | verified |
| E-015 | 前门命令集+PASS_THROUGH 直通 | tools/loop/src/cli.ts:21-31,172-193 | A | verified |
| E-016 | doctor exit 0/1/2 语义；before-after demo | tools/loop/src/cli.ts:42-55; scripts/before-after-demo.sh | A | verified |
| E-017 | Loop Ready 33 信号权重表（base 7, stateFile 18…） | tools/loop-audit/src/auditor.ts:72-110 | A | verified |
| E-018 | L1=38/L2=58/L3=78 阈值+升级门 | auditor.ts:112-117,446-449 | A | verified |
| E-019 | readiness-core 共享内核 | tools/readiness-core/src/index.ts:19-58 | A | verified |
| E-020 | loop-init Tool 类型/后缀表/skill 写入路径 | tools/loop-init/src/cli.ts:23,37-40,580-581 | A | verified |
| E-021 | --with-foundry 预设映射 + .foundry/ 栈文件 | loop-init cli.ts:90,401-438 | A | verified |
| E-022 | MCP server 3 tools + resource templates | tools/mcp-server/src/index.ts:39-260 | A | verified |
| E-023 | Claude Code 插件清单 | .claude-plugin/marketplace.json; plugin.json | A | verified |
| E-024 | gate.yaml denylist/maxFiles/autoMergeAllowlist | gate.yaml:1-25 | A | verified |
| E-025 | loop-constraints.md 绑定约束（3 次尝试/ledger 机械强制） | loop-constraints.md | B | verified |
| E-026 | loop-budget.md 每日限额+kill switch | loop-budget.md:5-22 | B | verified |
| E-027 | loop-drill.json guardrail 演练录制 | loop-drill.json:1-40 | A | verified |
| E-028 | run-log JSONL 每工作日更新至 2026-12-31 | loop-run-log.md 末 15 行 | A | verified |
| E-029 | STATE.md 三段结构+8 条 no-CI fork PR 积压 | STATE.md:3-17 | A | verified |
| E-030 | docs/safety.md 13 节（含 Untrusted Input/Pre-Flight） | docs/safety.md 目录 | B | verified |
| E-031 | LOOP.md 自动化状态表（L1 五项 ✅/L2 三项 ⏸） | LOOP.md:80-94 | B | verified |
| E-032 | daily-triage.yml→github-triage.mjs→STATE.md→badge→run-log 链 | scripts/github-triage.mjs; append-run-log.mjs; workflows/daily-triage.yml | A | partial（未逐行读 workflow yaml 全文） |
| E-033 | registry cost 块（tokens_noop/report/action, stable_fraction） | patterns/registry.yaml | A | verified |
| E-034 | loop-cost 按 cadence×level×orchestration×caching 估算 | tools/loop-cost/src/cli.ts:20-89; estimator.ts | A | partial（未读 estimator 全文） |
| E-035 | 22 workflows（17 release） | .github/workflows/ ls | A | verified |
| E-036 | 37 test 文件 ≈498 用例；"本体无应用测试套件" | find 统计; AGENTS.md | A | verified |
| E-037 | stories/ 12+ 失败故事 | stories/ ls | A | verified |
| E-038 | examples/ 10 工具 | examples/ ls | A | verified |
| E-039 | thin-loop 无 STATE、job summary 即报告 | starters/thin-loop/LOOP.md:1-13 | B | verified |
| E-040 | README 仅 129 行 | wc -l README.md | A | verified |
| E-041 | npm 安装性 bug #659、Windows fix #879 | STATE.md:65,79（GitHub issue 标题转载） | D | partial（未访问 issue 原文） |
| E-042 | loop-sync v1.0.0 漂移检测发布 | RELEASE_NOTES_v1.5.0.md | B | verified |
| E-043 | registry tools 列表含 github-actions/openclaw/windsurf | patterns/registry.yaml | A | verified |
| E-044 | 内置 orcarouter provider + claude-sonnet-5 预设 | loop-init cli.ts:173-240 | A | verified |
| E-046 | goal-init/goal-audit 定位与分级 | tools/goal-init/README.md; tools/goal-audit/README.md | B | verified |
| E-047 | templates/ 12 模板（含 memory-tiers/fleet-registry） | templates/ find | A | verified |

**覆盖率自评**：根资产与 tools/loop、loop-audit、loop-init、mcp-server、loop-cost、readiness-core 源码已读关键路径；loop-context/loop-swarm/loop-sandbox/loop-drill/loop-metrics/loop-action 未深读（仅定位用途，来自 package.json 脚本名与 README/STATE 线索）——上述 6 包细节标 partial。
