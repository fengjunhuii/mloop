# 规格：MLoop（可信 agent loop 平台）M0-M3

状态:已确认 · 日期:2027-01-01（范围与验收经用户批准；D-1/D-2/D-5 同日落定，见 8.2）
上游:docs/prd/03-prd-mloop.md（V1.2，Q 表 11 项已全量确认）｜上游调研:docs/research/mloop-deep-compare-report.md
本文为实现过程的唯一依据；PRD 提供叙事背景，两者冲突时以本文为准。

## 1. 背景与业务目标

MLoop 是面向开发者与小团队的开源 agent loop 平台（Python 3.12、零运行时第三方依赖、Apache-2.0、纯开源首期）。它让 agent 的迭代式工作满足四条机制性承诺（成功标准，验收见第 7 章）：

| 编号 | 目标 | 可衡量口径 |
|---|---|---|
| G1 可信 | 无评测对比证据的变更不允许进入 keep 状态（内核硬门） | 注入测试 ≥20 种攻击变体 100% 拦截 |
| G2 可控 | 无人值守 8 小时：预算耗尽必停、终止条件必生效、kill switch ≤5s 停止领取新迭代（进行中迭代按单步超时 600s 收尾） | 演练脚本三项全部触发且留痕 |
| G3 省心 | 新环境从 pip install 到第一份对比报告 ≤30 分钟 | 双平台计时脚本 |
| G4 跨平台 | Windows 原生一等：核心闭环零容器、零 bash | CI Windows job + 冒烟清单全绿 |

技术路线（用户 2026-12-31 确认）：案 B「核心自研+资产移植」——自研统一内核与产品面，机制级移植六候选已验证设计（映射见 PRD 4.4）；单语言 Python 3.12；SQLite+JSONL 存储；argparse CLI；运行时第三方依赖 = 0（dev 依赖 pytest/ruff/mypy 不限）。

现状锚点（Current Code Context）：MLoop 实现位于本仓（C:\fengjunhuii\mloop\mloop\，独立 git 仓，D-1 已确认）。已落地：M0 骨架全量（含 AC-M0-2 CI 双平台实跑绿）→ M1 全量（AC-M1-1..7，含 CI 腿）→ M2 控制面+资产全量（AC-M2-1..10，机器初审 PASS，含 GAP-1/防植入复检/lease 心跳/task_id 白名单四项承接首修与 AV 抖动族根因处置）→ M3 看板+宿主主体（dashboard/MCP 三只读工具/宿主腿：宿主双腿 PASS（Claude Code 三工具真会话验证 + Codex 会话腿三源一致，见 tmp/m3-host-leg/run-summary.md））。状态与证据以 docs/plan/ROADMAP.md 为准。六个候选仓（agent-runtime、loopx、loop-engineering、agent-eval-loop、Agent-Loop-Skills、single-agent-loop-kit，位于工作区上级目录）是只读参考，不进入运行时、不作为 import 基线。

## 2. 用户与使用场景

| 画像 | 描述 | 优先级 |
|---|---|---|
| P-A 独立开发者/AI 工程师 | 让 agent 夜里跑优化/实验类长任务，白天看报告裁决 | P0 |
| P-B 小团队 tech lead | 给仓库配运维 loop，管理 agent 改进度量，渐进解锁自动化 | P0 |
| P-C 平台团队 | 多租户治理 | 非目标（见 3.2） |

三个主场景（验收演示以场景 1 为锚，Q-10 已确认）：
1. 无人值守实验优化：目标绑定冻结评测，迭代「提议→执行→打分→keep/revert→台账」，早晨得到 best 迭代复现命令与完整台账；
2. 仓库长期运维：daily-triage 模式首周 report-only，人审后逐级解锁，denylist 硬拒、超预算降级；
3. agent 改进决策：折叠/变更在同一冻结评测上出对比分数、Wilson 95% 置信区间、路由漂移清单，不清晰时走加重复数协议。

## 3. 功能范围与非目标

### 3.1 本期范围（对应 PRD 3.1 功能全景的 F1-F6；M0-M3 切片）

**F1 loop 运行内核（P0，M1）**
- F1.1 loop 执行器：提议→执行→验证→保留/回滚→记录 主循环；
- F1.2 Provider 抽象：中立类型（Message/ToolCallPart/ToolResultPart/LLMRequest/LLMResponse/流事件）+ openai-compatible、anthropic-messages 两个 wire 适配器；自建网关经 base_url 复用 openai-compatible；
- F1.3 工具注册分发：ToolSpec（name/description/parameters/effect）+ 五类副作用分级（read_only/cache_write/repo_mutating/external_mutating/agent_control）+ JSON 信封返回；
- F1.4 迭代预算与终止四型：budget（默认 8 轮/200k tokens）、patience（plateau，默认 3）、threshold、dry；NEVER STOP 模板拒绝加载；
- F1.5 重试与错误遏制：模型调用重试 2 次（指数退避 0.5s 起、封顶 4s）；工具异常转结构化错误消息（WaitingForUserInput 例外上抛）；
- F1.6 HITL 暂停与优雅中断；
- F1.7 上下文管理：CJK 感知 token 估算 + 阈值压缩（阈值 0.7、tool-pair 安全）。

