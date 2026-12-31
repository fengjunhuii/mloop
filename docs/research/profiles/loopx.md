# 候选画像：LoopX（loopx）

> 深度对比调研 · 候选画像 · 统计日期 2026-12-31 · 版本冻结 commit `071a2eaf77a93a4c95e56439a518995de8d8803e`（2026-12-31 17:28:51 +0800）[E-005]
> 本文档所有结论均来自实际读取的文件；标 partial 的字段为抽样读取，覆盖不全。

## 1. 身份与冻结

| 字段 | 值 | 证据 |
|---|---|---|
| 名称 | LoopX（PyPI 包名 `loopx`，v2.4.10）[E-003] | pyproject.toml:6-7 |
| 定位 | local-first、runtime-neutral 的长程 agent 控制面（control plane）+ 个人 agent 团队工作区 [E-001] | AGENTS.md「What LoopX Does」 |
| 层级分类 | **产品/平台级**（CLI 工具 + 本地服务 + 桌面 Workbench + 状态内核），非单库非纯框架 | pyproject scripts、apps/ 结构 [E-042][E-030] |
| 仓库 | https://github.com/loopx-project/loopx | pyproject.toml:55 |
| License | **Apache-2.0**（主）+ NOTICE；≤v0.4.7 历史版本为 MIT（LICENSE-MIT 保留）；apps/workbench 为独立 MIT [E-011] | LICENSE、LICENSE-MIT、NOTICE 头部 |
| 创作者 | huangruiteng（NOTICE 署名），LoopX community 共同贡献 [E-012] | NOTICE:1-8 |
| Python 要求 | ≥3.11（3.11/3.12/3.13 分类器）[E-003] | pyproject.toml:10 |
| Node 要求 | **≥24.21.0**（TS 控制面与 OAR runtime 硬性要求，pip 不能代装 Node）[E-004] | pyproject.toml:47-49、package.json engines |
| 冻结 commit | 071a2eaf77（main HEAD，PR #13206 merge）[E-005] | git log -1 |
| 版本演进 | v1.0.0（2026-09-06）→ v2.0.0（2026-10-20）→ v2.4.10（2026-12-31，docs/product/releases/ 有 v2.0.0…v2.4.10 全套发布说明）[E-009] | README News、git tag v2.3.0…v2.4.10 |
| git 活跃度 | **总 26,492 commits（2026-05-31 首提交起）；近 3 个月（2026-10-01 起）17,748 commits、106 位贡献者**；最大作者 `LoopX Agent`（机器账号）8,997 commits，huangruiteng 3,191 [E-006][E-007][E-008] | git log 统计（统计日期 2026-12-31） |
| 竞合关系 | 与 Codex/Claude Code/DSH 等 harness 是**互补**（控其上）；与 agent 管理类产品（如 dev 管理面板）竞争；商业化面与自家 `loopx-project/loopx-cloud`（闭源侧）构成 open-core [E-029] | README scale 表、docs/project/licensing.md 引用 |

## 2. 核心理念

1. **Harness-neutral 控制面**：模型与工具由宿主（Codex、Claude Code、DSH、Gemini 等）提供，LoopX 只持有跨会话持久的目标/决策/所有权/证据状态，目标是在同等预算下取得更好的可验证成果，或以更低总成本与人工介入交付同等验收成果 [E-001]。
2. **确定性门而非 LLM 判断**：控制面本身 no-LLM；例如 Claude Code 侧明确弃用宿主原生 `/goal`（它从 transcript 判断完成），改用 LoopX MCP `should_run` 作为确定性 per-tick 门 [E-027]。
3. **六层持久控制面 + effect interpreter 视角**：Registry / Goal state / Run log / Run history / Status-attention queue / Compute quota 六层；一次循环迭代被解释为 `model → effect request → harness interprets → observation → model`，读模型=A、投影=F[B]、决策=A⇒F[QuotaDecision] [E-002][E-013]。
4. **运行时四职责模型**：Agent（单次有界执行）/ Provider（外部调用与读回）/ Capability(对外结果契约+校验+typed transition 提案)/ LoopX Kernel（goal、todo、claim、gate、monitor、quota、writeback、recovery、调度）；观察≠转移，provider 回执经 capability 校验、Kernel 提交后才算进度 [E-014]。
5. **Always-on 五原语映射**（对标 Anthropic《Building always-on agents》）：Event Inbox→Goal/Todo/Hard Lease 队列+Lark/GitHub 监听；Timers→Guarded Heartbeat+presets（daily-triage、changelog-draft、pr-watch）；Memory→Decision Context+Progressive/Delta context delivery+Reward Memory；Permissions→owner/safety/publication/private-data 四类门+隔离 worktree；Outbox→Workspace 与 Lark 的 Goal/Decision/Evidence 视图 [E-015]。
6. **Lifetime Goal 不变量**：目标可存活多年、跨线程/执行器/阶段，但每一 turn 仍须经过 authority、boundary、quota、validation、writeback 才算进展——"连续性而不宣称开放自主" [E-016]。
7. **对等协作无持久 leader**：注册 agent 均为 peer；权威来自显式 claim、task lease（task_lease_v0：owner/TTL/write scope/idempotency/conflict/transfer/release）、goal/write 边界与 typed continuation [E-046][E-047]。
8. **TS-first 单一权威**（进行中）：TS 拥有 domain-neutral 控制面/编排/投影逻辑的唯一所有权，禁止平行 Python/TS 决策 owner 与长期双语 Strangler-Fig 回退；稳定 domain provider 与传输适配器可留 Python [E-028]。
9. **Local-first + open-core**：本地 SQLite/File 权威零外部基础设施；企业面（PostgreSQL authority、分布式协调、RBAC/SSO/多租户治理）在闭源 `loopx-cloud` [E-029]。

## 3. 功能树（1-3 级）

