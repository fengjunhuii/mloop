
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