**F2 确定性控制面（P0，M2；F2.7 在 M2）**
- F2.1 Goal 生命周期：draft/running/paused/blocked/report_only/done/archived 七态；
- F2.2 Todo 工作项：open/claimed/done/blocked/skipped 五态；
- F2.3 Quota：per-goal 轮次/token 限额 + should-run 确定性门（控制面零 LLM 调用）+ budget_state 三值（ok/warn≥80%/exhausted）；
- F2.4 审批门：typed preview + 三选裁决（允许一次/拒绝/本 Goal 永远拒绝）；y/n 仅交互式 TTY，非 TTY 调用拒绝；
- F2.5 状态持久化与断点恢复：SQLite 权威 + settlement 幂等键（同 settlement 重复回写不重复计费）+ lease CAS（TTL、第二个运行者被拒）；
- F2.6 Kill switch：`mloop halt` 全停（≤5s 停止领取）、`mloop unhalt` 解除；与 Goal 级 pause/resume 严格区分；
- F2.7 路径 denylist 门：`.mloop/safety.yaml` 机读硬 denylist，命中即拒、不可审批越过。

**F3 评测门（P0，M1 本地进程 runner；差异化核心）**
- F3.1 Eval 定义：任务集+判据（确定性检查或 LLM judge）+对照组；
- F3.2 有效性三检查：参考解必须满分、起点必须最低分、首命令必须可跑；判据预览必含一个「必须失败的捷径」用例；独立复审通道=工具生成复审 brief 文档（eval 摘要+检查要求，不含作者结论），由用户在新鲜会话执行并回填结论（D-5，M1 以文档通道实现，不内置第二 agent）；
- F3.3 冻结与受控修复：全任务内容 sha256 摘要落库；冻结后任何内容改动→该 eval 置 invalid、其上分数全部无效（历史报告保留原文加「判据已失效」戳）；修复走 `mloop eval repair --reason` 受控通道→复审→重新冻结；
- F3.4 评测运行：本地子进程 runner（超时=单步 600s、资源限额）；容器 runner 非目标（Q-06）；
- F3.5 对比报告：任务完成数、Wilson 95% 置信区间、路由漂移清单、trial 五态互斥（scored/judge_pending/evaluator_error/runtime_failure/unscored，永不合并）、<10 任务自动警告、「结果不清晰」加重复数协议；
- F3.6 防作弊基线：评测本体只读（写门拦截）、结果文件完整性校验、分数文件防植入、报告注入转义（数据中的名字进报告前转义管道与反引号）。

**F4 loop 资产库（P0 首批 6 模板，M2；F4.4 自校准 P1 在 M3）**
- F4.1 五要素模板规范：program/artifact slot/feedback signal/run ledger/termination，五项缺一拒绝加载；
- F4.2 六模板：optimize-loop、auto-experiment、data-analysis、claim-verify、daily-triage、pr-babysitter（信号与终止见 PRD 3.4 表）；
- F4.3 台账：`.mloop/ledgers/<goal_id>/ledger.jsonl` append-only；报告 best 迭代而非最后；best_pointer 为行写入时快照不回改。

**F5 运维模式与安全资产（P0 部分 M2；P1 增强在 M3）**
- F5.2 预算 warn（≥80%）自动降级 report-only；修复尝试上限台账（默认 3 次，与 crash 熔断为两个机制：台账计改动尝试、熔断计运行崩溃）；guardrail 注入演练=三项注入脚本（denylist 命中/预算超限降级/kill switch 停止领取），由 AC-M2-1 承载；
- F5.3 doctor 健康评分 0-100 + top-3 改进行动 + 退出码 0/1/2。

**F6 开发者界面**
- F6.1 CLI 全套（P0，M1-M2，14 命令，契约见 5.3）；
- F6.2 本地看板（P1，M3）：回环只读 HTTP 投影，零写路径；
- F6.3 宿主集成（P1，M3）：Claude Code 插件与 Agent Skills 分发先行，Codex CLI 随后；MCP 三只读工具（should_run/goal_status/ledger_tail），无写工具。

**里程碑切片**：M0 骨架（CI 双平台+lint/type 门+ADR+THIRD_PARTY.md，5-8 人日）→ M1 内核+评测门（15-25 人日）→ M2 控制面+资产（18-30 人日）→ M3 看板+宿主（16-26 人日）。MVP=M0+M1+M2。人日为估算，单人全职 MVP 约 8-13 周。

### 3.2 非目标（每条带理由）

| # | 非目标 | 理由 |
|---|---|---|
| N1 | 多租户/RBAC/SSO/云同步/集中审计（PRD F7） | Q-09 确认纯开源首期；无企业客户输入，做治理面是无据设计 |
| N2 | 容器 runner 进 MVP | Q-06 确认：Windows 一等优先（A6），零容器依赖；强隔离需求 M2 后按需启用 |
| N3 | 看板写路径 | 架构原则 A5：写仅经 CLI 与审批门，看板只读，降低攻击面 |
| N4 | NEVER STOP 类无终止模板 | A4 终止三件套强制；als 调研证实无终止 loop 是失控主因（als E-039） |
| N5 | 模型响应代理/缓存本体 | 边界声明：MLoop 不做模型网关，调用直达 provider API |
| N6 | 评测任务内容的生产 | MLoop 提供构建引导与校验；任务内容属用户领域知识 |
| N7 | 遥测数据上传 | Q-11 确认零遥测；采纳度量仅本地计时脚本+自愿匿名开关（默认关） |
| N8 | 异步 async API 与并行工具执行 | M1 全同步+同轮工具串行（rt 同款取舍）：单机 CLI 场景够用，写操作按序降低并发面；async 留扩展点不做实现 |
| N9 | 第三家 provider（Gemini 等） | M1 范围锁定双适配器；扩展点已留（新增 wire 转换器即可） |
| N10 | 无人值守前的 worktree 隔离（F5.4 在 M3） | M2 前无人值守演练均在专用 Goal+denylist+审批门约束下进行；worktree 是 M3 增强 |