成熟度标记：原生=随 pip 包交付；实验=文档明确标 experimental/default-off；外部=依赖外部服务；UNKNOWN=未核实。证据号见文末登记表。

### 3.1 控制面内核（稳定中心）
| 功能 | 状态 | 证据 |
|---|---|---|
| Goal 生命周期（注册/激活/修订提案/closeout/archive） | 原生·稳定 | cli_commands/goal_*.py 6+ 模块 [E-018] |
| 类型化 Todo（claim/lease/gate/monitor/writeback） | 原生·稳定 | control_plane/todos/、work_items/ [E-032] |
| 计算 quota（per-goal 策略、spend、交互契约、should-run 决策） | 原生·稳定 | control_plane/quota/ 39+ 文件 [E-032] |
| Guarded Heartbeat（定时唤醒、预算、自动化 prompt 两层） | 原生·稳定 | control_plane/heartbeat/ 14 文件、docs/heartbeat-automation-prompt.md [E-032] |
| Turn driver（路由枚举 LoopXTurnRoute、结算 TurnResultKind、journal、恢复） | 原生·稳定 | control_plane/turn_driver/ 76 文件 [E-032] |
| 硬 lease（task_lease_v0：TTL/幂等/CAS 冲突/转移/释放） | 原生（新 Goal 默认 hard_lease） | goal_storage.py:29-33 [E-030] |
| VerifyTree（quota 结算与回执的验证树） | 原生 | control_plane/verify_tree/、rfcs/verify-tree-v0.md [E-020] |
| 状态备份/迁移/恢复（state_backup、state_migration、state_recovery_*） | 原生 | loopx/ 根模块清单 [E-032] |

### 3.2 宿主接入（host integrations）
| 宿主 | 状态 | 证据 |
|---|---|---|
| Codex CLI / Codex App（rollout 游标、checkpoint、hooks） | 原生·最深 | hosts/codex_*.py 8 文件、turn_driver/codex_*.py 13 文件 [E-017][E-032] |
| Claude Code（native /loop 作 runtime + MCP should_run/claim_task/complete_task 作确定性门，opt-in 安装，--harden 可选 PreToolUse 门） | 原生·opt-in | hosts/claude_goal_mode/ [E-027] |
| DeepSeek Harness（DSH plugin + dsh_goal_mode + 可选 extra `deepseek-harness-sdk==0.1.5rc1`） | 原生 | hosts/dsh/、packages/dsh-loopx-plugin/、pyproject extras [E-017][E-003] |
| turn driver 支持集 | codex-cli / codex-app-server / claude-code / dsh / oar / generic-cli | driver.py:41-42 SUPPORTED_HOSTS [E-016] |
| AGY（agy_goal_mode）、Kunluncode、ZCode、Kiro CLI、OpenCode、OpenCode2、pi、Trae（capabilities）、Antigravity | 原生（多数 optional/experimental，覆盖度 UNKNOWN/partial） | hosts/ 目录 + tests/test_antigravity_*.py、test_agy_* 等 [E-017] |
| OAR runtime（@botiverse/oar 0.145.0，npm 依赖，session SQLite store） | 原生 | package.json dependencies、control_plane/oar/session_sqlite_store.ts [E-041][E-015] |
| MCP server 面（lifecycle 读、todo/gate/lease 写、紧凑状态投影；host-integration-surface-v0 协议） | 原生 | docs/reference/protocols/、collaboration_mcp.py [E-002] |

### 3.3 产品面
| 功能 | 状态 | 证据 |
|---|---|---|
| CLI（182 个命令 .py 模块 + 1 个契约 JSON，`ls cli_commands/` 计 183 项；`loopx` 入口 + loopx-kunluncode/lark-provider/openviking-* 4 个辅助入口） | 原生·稳定 | cli_commands/、pyproject [project.scripts] [E-018][E-042] |
| Workbench（浏览器工作区：对话/任务/审批，daemon+web+ext-board/ext-loopx/ext-memory/ext-voice，node-pty，playwright e2e） | **实验**（README 明示 rough edges） | apps/workbench/（package.json、README）[E-030] |
| Desktop 壳（Tauri 复用 React dashboard 与 HTTP 服务；macOS .dmg/.app 签名更新；Windows .msi/NSIS 预览、无 Authenticode、SmartScreen 提示、stable/MSI 无回滚修复） | **实验/预览** | apps/desktop/loopx-control-plane/README.md [E-031][E-039] |
| Personal Agent Workspace（goals/attention/对话/任务/文件/排程/恢复的多项目工作区，`loopx dashboard` 已废弃指向 workbench） | 原生 | README:235-291 [E-009] |
| Lark（飞书）扩展：Goal/Decision/Evidence 视图、Manager 群对话（消息可见性与 Turn 权威分离）、operator-inbox urgency 读模型 | 原生·扩展 | extensions.lark、docs/reference/protocols/lark-manager-context-authority-v0.md [E-002] |
| OpenViking 扩展（semantic preference、periodic report、history export） | 原生·扩展 | pyproject scripts、extensions/ [E-042] |
| GitHub 集成（PR review/merge/readiness、Issue-Fix 审批、listener） | 原生 | skills/loopx-pr-*、capabilities/pr_review_queue/ [E-034] |

### 3.4 能力包（capabilities/，43 个目录）
agent_turn_recall、anti_entropy、benchmark_catalog、benchmark_toolkit、change_quality、connector_registry、content_ops、context_providers、context_strategy、decision_context、deep_research、explore、external_research、goal_closeout、goal_inspection、integration_branch、issue_fix、machine_configuration、manager_context、manager_runtime、material_lifecycle、multi_subagent、native_chat、performance_diagnosis、periodic_report、pr_review_queue、progress_review、project_skill_delivery、public_safe_outbound、reliability_diagnostics、repository_change_window、reward_memory、semantic_preference、steward_executor、steward_memory、todo_replan_cadence、turn_memory、turn_start、value_connectors 等 [E-033-partial，目录清单 A 级]

