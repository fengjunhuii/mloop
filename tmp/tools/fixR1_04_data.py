from prd_tools import Part

p = Part("04", guard="judge_pending")

# C测5/B技8: 6.1 前言（星号脚注 + per-goal 声明）
p.sub("存储：SQLite（权威状态）+ 文件台账（JSONL，append-only）。以下字段规范为规划级口径，M1 详设时允许增补非破坏性字段 `[推断]`。",
      "存储：SQLite（权威状态）+ 文件台账（JSONL，append-only）。以下字段规范为规划级口径，M1 详设时允许增补非破坏性字段 `[推断]`；标 `*` 的必填为条件必填，规则见行内说明。首版预算仅 per-goal（无全局预算池），多 Goal 并行调度属后续里程碑详设范围。")

# C技1: pause 原因字段
p.sub("| kill_flag | INTEGER 0/1 | 是 | 0 | 1=kill switch 生效 |\n| created_at / updated_at | INTEGER unix | 是 | 自动 | — |",
      "| kill_flag | INTEGER 0/1 | 是 | 0 | 1=kill switch 生效 |\n| pause_reason | TEXT 枚举 | paused 时必填 | NULL | provider_error/kill_switch/manual/eval_invalid |\n| paused_at | INTEGER unix | paused 时必填 | NULL | — |\n| created_at / updated_at | INTEGER unix | 是 | 自动 | — |")

# A技5: report-only eval 豁免口径
p.sub("| eval_id | TEXT | 是* | — | *首次 keep 前必须绑定冻结 eval（硬门）；允许建 Goal 时暂空 |",
      "| eval_id | TEXT | 是* | — | *首次 keep 前必须绑定冻结 eval（硬门）；report-only Goal 免绑，但解锁行动权限（act）前必须绑定冻结 eval；允许建 Goal 时暂空 |")

# C测4: approve todo 对应关系
p.sub("| kind | TEXT 枚举 | 是 | `iterate` | iterate/verify/report/approve |",
      "| kind | TEXT 枚举 | 是 | `iterate` | iterate/verify/report/approve（approve 类 todo 与 approvals 表记录一一对应） |")

# B技6: trial 唯一约束+重跑语义
p.sub("| trial_id | TEXT UUIDv7 | 是 | 自动 | (eval_id, variant, task_id, rep) 唯一 |",
      "| trial_id | TEXT UUIDv7 | 是 | 自动 | (eval_id, variant, task_id, rep) 唯一；重跑=原行标 superseded + rep+1 新行（保审计） |")

# B技5: outcome 五态
p.sub("| outcome | TEXT 枚举 | 是 | — | scored/evaluator_error/runtime_failure/unscored（互斥，永不合并） |",
      "| outcome | TEXT 枚举 | 是 | — | scored/judge_pending/evaluator_error/runtime_failure/unscored 五态互斥、永不合并；judge 类判据未完成记 judge_pending，judge 花费单列累计 |")

# B技12: crash 成本记账
p.sub("| latency_ms / tokens_in / tokens_out | INTEGER | 是 | 0 | ≥0 |",
      "| latency_ms / tokens_in / tokens_out | INTEGER | 是 | 0 | ≥0；crash 行也记录已知消耗（护栏账/实际账分列） |")

# C测3: best_pointer 快照语义
p.sub("| best_pointer | INTEGER | 否 | NULL | 当前 best 迭代号（报告 best-not-last） |",
      "| best_pointer | INTEGER | 否 | NULL | 该行写入时的 best 迭代号快照（不回改历史行；报告 best-not-last） |")

# C技2/B技9/B测2: 状态机补边
p.sub("    running --> report_only: 预算 warn 降级（F5.2）\n    running --> done: 终止条件满足+收尾报告\n    paused --> running: resume\n    blocked --> running: unblock（人）\n    report_only --> running: budget raise（人）\n    done --> archived: goal archive\n    paused --> archived\n    done --> [*]",
      "    running --> report_only: 预算 warn 降级（F5.2）\n    running --> report_only: 模式性 report-only（运维类 Goal 常驻）\n    running --> blocked: eval invalid（X5）\n    running --> done: 终止条件满足+收尾报告\n    report_only --> running: budget raise（人）\n    report_only --> done: 人裁定收尾\n    report_only --> paused: 人工暂停\n    paused --> running: resume\n    blocked --> running: unblock（人）\n    blocked --> archived: 人裁定放弃\n    done --> archived: goal archive\n    paused --> archived\n    done --> [*]")

# B技3/C技6: eval repair 形态
p.sub("| `mloop eval new / adopt / check / freeze / repair` | 评测构建、接入、有效性检查、冻结、受控修复 | 同上 |",
      "| `mloop eval new / adopt / check / freeze / repair --reason <text>` | 评测构建、接入、有效性检查、冻结、受控修复 | 同上 |")

# B技3①/C技8: goal 族补 lease/delete
p.sub("| `mloop goal new / list / show / pause / resume / unblock / archive` | Goal 生命周期 | 同上 |",
      "| `mloop goal new / list / show / pause / resume / unblock / archive / delete（需二次确认）/ lease --force（审计留痕）` | Goal 生命周期 | 同上 |")

# B技3②/B用3: compare 补 --last 与寻址语法
p.sub("| `mloop compare <goal> <variantA> <variantB>` | 对比报告（含不清晰协议提示） | 0 / 1（不清晰或有回归）/ 2 |",
      "| `mloop compare <goal> <variantA> <variantB>`（goal 寻址 `goal:<id>`；`--last` 看最近一轮对比） | 对比报告（含不清晰协议提示） | 0 / 1（不清晰或有回归）/ 2 |")

# C技4: approve TTY 约束
p.sub("| `mloop approve list / show / y / n` | 审批队列操作 | 0 / 2 |",
      "| `mloop approve list / show / y / n`（y/n 仅交互式 TTY，非 TTY 拒绝） | 审批队列操作（人裁决由 TTY 机制保证） | 0 / 2 |")

# B技2: 全局闸改名 halt/unhalt 并区分
p.sub("| `mloop pause` | kill switch 总闸（全停） | 0 |\n| `mloop resume` | 解除 kill switch，恢复被暂停 Goal | 0 |",
      "| `mloop halt` | kill switch 总闸（全停；触发后 ≤5s 停止领取新迭代） | 0 |\n| `mloop unhalt` | 解除 kill switch（Goal 级恢复用 `mloop goal resume`，注意区分） | 0 |")

p.save()