## 4. 业务流程

### 4.1 主流程（编号步骤）

1. `mloop init`（四问：artifact 绑定/信号类型/执行位置/预算上限；全部有默认值，生成 `.mloop/` 骨架）；
2. 评测构建（P2）：引导接入已有测试或按模板生成任务 → 有效性三检查（F3.2）→ 判据预览（含必须失败捷径）→ 独立复审 → 用户 sign-off → 冻结（摘要落库）；
3. `mloop goal new`（绑定模板与 eval_id；draft 态）；
4. `mloop run`（显式启动）→ 确定性门检查序列：kill_flag → lease → eval 绑定（keep 前硬门）→ quota（budget_state）→ 审批队列清空；
5. 单轮迭代（P4）：提议（LLM）→ 执行（工具分发+副作用分级）→ 打分（runner 跑冻结 eval，产出 trial）→ 门控判定（改进 keep/持平退化 revert/异常 crash）→ 台账追加（变更/信号值/裁决/证据引用）→ settlement 回写（幂等）；
6. 终止检查：budget 耗尽 / patience 到顶 / threshold 达成 / dry / 连续 crash 熔断（3 次，Goal 生命周期累计）/ unscored 熔断（3 次）/ 同指纹工具错误熔断（3 次，单 run 内，M6 AC-M6-2）→ 触发则收尾；
7. 收尾报告：best 迭代 + 完整台账 + 复现命令 → `mloop compare` 出对比报告 → 用户裁决（采纳/丢弃/继续）；
8. `mloop goal archive` 归档。

### 4.2 状态机（合法流转全集）

- Goal：draft→running（run：eval 已绑定+quota ok）；draft→paused（eval 未绑定引导）；running→paused（provider_error/kill_switch/manual）；running→blocked（连续 crash 熔断/unscored 熔断/eval invalid）；running→report_only（预算 warn 降级；模式性 report-only 常驻）；running→done（终止+收尾）；report_only→running（budget raise）；report_only→done（人裁定收尾）；report_only→paused（人工暂停）；paused→running（resume）；blocked→running（unblock）；blocked→archived（人裁定放弃）；done→archived；paused→archived。pause_reason 枚举：provider_error/kill_switch/manual/eval_invalid/tool_error_fuse（M6 新增，D-19/AC-M6-2）。
- Eval：draft→valid（三检查过）→frozen（sign-off+摘要）；frozen→invalid（内容改动检测）；invalid→valid→frozen（受控修复后）。
- Todo：open→claimed→done；分支 blocked/skipped。

## 5. 数据与接口要求

### 5.1 存储布局（本规格新增结构决定 D-2，见 8.2）

```
<repo>/.mloop/
├── mloop.db          # SQLite 权威：goals/todos/evals/trials/approvals/defaults 六表
├── mloop.toml        # 全局默认覆盖（预算/超时/熔断阈值；缺省=5.4 默认值表）
├── safety.yaml       # 硬 denylist（路径模式列表 + max_files）
├── audit.jsonl       # 破坏性/接管类操作审计行（goal delete/lease_force/lease_force_resume/approve/halt 等；D-7）
├── ledgers/<goal_id>/ledger.jsonl
└── evals/<eval_id>/  # 任务文件与判据（冻结摘要覆盖此目录全部内容）
```

### 5.2 实体与字段（SQLite；类型为 Python/SQL 对应口径）

**goals**：goal_id(TEXT UUIDv7, PK)、title(TEXT 1-200)、template_id(TEXT 已加载模板)、eval_id(TEXT NULL=未绑定)、status(TEXT 七态，默认 draft)、budget_rounds(INT 默认 8)、budget_tokens(INT 默认 200000)、budget_state(TEXT ok/warn/exhausted)、lease_owner(TEXT NULL)、lease_until(INT unix NULL)、kill_flag(INT 0/1)、pause_reason(TEXT 五值 NULL)、paused_at(INT NULL)、created_at/updated_at(INT unix)。

**todos**：todo_id(TEXT UUIDv7, PK)、goal_id(FK)、kind(TEXT iterate/verify/report/approve；approve 类与 approvals 一一对应)、title(TEXT 1-200)、status(TEXT 五态默认 open)、claimed_by(TEXT NULL)、settlement_id(TEXT NULL 幂等键)。

**evals**：eval_id(TEXT slug ^[a-z0-9-]{3,40}$, PK)、signal_type(TEXT tests/metric/scalar/rubric/claims)、task_count(INT ≥5)、freeze_digest(TEXT sha256 NULL=未冻结)、frozen_at(INT NULL)、repair_reason(TEXT NULL)、validity(TEXT draft/valid/frozen/invalid)。

**trials**：trial_id(TEXT UUIDv7, PK)、(eval_id,variant,task_id,rep) 联合唯一、outcome(TEXT 五态互斥)、score(REAL NULL，outcome=scored 时必填且在判据边界内)、latency_ms/tokens_in/tokens_out(INT ≥0，crash 行记录已知消耗)、superseded(INT 0/1 默认 0；重跑=原行标 1+rep+1 新行)。

**ledger.jsonl 行**：iter(INT 单调)、change(TEXT)、signal_value(TEXT 可复算格式)、decision(TEXT keep/revert/crash/unscored)、evidence_ref(TEXT，keep 必填)、best_pointer(INT NULL 快照)。