### 3.5 随包分发的 Agent Skills（9 个）
loopx-benchmark、loopx-change-quality、loopx-doc-registry、loopx-material、loopx-performance-diagnosis、loopx-pr-merge、loopx-pr-program、loopx-pr-review、loopx-project、loopx-self-repair（各带 openai.yaml 与 references）[E-034]

### 3.6 域包（domain_packs/）
issue_fix、ml_experiment、operator_runtime [E-033]

### 3.7 packages/ 可选发行（27 个）
dsh-loopx-plugin、loopx-core、loopx-cli-compat、loopx-codex-provider-routing、loopx-node-runtime、loopx-workspace、loopx-jev、loopx-lark、loopx-media、loopx-memt-turn、loopx-meta、loopx-obelisk、loopx-repo-health、loopx-supermemory、loopx-text-stats、loopx-finance-execution、loopx-finance-value-discovery、loopx-domain-pack-reference、loopx-community-discussion、capability 系列（agent-turn-recall、benchmark-toolkit、content-ops、issue-fix、material-lifecycle、pull-request-review、research）、openviking-turn-memory [E-035-partial，仅目录级核实]

### 3.8 明确不做（Boundary）
- 不是 autonomous production controller：危险权限、发布、生产写入、最终所有权归人 [E-015]
- 不是另一个 agent framework 或 provider-specific orchestration runtime [E-001]
- 不替换 OS 调度器或宿主执行器；只拥有执行器读取的 compute quota [E-047]

## 4. 架构

**Monorepo 顶层**（实际，ls 核实）[E-032]：
```
loopx/            # 主 Python 包（CLI、控制面门面、hosts、capabilities、extensions）
  control_plane/  # 双语核心：*.py 门面 + *.ts 权威实现（effect_program、quota、todos、
                  #   turn_driver、scheduler、heartbeat、verify_tree、work_items、goals、
                  #   coordination、collaboration、agents、capabilities、domain_pack、
                  #   handoff、runtime、status、oar、hosts、presentation、chat、hook_runtime）
  capabilities/   # 43 个能力包（结果契约层）
  hosts/          # 宿主适配器（codex/claude/dsh/agy/kiro/kunluncode/zcode/opencode/opencode2/pi/trae）
  extensions/     # 独立交付单元（lark、openviking_*）
  domain_packs/   # 域包（issue_fix、ml_experiment、operator_runtime）
apps/             # 产品面：desktop（Tauri 壳）、workbench（浏览器工作区）、presentation、usage-collector
packages/         # 27 个可选发行包
benchmark/        # benchmark 研究工作区（非产品代码）
regression/       # 93 个回归规格文件（61 个 Lean 4 定理规格）
docs/             # 架构/RFC/协议/产品/开发文档（双语）
skills/           # 10 个 Agent Skills 源
examples/ demo/ scripts/ tests/（1961 test 文件）
```

**导入边界纪律**（测试强制，实际）：`tests/architecture/test_control_plane_import_boundaries.py` 拒绝控制面 import presentation/CLI/capability/benchmark-adapter 层，例外须在 `loopx/canary/maintainability_ratchet.py` 的 REVIEWED_MAINTAINABILITY_EXCEPTIONS 登记（完整源/目标身份、评审理由、退役计划）；status 与 quota-Markdown 检查零例外 [E-002]。

**扩展点**：CapabilityRegistry 分开注册 providers、capability contracts 与实现；extension 是独立交付/生命周期轴，可装 provider 但不获得 Kernel 权威 [E-002]。机器配置走 namespace 注册（machine_configuration namespaces，如 goal_storage）[E-030]。

**本地服务演进路线**（推导=文档声称，RFC 级）：CLI 为兼容基线 → ①writer 并发安全（per-goal locks/幂等键/乐观版本）→ ②lease 采用 → ③loopback-only 协调器 → ④heartbeat 调度 → ⑤planning/dreaming 队列（dreaming.py 已存在于根模块）→ ⑥host adapters（MCP/hooks/HTTP）。验收：daemon 停机后 CLI-only 可完成同一动作、重复 heartbeat/spend 显式 no-op [E-016-partial，路线图节]。

## 5. 源码分析

### 5.1 技术栈
| 层 | 技术 | 版本 | 证据 |
|---|---|---|---|
| 主语言 | Python | ≥3.11 | pyproject.toml:10 [E-003] |
| 控制面权威语言 | TypeScript | TS 6.0.3（dev），Node ≥24.21.0 原生 `--experimental-strip-types` 跑测试 | package.json [E-004] |
| 运行时 npm 依赖 | @botiverse/oar（OAR runtime） | 0.145.0 | package.json [E-041] |
| 运行时 pip 依赖 | **仅 `tzdata`（win32）**——极简运行时依赖 | tzdata; win32 | pyproject.toml:50 [E-040] |
| 可选 extras | tiktoken 0.12.0（token 估算）、mcp 1.30.0（ego/public source reader）、deepseek-harness-sdk 0.1.5rc1 | — | pyproject.toml:59-74 [E-003] |
| 测试工具链 | pytest 9 + xdist + split + hypothesis 6.142.4 + docker 7.2.0（集成）+ ruff + mypy 1.18（strict 子集 16 文件） | — | pyproject.toml:83-103、280-301 [E-025] |
| TS 测试/覆盖 | node:test + c8（coverage 控制面 TS） | — | package.json scripts [E-004] |
| 桌面壳 | Tauri（src-tauri/）+ React dashboard 复用 | — | apps/desktop [E-031] |
| Workbench | TS monorepo（workspaces：daemon/web/ext-*），node-pty，playwright-core | 0.1.0 | apps/workbench/package.json [E-030] |
| 构建 | setuptools 83.0.0（Python）；npm workspaces（TS/前端） | — | pyproject.toml:1-3 [E-003] |

**规模**：loopx 包 Python 62,684 行；control_plane TS 46,580 行；全仓 4,706 个 .py + 2,188 个 .ts 文件 [E-022][E-023]。

### 5.2 状态与存储（实际）
- 运行时根 `~/.loopx`（legacy `~/.codex/loopx`）；项目注册表 `.loopx/registry.json`；goals 在 `.loopx/goals/`；全局注册表 `registry.global.json` [E-033]（paths.py:20-24）
- **新 Goal 默认 canonical SQLite + hard lease**（goal_storage 默认配置：new_goal_provider="sqlite"、canonical_creation=true、new_goal_handoff_mode="hard_lease"；File 为可选 provider）[E-030]（goal_storage.py:29-33）
- SQLite authority store（TS）：`commits`/`checkpoints`/`head`/`metadata` 四表，CAS 式提交结构 [E-015]（sqlite_authority_store.ts:79-103）
- OAR session store：`oar_sessions`/`oar_records` 两表 [E-015]（oar/session_sqlite_store.ts:135-153）
- 操作投递日志（operation delivery journal）独立于 runtime 快照之外，防恢复时丢失（paths.py:28-58）[E-033]
- 活跃目标状态文件：`.loopx/goals/<goal-id>/ACTIVE_GOAL_STATE.md`（Markdown 即状态契约）[E-026]

### 5.3 核心调用链（≥3 条，路径:行号为读取区间）

**链 A：Claude Code 一轮 turn 的确定性门**（实际，读 claude_goal_mode/README.md + turn_driver）
1. 用户 `/loopx <task>` → hosts/claude_goal_mode/commands 写 `.claude/loop.md`、注册 goal/agent [E-027]
2. Claude Code native `/loop` 执行 loop.md → 每tick请求 MCP `should_run(context_delivery="auto")`（确定性 quota/门决策；oversized 回复带 first_read_command 分页读回约）[E-027]
3. `claim_task` 认领 todo → 宿主执行 → `complete_task` 回执（Todo 状态、Turn identity、spend 内联；超大回执走 result_details.command 分页）[E-027]
4. 结算：turn_driver/settlement.ts `TURN_RESULT_KINDS`（validated_progress/validated_completion/terminal_closeout_failed 等类型化结果）；terminal_closeout_failed 允许同 Turn 重试 closeout 而不重复已提交 effects [E-002][E-032]
5. Kernel 提交 writeback + quota spend，verify_tree 防重（tests/verify_tree/test_nextgen_quota_settlement_tree.py:631-650 验证同请求重试只计一次）[E-020]

**链 B：Turn 路由决策**（实际，driver.py）
- turn_driver/driver.py:41-42 `SUPPORTED_HOSTS={codex-cli, codex-app-server, claude-code, dsh, oar, generic-cli}`；`SUPPORTED_EXECUTION_MODES={interactive-visible, isolated-headless}`；iteration context policy {fresh, resume} [E-016]
- driver.py:22-40 从 quota/turn_envelope 引入 COMPLETE_TURN_PLAN_SCHEMA_VERSION、selected_turn_todo、turn_envelope_scoped_settlement_identity 等，构造 transaction plan（transaction.py build_loopx_turn_transaction_plan）[E-032]
- 驱动核心：turn_driver/loop_controller.py/.ts（AGENTS.md 点名的 canonical owner）[E-028]

**链 C：quota 效应程序与结算身份**（实际，quota/effect_program.py:1-72 + effect_program.py 契约）
- SettlementIdentity/Plan/Receipt/Result/Step 类型化契约（SETTLEMENT_IDENTITY/PLAN/RECEIPT_SCHEMA_VERSION），receipt-bound monitor/replay/terminal phase 工厂 [E-032]
- CLI 投影复用：`reuse_cli_settlement_plans()` ContextVar 按 typed request 缓存投影，避免同决策多次渲染 [E-032]
- quota/ 目录 39+ 文件覆盖 accounting_admission、adaptive_children、automation_cadence、blocked_retry/wait/transition_notice、context_delivery/selection/strategy_decision、codex_session_usage、execution_loss_closeout、heartbeat_receipt/guidance_policy 等 [E-032-partial]

**链 D：安装/升级/回滚**（实际+文档，release-readiness.md）
- pip 默认路径：`pip install --upgrade loopx` → `loopx workflow-skills --install` → `loopx doctor`；升级走 `loopx update check/plan/apply` + `loopx extension doctor --all-enabled --execute` [E-037]
- 回滚：`loopx update --rollback previous` 先验证候选能读当前权威 Todos（File+SQLite），promotion lock 覆盖 Todo 检查/双替换/Doctor/恢复，inode 原样校验后才替换 [E-038]
- clone+canary 路径：`scripts/install-local.sh`，`loopx-canary doctor`；atomic symlink 替换前须过 deep doctor 与 skill preflight，失败矩阵（guard held/legacy lock/dead lock）文档化 [E-037]