**approvals**：approval_id(TEXT UUIDv7, PK)、goal_id、action(TEXT 非空；M2 内置枚举 write_file/close_issue/merge_pr，M3 宿主集成扩枚举需迁移登记)、preview_payload(TEXT JSON)、decision(TEXT approved/denied/always_deny)、decided_by/decided_at(人裁决)。

### 5.3 CLI 契约（12 命令组/28 叶子子命令；`--json` 全覆盖；退出码统一 0=成功/1=有发现或警告/2=用法或环境错误；§1/F6.1 的「14 命令」旧称按此口径理解，D-14 同批口径统一）

| 命令 | 作用 | 特殊约束 |
|---|---|---|
| mloop init | 交互四问+生成 .mloop/ 骨架 | 已存在 .mloop/ 时拒绝并提示 |
| mloop doctor | 健康评分+top-3 行动 | 0 健康/1 警告/2 阻断 |
| mloop eval new / adopt / check / freeze / repair --reason <text> | 评测构建/接入/校验/冻结/受控修复 | freeze 需交互确认；repair 必带 reason |
| mloop goal new / list / show / pause / resume / unblock / archive / delete / lease --force | Goal 生命周期 | delete、budget raise 需二次确认；lease --force 审计留痕 |
| mloop run [--goal X] [--resume] | 运行迭代（受门控） | --resume 从断点续 |
| mloop compare <goal> <variantA> <variantB> | 对比报告 | goal 寻址 goal:<id>；--last 看最近一轮；冻结 invalid 的 eval 拒绝出报告（退出码 2） |
| mloop status | 总览 | — |
| mloop approve list / show / y / n | 审批 | y/n 仅交互式 TTY，非 TTY 拒绝（退出码 2） |
| mloop budget show / raise | 预算 | raise 需二次确认 |
| mloop halt / unhalt | kill switch | halt 后 run 拒绝领取 |
| mloop audit | 审计导出 | 从 approvals+ledger 导出 JSON |

### 5.4 默认参数（Q-05 已确认；mloop.toml 可覆盖，goal 级可再覆盖）

budget_rounds=8；budget_tokens=200000；crash 熔断=3（Goal 生命周期累计）；unscored 熔断=3；修复尝试上限=3；eval task_count≥5；单步超时=600s；模型重试=2（退避 0.5s 起封顶 4s）；kill switch 停止领取≤5s；预算 warn 阈值=80%。

## 6. 边界情况

| # | 场景 | 系统行为 | 恢复 |
|---|---|---|---|
| X1 | provider 超时/断连 | 重试 2 次→仍败记 crash，护栏预算不扣，API 已耗如实记账（护栏账/实际账分列） | `mloop run --resume` |
| X2 | 评测 runner 自身失败 | trial 记 evaluator_error，不计入对比分数 | 修复后重跑：原行 superseded+rep+1 |
| X3 | 预算耗尽 | 停止迭代，追加一轮禁工具总结轮输出结论 | 提预算或新 Goal |
| X4 | 连续 crash 3 次 | 熔断，Goal→blocked，停止消耗预算 | `mloop goal unblock`（人） |
| X5 | 冻结 eval 被改动 | eval→invalid，其上分数全无效，compare 拒绝（退出码 2），失效向后生效，历史报告保留原文加失效戳 | `mloop eval repair --reason` 受控通道 |
| X6a | 命中硬 denylist | 机械拒绝，不可审批越过 | 调整 safety.yaml 后重试（入审计） |
| X6b | 危险动作未命中 denylist | 审批门 typed preview 三选 | 审批记录入库 |
| X7 | 进程被强杀 | SQLite 事务保证一致；重启检测未完成迭代并给出恢复凭据 | `mloop run --resume` |
| X8 | kill switch 时正在运行 | ≤5s 停止领取；进行中迭代在 600s 上限内收尾 | `mloop unhalt` |
| X9 | 信号值非数值/解析失败 | 本轮 unscored 不参与判定；连续 3 次→blocked | 修配置后 `mloop eval check` |
| X10 | 并发运行同一 Goal | lease CAS 拒绝第二个运行者 | 等待或 `mloop goal lease --force`（审计留痕） |
| X11 | 空 eval/无任务 | validity 停留 draft，check 报退出码 2 | 补任务 |
| X12 | 审批在非 TTY 环境被调 | 拒绝执行（退出码 2），不改状态 | 人交互执行 |
| X13 | 模板缺 termination 要素 | 拒绝加载，报缺失要素名 | 补全模板五要素 |

## 7. 验收标准（按里程碑切片；每条=可观察结果+验证方式）

**M0（骨架）**
- AC-M0-1 仓库存在且 git init 完成，含 src/tests/CI 三目录骨架——`ls` 断言。
- AC-M0-2 CI 在 Windows 与 Ubuntu 双平台跑通 pytest+ruff+mypy——CI 日志两个 job 全绿。
- AC-M0-3 THIRD_PARTY.md 存在且含 Apache-2.0 LICENSE 文件；docs/adr/0001-route.md、0002-tech-stack.md、0003-license.md 三篇 ADR 存在——`ls`+`grep` 断言。
- AC-M0-4 运行时零第三方依赖：pyproject dependencies=[]；import mloop 后 sys.modules 不含非标准库第三方包——CI 脚本断言。