### 5.4 关键工程机制（实际/文档混合）
- **上下文投递**：compaction-cycle Progressive+Delta（官方声称 213 wakes 内单层渐进视图 32.5%、3.0%/5.0% first-read entry）[E-044]（官方口径，未复算）
- **双语文档门**：EN/ZH RFC 对必须同 PR 修改，`scripts/check_rfc_bilingual.py` fail-closed（admin bypass 也不豁免）[E-024]（AGENTS.md routing 表）
- **Lean 回归规格**：regression/ 61 个 .lean 文件用 Lean 4（`import Std`）对状态机性质写定理（如 AcceptanceGateFiles.lean 证明 propose 不批准 Owner Gate、pins 在步骤间保留、revision 单调）[E-048]
- **公共/私有边界扫描**：`loopx/public_safe_text.py` 为唯一 owner（TS Vision checkpoint 镜像），四级信号判定凭证值（赋值符/连接符+数字/引号串/≥16 字母串）；PR 级全类别扫描 vs 运行态窄类别；固定语料 tests/fixtures/public_safe_text_corpus.json [E-026]
- **首屏视觉证据**：UI 影响 PR 必须内嵌真实首屏截图（before/after、desktop/narrow）[E-049]
- **合并权威**：`loopx pr-review --check-merge-readiness NUMBER@HEAD_OID --self-merge-authorization VALUE`；normal merge 需 ready=true 且 admin_bypass_required=false；protected 面（loopx/**、apps/**、packages/**、权限/持久状态/receipts/quota/scheduler/todo、CLI/API 契约）需显式 maintainer 授权 [E-036]

## 6. 数据与接口

### 6.1 核心实体与状态机（部分核实，标 partial）
- **Goal**：goal_id 稳定边界 = 1 registry entry + active-state file + quota lane + run-history stream + status projection；注册表含 repo 边界、adapter 状态、guards、authority_sources（可含文件字节 sha256 pin）[E-002][E-016]
- **Todo**：结构化 active-state checkbox，todo_id 寻址；claimed_by 软路由（须登记于 coordination.registered_agents）；lease 单元为 `(goal_id, todo_id)` [E-046]
- **Turn**：LoopXTurnRoute（执行前）× TurnResultKind（执行后）双枚举；session binding scope {todo, agent}（conversation 身份独立于 settlement 身份，driver.py:47-55）[E-016][E-032]
- **Quota**：should-run 决策包含 interaction_contract、capability gates、work-lane routing、scheduler hints、next_effect（CLI 动作/ACK/writeback/spend）[E-002]
- **Evidence**：run log（JSON+Markdown per goal）+ run history 紧凑索引；human_reward_contract.json、supervisor_event_contract.json、stride_decision/strategy_schema.json 等类型化契约文件 [E-032]
- **重试/幂等**：SettlementIdentity 防重（同 Turn closeout 重试不重复扣费）；operation delivery journal 持久化投递；durable writeback 与 quota spend 后失败有专用恢复路径（terminal_closeout_failed 语义）[E-002][E-032]
- **断点恢复**：state_recovery.ts/py/worker、session_recovery.py、epoch_prefetch、checkpoint_retention.py、codex_rollout_cursor.py（宿主侧游标）[E-032-partial]

### 6.2 API 矩阵
| 面 | 形态 | 规模 | 证据 |
|---|---|---|---|
| CLI | `loopx <command>` 子命令 | 182 个 .py cli_commands 模块 + 1 个契约 JSON（含 benchmark_* 11 个、goal_* 6 个、context_delivery_* 5 个等）| [E-018] |
| MCP 工具 | should_run / claim_task / complete_task（Claude Code 门）+ collaboration MCP + goal_mode MCP | 多组 | claude_goal_mode/README [E-027]、collaboration_mcp.py/goal_mode_mcp.py 存在 [E-032] |
| 本地 HTTP | status_server.py、dash_server.py、chat_server.py、attached_session_api.py、effect_runtime_server | loopback | loopx/ 根模块 [E-032] |
| hooks | codex_hooks.py、claude_goal_mode/hooks/（PreToolUse --harden）、hook_runtime/ | 多宿主 | [E-017][E-027] |
| skills 接口 | `loopx workflow-skills --install` 分发 9-10 个 Agent Skill（各带 agents/openai.yaml——OpenAI 宿主兼容声明） | 9-10 | pyproject data-files [E-034] |
| 远程权威 | outbound HTTPS RemoteAuthority client 契约（wire contract 在 coordination/remote_authority_contract.ts；服务端在闭源 loopx-cloud） | v0 | README scale 表 [E-029] |
| 协议文档 | host-integration-surface-v0、peer-agent-runtime-v1、lark-manager-context-authority-v0、status-data-contract | docs/reference/protocols/ | [E-002] |

### 6.3 与各 harness 的集成深度（对比用）
| 宿主 | 接入形态 | 深度 |
|---|---|---|
| Codex App | `$loopx` 命令 + rollout 文件游标 + thread activity + checkpoint | 最深（一线宿主） |
| Codex CLI | `$loopx` + native `/goal` 激活 + isolated headless turns + session usage 读取 | 深 |
| Claude Code | `/loopx` 命令 + native `/loop` runtime + MCP 三工具门 + opt-in hook 加固 + statusline | 深（确定性门哲学） |
| DeepSeek Harness | 原生 dsh plugin（packages/dsh-loopx-plugin）+ dsh_goal_mode + dsh_executor | 深（有专门 extras 与 tests runner） |
| 其他（agy/kunluncode/zcode/kiro/opencode/opencode2/pi/trae/antigravity） | 各自 goal_mode/capabilities 适配 | 面广但多为 optional/experimental（覆盖 UNKNOWN/partial） |

## 7. AI 能力
- **自身无模型调用**：控制面 deterministic no-LLM [E-027]；模型由宿主提供（LLM 配置归宿主账户）。
- **宿主矩阵**：上表 12+ 宿主；turn driver 标准集 6 种 [E-016]。
- **多 agent 协作**：peer 注册、claim/lease、bounded bundle 临时协调器（确定性选择、不设持久 leader）；multi_subagent、steward_executor、manager_runtime、delegation.py、peer_mailbox（SQLite）等 [E-032][E-047]。
- **两种执行模式**：attached（宿主自跑，heartbeat/quota should-run 前置检查）vs managed（LoopX 起 runtime、查结果、记录）——README 主张两路共用同一 Goal/Todo/quota/evidence 契约 [E-009]。
- **上下文工程**：Progressive/Delta context delivery、decision_context 溯源、reward_memory、turn_memory、agent_turn_recall、lexical_retrieval.py（词法检索）、cross-session-memory-substrate RFC [E-032][E-044]。

## 8. 部署与运维
- **安装**：三路径——PyPI（用户默认，pip/pipx）、clone+canary（维护者）、no-clone archive（恢复兜底）；`loopx doctor` 分层验证（installation-only 等）；`loopx workflow-skills --install` 装 skills [E-037]
- **进程模型**：CLI 基线（无 daemon 也可用）+ 可选本地服务（workbench start --with-core 复用/启动 Core；--autostart 登录自启）；Workbench 需 macOS/Linux + Node 24.21+ [E-009][E-030]
- **升级**：`loopx update check/plan/apply`，apply 刷新宿主材料与扩展就绪度并重启受管服务；失败矩阵与 promotion lock 文档化 [E-037][E-038]
- **回滚**：`--rollback previous` 带 Todo 可读性预检与 inode 校验 [E-038]
- **桌面**：macOS dmg/app 签名（minisign）自动更新；Windows NSIS 主通道签名更新但无 Authenticode（SmartScreen 提示）、stable/MSI 手动、无回滚修复 [E-039]
- **可观测性**：`loopx status`（attention queue）、`loopx history`、JSON 导出契约（status-data-contract.md）、dash/workbench 视图、doctor 诊断、canary premerge（本地确定性门禁，wait_for_ci=false 本地优先 CI 哲学）[E-002][E-036]
- **平台**：macOS/Linux/Windows 分类器齐备；Windows 特殊处理（UTF-8 stdio pin、zoneinfo tzdata、windows_host_job.py、windows_install.py）[E-003][E-032]

## 9. 测试与质量
- tests/ 1,961 个 test_*.py 文件 + control_plane_ts TS 测试 + apps 级 e2e（playwright）[E-019]
- 分层：architecture/（导入边界）、canary/、capabilities/、cli_commands/、control_plane/、control_plane_ts/、desktop/、experiments/、extensions/、hosts/、models/、presentation/、verify_tree/（quota 结算树不变量）[E-019]
- regression/ 93 文件（61 Lean 4 规格定理 + .mjs/.py parity 检查）[E-020][E-048]
- 公开验收烟囱：examples/release/*-smoke.py（promotion concurrency、boundary）等 [E-037]
- 质量门：ruff + mypy strict（16 文件子集）+ canary premerge（tsc for control_plane/work_items 与 workbench 面）+ 双语 RFC 检查 + public-safe 扫描 + maintainability ratchet（module_metric_baseline.json 基线）[E-024][E-025][E-036]
- CI 哲学：local-first（wait_for_ci=false，本地确定性门通过后不等远程 CI）+ 两级 CI 影响选择 [E-036]

## 10. Benchmark 资产（口径：official/planned，未实测）
- **LHTB（Long-Horizon Terminal-Bench）五臂研究**（官方，2026-09-18 公布）：GPT-5.6 Sol/max reasoning/关 Web Search、46 任务匹配；LoopX 1.0.3 Heartbeat 均值奖励 0.4948，比 Plain Codex（0.4218）+17.3%、比 Native Codex Goal（0.4475）+10.6%；严格通过（≥0.95）7/46 与 Plain Codex 持平；对 Native Goal 任务级 23 升/13 平/10 降。**限制自述**：每任务每模式一个有效 trial、指定替换 trial、部分 Heartbeat 替换预算更长、"observed system results" [E-010]
- **EdgeBench**、**DeepSWE**（deepswe、deepswe-gptxhigh-v1）、**FrontierCS2**（frontiercs2、single-host-v1）、**SWE-marathon**、**WideSearch**、**golden-cases**、**microbench**（workbench provider probes）等目录 [E-035]
- **LoopX-SessionBench**：独立公库收长历史任务（benchmark/README 引导贡献）[E-035]
- 上下文投递研究：213 wakes / 112 in-cycle continuations 的字节数据（官方博客口径）[E-044]
- benchmark-toolkit 能力包拥有 provider-neutral 权限/工件/完整性边界；E0-E4 工程建设计划（typed contracts→experiment board→preregistered matched arms→cross-benchmark replication）[E-035]
- **红线遵守**：以上均为官方自报（B 级证据），本画像不做实测、不混算。

## 11. 安全
- **权限模型**：owner/safety/publication/private-data 四类显式门；保护面合并需 maintainer 显式授权；危险动作、发布、生产写入归人 [E-015][E-036]
- **审批门**：typed preview + explicit confirmation + receipts；operator_gate.py、promotion_gate.py、boundary_authority.py、authority.py、operator_credential.py（根模块）[E-032]
- **隐私边界**：public-private-boundary.md 全文契约（本画像第 5.4 节）；`loopx check` 对 tracked 文件做发布级扫描、untracked 私有状态宽松；`loopx archive-runtime` 归档而非发布 [E-026]
- **worktree 隔离**：clean worktree + codex/ 分支 PR 铁律；写任务的 peer 必须工作区隔离 [E-036]
- **自更新安全**：minisign 签名验证、本地归档准备不能替换/重启活动工作区、显式操作前二次验证 [E-031]
- **威胁模型文档**：未见独立 THREAT-MODEL 文件（partial；docs/security 或等价物未核实）
- **hard gates**：本仓即开源核心；数据驻留=本地 File/SQLite（零云依赖路径存在）；离线=CLI-only 模式可用（daemon 停机验收标准明示）[E-016]

## 12. 优缺点与风险（证据出发）

**优势**
1. 唯一达到产品级的 harness-neutral 控制面：12+ 宿主适配、6 宿主进 turn driver 标准集 [E-016][E-017]
2. 工程纪律罕见地重：72 RFC（双语强制）、61 Lean 定理规格、导入边界测试、public-safe 语料固定、maintainability ratchet [E-021][E-048][E-002][E-026]
3. 确定性门哲学（no-LLM 控制面）规避 transcript 判断的不确定性 [E-027]
4. 状态内核完整：quota/lease/settlement/recovery/journal 全链类型化 [E-032][E-030]
5. 运行时依赖极简（pip 仅 tzdata）[E-040]
6. 官方 benchmark 证据（LHTB 五臂、46 任务、公开 data.json）[E-010]
7. 双语（EN/zh-CN）文档与 README（ja 也有），中文生态友好 [E-050]

**风险/债务**
1. **巨量 AI 生成提交**：`LoopX Agent` 机器账号 8,997/17,748 近 3 月 commits；审阅带宽与回归风险依赖其 canary/ratchet 体系有效性（UNKNOWN：外部未验证）[E-007]
2. **双语言过渡期**：TS-first 迁移进行中，存在 .py 门面 + .ts 权威的双文件期（如 effect_program、loop_controller、settlement）；虽有不变量禁止长期 Strangler-Fig，但当前读者须辨权威侧 [E-028]
3. **实验面广**：Workbench、Desktop、9 个次要宿主、27 个 packages 多为 experimental/optional；文档自己承认 rough edges [E-030][E-031]
4. **Windows 支持打折**：NSIS 无 Authenticode、stable/MSI 无回滚修复、SmartScreen 提示；Workbench 不支持 Windows [E-039][E-030]
5. **Node 24.21+ 硬门槛**：pip 无法代装，部署摩擦（对纯 Python 用户）[E-004]
6. **学习曲线**：类型化契约/门/权威概念体系庞大（72 RFC + 控制面课程 docs/development/control-plane-course/），上手成本高 [E-021]
7. **open-core 分裂**：企业功能（RBAC/SSO/多租户/PostgreSQL authority）在闭源 loopx-cloud，开源侧企业路径依赖未来决策 [E-029]
8. **benchmark 自报**：LHTB 官方口径、单 trial、替换预算不均，第三方复现缺失（C/D 级证据未见）[E-010]
9. License 历史（≤v0.4.7 MIT → Apache-2.0）对极老 fork 有切换注意；apps/workbench 独立 MIT [E-011]

## 13. 证据登记表

| ID | 主张 | 来源（路径:行号/命令） | 等级 | 状态 |
|---|---|---|---|---|
| E-001 | LoopX 定位：local-first runtime-neutral 控制面，宿主供模型工具，LoopX 持久化 goal/decision/ownership/evidence | AGENTS.md:4-9 | B | verified |
| E-002 | 六层控制面、effect interpreter、四职责模型、导入边界、扩展点、协议清单 | docs/architecture.md:1-483 | B | verified |
| E-003 | 包名 loopx v2.4.10、Python≥3.11、Apache-2.0、extras（tiktoken/mcp/deepseek-harness-sdk）、5 个 console scripts、setuptools 构建 | pyproject.toml:1-110 | A | verified |
| E-004 | Node≥24.21.0 硬要求、TS 6.0.3、node:test+c8、TS 原生跑测试 | pyproject.toml:47-49、package.json | A | verified |
| E-005 | 冻结 commit 071a2eaf77（2026-12-31，PR #13206 merge） | git log -1 | A | verified |
| E-006 | 近 3 个月 17,748 commits、106 贡献者 | git log --since=2026-10-01 统计（2026-12-31 执行） | A | verified |
| E-007 | LoopX Agent 机器账号 8,997 commits 居首 | git log 统计 uniq -c | A | verified |
| E-008 | 总 26,492 commits，首提交 2026-05-31 | git rev-list --count / log --reverse | A | verified |
| E-009 | 版本演进 v1.0（2026-09-06）→v2.0（2026-10-20）→v2.4.4（2026-12-21）→v2.4.10；attached/managed 双路径；dashboard 废弃指向 workbench | README.md:60-78、28、306-318；git tag v2.3.0…v2.4.10 | B | verified |
| E-010 | LHTB 五臂官方结果（0.4948 均值，+17.3%/+10.6%；46 任务；单 trial 限制自述） | README.md:404-434、benchmark/LHTB/studies/five-arm-gpt56sol-max/ | B | verified（官方声称本身存在，外部复现缺） |
| E-011 | Apache-2.0 主许可 + NOTICE + ≤v0.4.7 历史 MIT（LICENSE-MIT 保留） | LICENSE、LICENSE-MIT、NOTICE 头部 | A | verified |
| E-012 | 创作者 huangruiteng 署名 | NOTICE:4-5 | A | verified |
| E-013 | always-on 五原语映射表 | README.md:160-181 | B | verified |
| E-014 | Agent/Provider/Capability/Kernel 四职责与请求/结果反向路径 | docs/architecture.md:155-189 | B | verified |
| E-015 | sqlite authority store 四表（commits/checkpoints/head/metadata）+ oar_sessions/oar_records | loopx/control_plane/coordination/sqlite_authority_store.ts:79-103、oar/session_sqlite_store.ts:135-153 | A | verified |
| E-016 | SUPPORTED_HOSTS 六值、执行模式、session binding scope、lifetime goal 不变量、lease 语义、离线验收标准 | turn_driver/driver.py:41-55、docs/architecture.md:303-417 | A/B | verified |
| E-017 | hosts/ 实际目录（codex 8 文件、claude_goal_mode、dsh、agy、kiro_cli、kunluncode、zcode、opencode、opencode2、pi、trae capabilities） | ls loopx/hosts/ | A | verified |
| E-018 | 182 个 .py 命令模块 + 1 个契约 JSON（raw `ls cli_commands/ \| wc -l` = 183） | ls loopx/cli_commands/ | A | verified |
| E-019 | 1,961 个 test_*.py + tests/ 分层 | find tests -name "test_*.py" \| wc -l、ls tests/ | A | verified |
| E-020 | regression/ 93 文件、61 个 .lean；verify_tree 结算树测试存在 | ls regression/、README News 2026-12-07 引用 tests/verify_tree/test_nextgen_quota_settlement_tree.py:631-650 | A | verified（测试内容未逐行读，partial） |
| E-021 | 72 篇 RFC（EN 计，另有成对 zh-CN）+ 控制面课程目录 | ls docs/architecture/rfcs/*.md \| grep -v zh-CN \| wc -l | A | verified |
| E-022 | loopx 包 Python 62,684 行；control_plane TS 46,580 行 | find \| xargs wc -l（2026-12-31） | A | verified |
| E-023 | 全仓 4,706 .py + 2,188 .ts 文件 | find 统计 | A | verified |
| E-024 | 双语 RFC 同 PR 强制、check_rfc_bilingual fail-closed | AGENTS.md routing 表 | B | verified |
| E-025 | mypy strict 16 文件子集、ruff、pytest 工具链 | pyproject.toml:277-301 | A | verified |
| E-026 | public_safe_text.py 单 owner、四级值信号、双类别策略、固定语料、ACTIVE_GOAL_STATE.md 状态文件、loopx check 边界 | docs/public-private-boundary.md:120-158、243-261 | B | verified |
| E-027 | Claude Code 集成：native /loop runtime + MCP should_run/claim_task/complete_task 确定性门、opt-in 安装、--harden、弃用原生 /goal 理由 | loopx/hosts/claude_goal_mode/README.md:1-40 | B | verified |
| E-028 | TS-first 单一权威不变量、loop_controller.ts/host_harness_capabilities.ts/turn_envelope.ts 为 canonical owner、禁长期 Strangler-Fig | AGENTS.md 不变量 6/7 | B | verified |
| E-029 | open-core 边界：PostgreSQL authority/RBAC/SSO/多租户在闭源 loopx-cloud；RemoteAuthority wire contract 在开源侧 | README.md:182-188、AGENTS.md | B | verified |
| E-030 | 新 Goal 默认 SQLite+hard_lease；Workbench @loopx/workbench 0.1.0 MIT experimental（daemon/web/ext-*、node-pty、playwright） | goal_storage.py:29-33、apps/workbench/package.json、README:193 | A | verified |
| E-031 | Desktop=Tauri 壳复用 React dashboard；macOS 签名更新；不引入新状态 owner | apps/desktop/loopx-control-plane/README.md:1-30 | B | verified |
| E-032 | turn_driver 76 文件、quota 39+ 文件、heartbeat 14 文件、SettlementIdentity 契约、CLI 投影缓存、state/recovery/journal 模块、43 capabilities、27 packages、domain_packs 3 | ls 各目录、quota/effect_program.py:1-72 | A | verified（目录级；单文件抽样） |
| E-033 | 运行时根 ~/.loopx、.loopx/registry.json、.loopx/goals/、registry.global.json、operation delivery journal | loopx/paths.py:20-58 | A | verified |
| E-034 | 9-10 个 Agent Skills 随 pip data-files 分发（各带 openai.yaml） | pyproject.toml:172-263 | A | verified |
| E-035 | benchmark/ 目录资产：LHTB/deepswe/edgebench/frontiercs2/swe-marathon/widesearch/golden-cases/microbench + SessionBench 外库 + E0-E4 计划 | ls benchmark/、benchmark/README.md | A | verified |
| E-036 | 本地优先 CI（wait_for_ci=false）、合并权威边界、canary premerge、worktree 铁律、DCO | AGENTS.md 不变量 1/4/5、merge authority 节 | B | verified |
| E-037 | 三档安装路径、doctor 分层、workflow-skills --install、promotion 失败矩阵 | docs/product/release-readiness.md:10-120 | B | verified |
| E-038 | 回滚预检 Todo 可读性、inode 校验、promotion lock 覆盖面 | docs/product/release-readiness.md:53-72 | B | verified |
| E-039 | Windows 限制：NSIS 无 Authenticode/SmartScreen、stable/MSI 手动无回滚修复 | README.md:271-276、apps/desktop README | B | verified |
| E-040 | 运行时 pip 依赖仅 tzdata（win32） | pyproject.toml:50 | A | verified |
| E-041 | npm 运行时依赖 @botiverse/oar 0.145.0 | package.json dependencies | A | verified |
| E-042 | 5 个 console entrypoints（loopx/kunluncode/lark/openviking×2） | pyproject.toml:105-110 | A | verified |
| E-043 | 类型化契约文件（human_reward_contract.json、supervisor_event_contract.json、stride_*_schema.json、turn_*_contract*.json） | ls loopx/control_plane/ | A | verified |
| E-044 | 上下文投递官方数据（32.5% 单层渐进视图/213 wakes；3.0%/5.0% first-read/112 wakes） | README.md:71（News 2026-11-01） | B | verified（官方声称） |
| E-045 | 200+ 小时公开轨迹（OpenViking 贡献序列） | README.md:78、436-438 | B | verified（官方声称） |
| E-046 | task_lease_v0 语义与 (goal_id,todo_id) 争用单元、claimed_by 软路由须登记 | docs/architecture.md:360-376、407-417 | B | verified |
| E-047 | peer 对等无持久 leader、bundle 临时协调器、不替代 OS 调度器 | docs/architecture.md:438-458 | B | verified |
| E-048 | Lean 规格样例：AcceptanceGateFiles.lean 定理（propose 不批准 Owner Gate、pins 保留、revision 单调） | regression/AcceptanceGateFiles.lean:1-40 | A | verified |
| E-049 | 首屏视觉证据规则 | AGENTS.md First-Screen Review Evidence 节 | B | verified |
| E-050 | 多语言 README（zh-CN、ja） | ls README*.md | A | verified |

**覆盖率声明**：核心主张 50 条证据，A 级（源码/命令实测）24 条（48%），B 级（仓内官方文档）26 条。partial 字段：benchmark 目录内部内容、27 packages 逐一职责、capabilities 43 包逐一职责、aggregated hosts（agy/kunluncode/zcode/kiro/opencode/pi/trae）接入深度、威胁模型文档存在性——均已如实标注，不影响主结论。