**M1（内核+评测门）**
- AC-M1-1 G1 注入测试：tests/acceptance/test_g1_injection.py 覆盖 ≥20 种攻击变体（伪造台账行/绕过 compare/直写 keep 状态/复用 settlement id/篡改 evidence_ref/改冻结 eval 后提交 compare/植入分数文件/符号链接评测目录等，清单在脚本内逐条编号），100% 拦截——`pytest tests/acceptance/test_g1_injection.py` 全绿。
- AC-M1-2 双 provider roundtrip：中立 Message→openai/anthropic wire→解析回中立，字段语义一致（含 reasoning 与多模态用例）——tests/test_wire.py 断言集全绿。
- AC-M1-3 预算收尾轮：budget 耗尽后触发禁工具总结轮且不再执行工具——FakeProvider 单测断言（无网络）。
- AC-M1-4 冻结篡改检测：冻结后修改 evals/<id>/ 任一任务文件→check 报 invalid→compare 拒绝退出码 2——集成测试断言。
- AC-M1-5 trial 五态互斥：构造 judge_pending/evaluator_error/runtime_failure/unscored 四类非分 trial，compare 报告单列且不计入分数——单测断言。
- AC-M1-6 optimize-loop 端到端：示例仓（tests/fixtures/demo-repo）上 `mloop init→eval new→freeze→goal new→run→compare` 全链路产出含 Wilson 区间的对比报告——演示脚本+输出快照断言。
- AC-M1-7 Windows 冒烟：init/eval/goal/run/compare/status 六命令在 Windows CI job 全绿退出码 0——CI 断言（G4 起始）。

**M2（控制面+资产）**
- AC-M2-1 G2 演练：无人值守 8h 演练脚本依次触发①预算耗尽必停②终止条件生效（dry+熔断）③kill switch 后 ≤5s 不再领取新迭代（读 Goal 迭代计数时间戳），三项留痕入台账——演练脚本输出三行 PASS。
- AC-M2-2 G3 计时：Windows 物理机干净环境与 Ubuntu CI 干净环境各一次，从 pip install 到第一份 compare 报告 ≤30 分钟——计时脚本输出两行读数。
- AC-M2-3 状态机全量：Goal 七态全部合法流转边可达、三个不可达终态组合（report_only/blocked→收尾）为 0、非法流转被拒——状态机表驱动测试全绿。
- AC-M2-4 断点恢复：运行中 `taskkill /F`（Windows）与 `kill -9`（Ubuntu）强杀→重启 `mloop run --resume` 从 settlement 断点续、重复结算计费一次——双平台集成测试。
- AC-M2-5 lease 互斥：同 Goal 双进程并发 run，恰一个成功、另一个以 lease 冲突退出码 2 退出——双起用例断言（两进程同起，轮询至恰一个退出）。
- AC-M2-6 denylist 硬拒：safety.yaml 命中路径的写工具调用被拒且审批不可越过（X6a）——单测断言。
- AC-M2-7 approve TTY 门：非 TTY 路径（管道 stdin，isatty=False）调用 `mloop approve y` 退出码 2 且状态不变——双平台 CI 可测；TTY 正路径（真实控制台三选裁决生效）在 Windows 物理机手动冒烟一次并归档截图——两者合并判定通过。
- AC-M2-8 六模板加载：六模板全量加载通过；删除任一模板 termination 要素后拒载并报缺失要素名（X13）——表驱动测试。
- AC-M2-9 doctor：对 AC-M1-6 示例仓评分输出 0-100 与 top-3 行动，退出码 0/1/2 三档可用注入夹具分别触发——测试断言。
- AC-M2-10 kill switch ≤5s：X8 场景实测停止领取延迟 ≤5s（读台账两行时间戳差）——演练记录归档（[估算]→实测后升级）。

**M3（看板+宿主）**
- AC-M3-1 看板零写路径：HTTP 投影服务代码静态扫描无写库调用；GET 全端点对 mloop.db 的 mtime 无改变——`ast` 扫描+前后 mtime 对比断言。
- AC-M3-2 Claude Code 插件实装：插件安装后 `/mloop` 入口、skills 分发、MCP should_run/goal_status/ledger_tail 三只读工具可用——宿主内冒烟记录。
- AC-M3-3 MCP 无写接口：MCP server 暴露工具列表恰好 3 个只读工具——tools 列表断言。
- AC-M3-4 Codex CLI 接入：goal_status 查询与 should_run 决策在 Codex 会话内可用——冒烟记录。
- AC-M3-5 自校准台账：评审器 predicted-vs-realized 台账在 ≥5 轮迭代后可复算 hit-rate——示例运行台账断言。

### 里程碑 M4（硬化与闭环清偿；2027-01-01 用户指令新增，范围=已追认承接清单全量清偿，见 D-17）

- AC-M4-1 看板加固：do_GET 兜底网（未分类异常→500 JSON，与 mcp -32603 对称）+ handler 连接超时 + 405 排空对 >1MB/chunked 的安全处置；损坏只读文件时对应 GET 仍返回 JSON 响应（测试注入）。
- AC-M4-2 心跳线程加固：LeaseHeartbeat 线程内 Store 构造/首连失败不得静默死亡——重试并在耗尽时置 lost+audit 行；测试模拟构造失败断言 lost 置位。
- AC-M4-3 denylist 大小写：首规则目录比对在 Windows 语义下 normcase（裸目录模式拦 `SECRETS/` 形态）；新增 case 用例。
- AC-M4-4 审计行补齐：`goal delete` 与 `eval freeze` 各写 audit.jsonl（action=goal_delete/eval_freeze，含目标 id）+测试钉（AC-G-3 清偿）。
- AC-M4-5 wrapup 容错：收尾轮 ModelCallError 捕获→crash 台账行+exit 2（X1 口径一致）；测试收尾轮 provider 故障。
- AC-M4-6 traversal 批：read_ledger 读侧 sanitize+单段校验；compare 报告文件名 assert_no_path_traversal；check/freeze/repair/goal new --eval 的 eval_id 前置 slug 校验；eval new 非法 id 不留半成品目录。
- AC-M4-7 口径批：trial_id/approval_id 改 UUIDv7（spec 5.2 对齐）；ledger 追加 fsync+iter 单调校验；工具循环 interrupt 返回时为 assistant tool_use 补配对 tool_result；anthropic 流式解析 message_start 取 input_tokens；tests os.chdir 全量改 monkeypatch.chdir。
- AC-M4-8 F1.7 接线：AgentLoop 阈值触发 Compactor；middle 段工具结果以占位符保留不丢弃；测试超阈值触发+占位存在。
- AC-M4-9 mloop.toml 消费方：quota/超时/熔断阈值三层覆盖（CLI > toml > 默认 5.4）读取实现；测试 toml 覆盖生效。
- AC-M4-10 report_only 收尾边：CLI 提供人裁定收尾（report_only→done）；测试闭环。
- AC-M4-11 MLOOP_LIVE_MODEL 开关：环境变量未设时真实 provider 构造拒绝（保守门，D-6）；设 1 时经 MLOOP_LLM_CONFIG 外部凭证可用；开关门测试离线。
- AC-M4-12 智谱真冒烟：开关+外部凭证下对智谱端点真调用一次（完成式、极小 tokens），归档输出且全程无 key 形态（付费调用，D-6 授权范围）。
- AC-M4-13 judge adopt 政策文档：docs/judge-adopt-policy.md（第三方判据接入须声明执行语义+沙箱化设计要点）；integrations 两 README 启动形态表述与清单对齐。
- AC-M4-14 mcp 协议容忍级加固：initialize protocolVersion 不回显未知版本（未知→协商错误或按最新支持版应答）；JSON-RPC id 非 string/number/null 拒绝。
- AC-M4-15 零依赖哨兵扩面：src 全部子模块逐一 import 断言（fresh subprocess），第三方必红。

### 里程碑 M5（收尾包；2027-01-02 用户指令新增「将这剩下的五个考虑也做了」，见 D-18）

- AC-M5-1 init 四问引导（F-15 清偿）：TTY 下 `mloop init` 依次问四问（①改进什么 artifact 绑定 ②怎么算变好 信号类型 ③跑在哪 本地命令 ④预算上限），全部带推荐默认值、空回车即默认；答案落 mloop.toml（预算键与 M4 三层覆盖兼容）；非 TTY（管道/CI）保持现行为静默默认不提问；`--yes` 跳过提问；测试两形态。
- AC-M5-2 judge 沙箱可行子集：judge 子进程环境净化（最小 env 集）+ 工作区只读快照视图（judge 看到的 workspace 为临时副本，写不影响原工作区）+ 输出写独立目录；stdlib 不可行项（网络隔离）在 judge-adopt-policy.md 如实标注为已知边界；测试断言 judge 看到的 env 无敏感键、写指向副本。
- AC-M5-3 看板浏览器级验证：ego-browser 真机渲染（/、/healthz 或首页+关键数据端点），截图与读数归档（含 console 无错误断言）；pytest 层补看板 HTML 结构断言（关键元素/无外链脚本）。
- AC-M5-4 mcp 协议版本集演进：支持集补 2025-03-26（三版本），演进判据文档化（新版本入库条件：宿主生态采用+行为无 breaking）；测试伪版本仍回最新、三合法版本逐一回显。
- AC-M5-5 AV 环境隔离评估文档（升级判据点名的处置前置完成）：现排障层盘点（排除/重试/卫生三件）+隔离选项评估+复发时的执行序；flaky 台账互链。

### 里程碑 M6（信任补强包；2027-01-02 用户指令新增「可以」（批准实现后调研报告建议落点），见 D-19）

- AC-M6-1 同 id 重复工具调用归一：单个 assistant 响应内出现重复 tool_use id 时，同 id 同名同参（JSON 深等值）只执行一次、信封复用给全部重复项（每个 id 仍有配对 tool_result）；同 id 但名/参不一致→该组全部不 dispatch、统一收 error 信封（error_type=duplicate_tool_call_conflict），循环继续（模型可见错误可自愈）；零 LLM 判定、确定性；测试两形态（执行计数=1+双 result；零 dispatch+双 error 信封）。
- AC-M6-2 同错误 N 连击熔断：同一 run 调用内，连续同指纹工具错误（指纹=工具名+error_type+归一化错误文本前 200 字符；非同错即重置计数）达阈值（常量 TOOL_ERROR_FUSE_LIMIT=3）时：当前批剩余调用照常收信封（envelope-all 语义不变）、循环停止发起新 dispatch，按既有 crash 家族收尾（predict+revert 未评分写、ledger 行 decision=crash 且 change 文本注明 tool error fuse、calibration realized=crash 不计分、goal 置 pause_reason=tool_error_fuse、run 退出码 2）；阈值内恢复正常则计数重置不触发；测试：三连触发/异错重置/两连后成功重置三形态。
- AC-M6-3 judge「文件说了算，不信退出码」：judge 子进程退出码非零时先尝试解析 stdout verdict JSON——解析出合法 verdict 按其语义处置（SCORED/RUNTIME_FAILURE/UNSCORED 不变）；stdout 非合法 verdict 才判 EVALUATOR_ERROR 且 detail 含退出码；退出码 0 路径行为不变；测试三形态（非零+合法 verdict→评分；非零+垃圾→evaluator_error 含 exit 码；零+垃圾不变）。
- AC-M6-4 对比四级判定：compare 结论由 unclear 二值升级为四级 verdict_level——clear（CI 完全分离）/leaning（分离但含小样本警告）/too_close（CI 重叠）/no_evidence（任一侧零可评分）；`unclear` 字段保留为派生布尔（=too_close 或 no_evidence）不破坏既有消费面；四级各有独立 recommendation 文案；compare 退出码语义不变（0/1/2）；测试四级逐一可离线构造+unclear 派生一致性+报告文本含级别。
- AC-M6-5 用户自定义模板装载面：工作区 `<mloop_dir>/templates/*.json` 为用户模板目录，`goal new --template X` 解析顺序=工作区优先→包内兜底；用户模板过与包内同一的五要素机检（X13 家族），非法模板拒绝且报错含文件路径；同名时工作区覆盖包内（文档写明）；纯 json.loads 零代码执行（零依赖纪律不变）；配套 docs/loop-authoring.md（authoring rubric：五要素+反模式+checklist，als rubric 理念移植+用户向反模式节=补 M11 半吸收）；测试：工作区装载+覆盖包内+非法拒绝+包内模板不回退。

**全局红线验收**
- AC-G-1 运行时 import 面为零第三方（与 AC-M0-4 同源，每个里程碑 CI 复跑）。
- AC-G-2 全 CLI 命令 --json 输出与人类输出同源（同一数据两种渲染，快照测试）。
- AC-G-3 破坏性操作（goal delete/budget raise/eval freeze）全部二次确认+审计记录——交互测试断言。

## 8. 已确定 / 待确认

### 8.1 已确定（决策人=用户，日期 2026-12-31，依据=PRD Q 表）

| 项 | 决定 |
|---|---|
| 产品路线 | 案 B 核心自研+资产移植（Q-01） |
| 技术栈 | Python 3.12、SQLite、argparse、urllib、零运行时第三方依赖（Q-02） |
| 人力 | 单人全职，MVP 8-13 周（Q-03） |
| 宿主 | Claude Code 先行+Codex CLI（Q-04） |
| 默认参数 | 5.4 默认值表，单步超时 600s（Q-05） |
| 容器 runner | 不进 MVP（Q-06） |
| 命名 | MLoop，CLI 前缀 mloop（Q-07） |
| License | Apache-2.0（Q-08） |
| 商业化 | 纯开源首期（Q-09） |
| M1 场景 | 优化/实验（optimize-loop 锚定，Q-10） |
| 遥测 | 零遥测+可选匿名开关默认关（Q-11） |
| 质量事件 | PRD R1 评审 62 条发现已全部处理（qa/report-R1-*.md） |

### 8.2 决定登记（原待确认项已全部落定）

| 编号 | 事项 | 决定 | 确认人与日期 |
|---|---|---|---|
| D-1 | 代码仓库位置 | C:\fengjunhuii\mloop\mloop\（工作区内新建独立项目目录，独立 git 仓） | 用户，2027-01-01 |
| D-2 | `.mloop/` 存储布局与 mloop.toml | 本规格 5.1 | 用户追认，2027-01-01 |
| D-3 | 开工日期 | 规格确认后立即开工 M0 | 用户，2027-01-01 |
| D-4 | 看板端口与 token | 默认端口 7737、无 token（仅绑定回环地址）；M3 按此实装，如需改口 M3 开工前重议 | 用户（门 1 默认确认），2027-01-01 |
| D-5 | 独立复审通道形态 | 文档通道（工具生成复审 brief，用户新鲜会话执行回填；不内置第二 agent） | 用户追认，2027-01-01 |
| D-6 | 开发期真实模型调用 | 用户 2027-01-01 授权真实 LLM key（凭证文件 C:\fengjunhuii\mllm\llm_config.json，仓外；智谱优先）；AC 验收测试一律离线 FakeProvider，真实调用仅限开发期冒烟/行为验证：显式开关 MLOOP_LIVE_MODEL=1、key 只经参数/env/外部配置传入，永不入仓/入测试/入日志/入提交 | 用户（门 1），2027-01-01 |
| D-7 | audit.jsonl 存储登记 | `.mloop/audit.jsonl` 纳入 5.1 存储布局（破坏性/接管类操作审计行：goal delete/lease_force/approve/halt 等）；验收包 #8⑨ 报批项落地 | 用户（AskUserQuestion 按推荐收编），2027-01-01 |
| D-8 | 熔断计数口径 | crash/unscored 熔断计数=**连续尾**（对 goal 台账做尾扫描，跨 run 累计——drill2 三次独立 run [2,2,1] 实证该读法为实现语义；与 4.2 状态机及 X4 口径一致）；5.4 表中「生命周期累计」措辞按连续尾理解，实现不回改（2027-01-01 R-B 评审指出原括注「同一 run 内」偏窄，据实修正登记文本） | 用户（AskUserQuestion 按推荐收编），2027-01-01；依据=phase_03_notes.md F-04 + 行 3 门 2 R-B 复核 |
| D-9 | quota 口径 | quota 预算为 **per-run**（单次 run 的 budget/轮数/token 上限；M1 起既定声明 §2.2），非 goal 生命周期累计 | 用户（AskUserQuestion 按推荐收编），2027-01-01；依据=phase_03_notes.md F-07 |
| D-10 | 审批门粒度 | 审批门=**全局粒度**（任一 pending 审批阻塞整个 run 领取，宁严勿松；Storage API 保留 per-goal 能力不接线） | 用户（AskUserQuestion 按推荐收编），2027-01-01；依据=phase_03_notes.md F-08 |
| D-11 | pause_reason 枚举 | paused(provider_error/eval_invalid) 两形态暂不可达（实现偏安全侧：run 中段异常走 crash/熔断路径）；M3 看板接线时收敛枚举或移除，不在 M2 回改 | 用户（AskUserQuestion 按推荐收编），2027-01-01；依据=phase_03_notes.md F-14 |
| D-12 | 独立复审 brief 通道 | F3.2 的「工具生成复审 brief」在 M1-M2 以**过程文档通道**实现（docs/phases/phase_0N_review.md 先例；不内置第二 agent 原则不变）；产品化 `eval brief` 类命令列 M3 候选，不承诺 | 用户（AskUserQuestion 按推荐收编），2027-01-01；依据=phase_02_gate_review.md §2.3 两案权衡 |
| D-13 | 验收平台口径 | 用户本机无 Ubuntu 环境，裁定 **Windows 单平台为验收基准**：AC-M2-2（G3 计时）与 AC-M2-4（POSIX kill 腿）按 Windows 本地证据验收；CI 中的 ubuntu gate 作业与 POSIX 腿保留为**回归参考**（不作验收依据）；AC-M0-2 的「CI 双平台」按 workflow 双平台矩阵实跑绿判定（2027-01-01 windows+ubuntu gate 均 success） | 用户（AskUserQuestion waived），2027-01-01 |
| D-14 | 机器初审解析伪影口径 | 行 3（115455-a1）verdict 正文 **PASS 10/10** 被 runner 记 FAIL 系 AC 首列括注解析伪影（探针 tmp/verdict-parse-rw3-probe.*；同族第三次：行 2 #8④、行 1 rw1）——追认「FAIL=伪影、实质 PASS」口径；harness AC_ID_RE 已放宽为 `AC-(?:M\d+-)?\d+`（2027-01-01），重验 verdict 首列用裸 AC-n 编号防复发 | 用户（AskUserQuestion 按推荐收编），2027-01-01 |
| D-15 | 模板 termination 运行期接线 | F-10：模板 JSON 的 termination 字段保持声明性（缺要素拒载 X13 已钉），运行期接线列 **M3** 承接 | 用户（AskUserQuestion 按推荐收编），2027-01-01 |
| D-16 | M1 遗留功能项去向 | F-15（init 四问引导）、F-16（compare --last）列 **M3 候选**，不承诺必做；M3 任务包落盘时逐项判定收编或再延 | 用户（AskUserQuestion 按推荐收编），2027-01-01 |
| D-17 | M4 硬化与闭环清偿范围 | 用户 2027-01-01 指令「全流程的对 A/B/C 进行开发，直到完全闭环」：A=行 4 门 2 返工清单 5 条、B=行 3 移交 11 条登记项、C=可选/待人裁项（TTY n 腿与 CI g3 归档由交互会话先行闭合；真模型冒烟=AC-M4-11/12 智谱优先）。新增里程碑切片 §7 M4（AC-M4-1..15）并建行 5；F-16 compare --last 已于 M3 实装（cli.py:972-999） | 用户（本轮指令），2027-01-01 |
| D-18 | M5 收尾包范围 | 用户 2027-01-02 指令「将这剩下的五个考虑也做了」：F-15 init 四问（AC-M5-1）、judge 沙箱可行子集（AC-M5-2）、看板浏览器级验证（AC-M5-3，ego-browser 真机由交互会话执行）、mcp 版本集演进（AC-M5-4）、AV 隔离评估文档（AC-M5-5）。新增里程碑切片 §7 M5 并建行 6 | 用户（本轮指令），2027-01-02 |
| D-19 | M6 信任补强包范围 | 用户 2027-01-02「可以」批准 docs/research/mloop-improvement-survey-r1.md §3 建议落点：S1 同 id 重复工具调用归一（AC-M6-1）、S2 同错 N 连击熔断（AC-M6-2）、S3 judge parse-first（AC-M6-3）、S6 对比四级判定（AC-M6-4）、P1 自定义模板装载面+authoring rubric（AC-M6-5）；S4/S5/S7/P2/P3/L1-L3 留调研报告不立项。新增里程碑切片 §7 M6 并建行 7 | 用户（本轮指令），2027-01-02 |

## 9. 遗留与承接

| 现象 | 期望 | 去处 |
|---|---|---|
| 调研 E1-E6 可复现实验计划（benchmark 实测） | 各里程碑验收复用其方法口径 | E5→AC-M1 系列；E6→AC-M1-6；E1/E2/E3/E4→对应候选仓的对照实验，不阻塞 MLoop 实现，仅记录于调研报告 §6.2 |
| 实现中发现 PRD/规格未覆盖的盲区 | 记录现象+期望 | 小项→本规格 8.2 追加 D-编号；跨里程碑项→下一里程碑规格扩版；仅影响记录→docs/specs/mloop-log.md |
| PRD 叙事与本文实现口径冲突 | 以本文为准 | 冲突项记入 8.2 D-编号，PRD 不回改（保留历史） |
| M3 后 V2 方向（open-core、多租户） | 不在本规格 | 用户另行发起上游对齐 |
