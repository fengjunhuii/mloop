# 任务包：M2 控制面 + 资产（M2-control-plane-assets-tasks）

> REQUIRED：执行者走 dev-loop 八步迷你循环——每 TASK 步 2 实现→步 3 离线单测→步 4 门禁（`python scripts/gate.py`）→状态行当场回写；全包闭环后阶段级步 6/7/8。
> Goal：MLoop 确定性控制面（Goal 七态/todo/quota/审批/lease/kill switch/denylist）与资产库（六模板 JSON/台账/doctor）达到 AC-M2-1..10；含 M1 移交首修 GAP-1。
> Architecture：零运行时第三方依赖不变；控制面零 LLM 调用（should-run 纯确定性门）；模板迁 JSON 资产（包数据分发）；SQLite 权威 + settlement 幂等 + lease CAS 复用 M1 存储层。
> Tech Stack：Python 3.12 标准库（sqlite3/json/hashlib/fnmatch/argparse），dev 工具 pytest/ruff/mypy。
> 对账：规格估算 18-30 人日 → 取中值 24 人日 ÷ 16 TASK = 1.5 ≤ 1.5 ✓。
> 方案确认：规格门 1 已过（无人值守模式，规格不动）；TASK 顺序即依赖图，串行单任务执行。

## ITEM 清单（来自规格原文，22 条）

| ITEM | 类型 | 一句话描述 | AC |
|---|---|---|---|
| ITEM-1 | 修复 | GAP-1：eval check 对 frozen 未篡改 eval 不得降级 validity | （M1 移交首修） |
| ITEM-2 | 后端 | safety.yaml 硬 denylist 解析+匹配+max_files，命中即拒不可审批越过 | AC-M2-6 |
| ITEM-3 | 后端 | Goal 状态机表（§4.2 全部合法边）+流转守卫 | AC-M2-3 |
| ITEM-4 | 后端 | Todo 五态工作项（open/claimed/done/blocked/skipped） | — |
| ITEM-5 | 后端 | Quota should-run 确定性门（控制面零 LLM） | — |
| ITEM-6 | 后端 | approvals 队列 API：typed preview + 三选裁决（允许一次/拒绝/永远拒绝） | AC-M2-6/7 |
| ITEM-7 | CLI | approve list/show/y/n + 非 TTY 拒绝退出码 2 | AC-M2-7 |
| ITEM-8 | 后端 | halt/unhalt 全局 kill switch + run 中段停止领取 | AC-M2-1③/AC-M2-10 |
| ITEM-9 | 后端 | run 门控升级：draft→running、收尾 done、budget warn 降级 report-only、crash/unscored 熔断 3 次 | AC-M2-1①② |
| ITEM-10 | 后端 | 断点恢复 --resume：settlement 断点续跑、重复结算计费一次 | AC-M2-4 |
| ITEM-11 | CLI | budget show/raise（二次确认）、audit 导出 | — |
| ITEM-12 | CLI | doctor 健康评分 0-100 + top-3 行动 + 退出码 0/1/2 | AC-M2-9 |
| ITEM-13 | 资产 | 六模板迁 JSON（optimize-loop/auto-experiment/data-analysis/claim-verify/daily-triage/pr-babysitter），缺要素拒载 | AC-M2-8 |
| ITEM-14 | 测试 | lease 互斥双进程并发 run 用例 | AC-M2-5 |
| ITEM-15 | 测试 | G2 演练脚本三触发（预算必停/dry+熔断/kill switch ≤5s）三行 PASS | AC-M2-1/10 |
| ITEM-16 | 测试 | G3 计时脚本（干净 venv pip install→首份 compare 报告 ≤30min） | AC-M2-2 |
| ITEM-17 | 修复 | 修复尝试上限台账（默认 3 次，audit.jsonl 计改动尝试） | — |
| ITEM-18 | 后端 | 强杀进程检测与 lease 强制接管（--resume 路径，审计留痕） | AC-M2-4 |

## File Structure（全量 Create/Modify 清单）

```
NEW src/mloop/safety.py             NEW src/mloop/goals.py            NEW src/mloop/approvals.py
NEW src/mloop/doctor.py             NEW src/mloop/assets/templates/*.json（6 文件，包数据）
MOD src/mloop/assets/__init__.py    MOD src/mloop/cli.py              MOD src/mloop/storage.py
MOD src/mloop/evals/freeze.py（如需）DEL src/mloop/assets/optimize_loop.py（迁 JSON）
MOD pyproject.toml（package-data templates/*.json）
NEW tests/test_safety.py            NEW tests/test_goals.py           NEW tests/test_approvals.py
NEW tests/test_doctor.py            NEW tests/test_cli_m2.py          NEW tests/test_template_m2.py
NEW tests/acceptance/test_m2_drills.py（G2 三触发+kill switch 计时）
MOD tests/test_template.py（M1 模板测试迁 JSON 加载器，断言强度不降）
NEW scripts/g2_drill.py             NEW scripts/g3_timing.py
```

## Execution Strategy

串行单任务；依赖链：T1（GAP-1 独立）→T2（denylist）→T3（状态机）→T4（todo/quota）→T5→T6（审批）→T7（kill switch）→T8（run 门控汇总，依赖 T2/3/7）→T9（resume，依赖 T8）→T10（budget/audit CLI）→T11（doctor，依赖 T3/5）→T12（模板 JSON）→T13（lease 用例）→T14（G2 演练，依赖 T7/8）→T15（G3 计时）→T16（收口）。语义拼装点：「无人值守可控闭环」=T3+T7+T8+T14 拼装，由 T14 演练兜底；横切「控制面零 LLM」「零运行时依赖」由 test_zero_deps 每 TASK 门禁自动复验。

## TASK-1: GAP-1 修复——frozen eval check 不降级【状态：完成（r7 实现；tests/test_cli_m2.py gap1 三用例绿）】

- **A 背景**：M1 独立评审 GAP-1（docs/phases/phase_02_review.md）：`cmd_eval_check` 对冻结且未篡改的 eval 退出 0 并把 validity 由 frozen 写回 valid，静默解除 X5 篡改检测。规格 §4.2 Eval 状态机无 frozen→valid 边。列为本行首修。
- **B 验收**：B1 frozen+未篡改 eval 跑 `mloop eval check` → 退出 0、validity 保持 frozen（eval.json 与 DB 均不降级）；B2 随后篡改任务文件 → check 报 invalid 退出 1（X5 链保持）；B3 draft/invalid 路径行为不变。
- **C 必读**：src/mloop/cli.py:175-196（cmd_eval_check）；docs/phases/phase_02_review.md GAP-1 节。
- **D 改动**：MOD src/mloop/cli.py（cmd_eval_check 冻结分支不落 valid）；NEW tests/test_cli_m2.py（B1-B3 用例）。
- **E 内嵌摘录**：规格 §4.2「Eval：draft→valid（三检查过）→frozen（sign-off+摘要）；frozen→invalid（内容改动检测）；invalid→valid→frozen（受控修复后）」——无 frozen→valid 边。
- **F 顺序**：独立可先行。
- **G 验证**：`python -m pytest -q tests/test_cli_m2.py -k gap1` 全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-2: safety.yaml 硬 denylist 门【状态：完成（r7 实现；r9 F-09 严格解析补强——未知键/非法值 fail-closed；tests/test_safety.py 19 用例绿）】

- **A 背景**：F2.7——`.mloop/safety.yaml` 机读硬 denylist，命中即拒、不可审批越过（X6a）；max_files 限写文件数。这是审批门的前置检查（denylist 在前，审批在后）。
- **B 验收**：B1 解析 init 模板形态的 YAML 子集（denylist 列表 + max_files 标量）零第三方；B2 fnmatch 风格模式匹配（含 ** 与目录前缀）对相对路径判定；B3 命中返回结构化拒绝（GuardViolation 子类 DenylistViolation）；B4 max_files 超限同拒绝通道；B5 单测覆盖命中/未命中/越界路径/超 max_files 四形态（AC-M2-6 载体）。
- **C 必读**：src/mloop/cli.py SAFETY_YAML_TEMPLATE；src/mloop/evals/guard.py（写门先例）。
- **D 改动**：NEW src/mloop/safety.py（load_safety/denylist_hit/enforce_write_budget）；NEW tests/test_safety.py。
- **E 内嵌摘录**：规格 5.1「safety.yaml # 硬 denylist（路径模式列表 + max_files）」；X6a「命中硬 denylist：机械拒绝，不可审批越过」。
- **F 顺序**：前置 TASK-1。
- **G 验证**：test_safety.py 全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-3: Goal 状态机表与流转守卫【状态：完成（r7；tests/test_goals.py 表驱动 15 用例绿）】

- **A 背景**：AC-M2-3 要求七态全部合法边可达、非法流转被拒；M1 的 cmd_goal_lifecycle 无守卫（pause 对 done 目标也放行）。控制面的骨架。
- **B 验收**：B1 合法边表 = 规格 §4.2 全集（14 条边 + pause_reason 四值枚举）；B2 validate_transition 纯函数表驱动测试：全部合法边可达（多目标路径走遍七态）、非法流转（draft→done、paused→done、done→running、archived→任意等）抛错；B3 存储层 transition_goal 守卫生效；B4 CLI lifecycle 动作（pause/resume/unblock/archive）全部经守卫。
- **C 必读**：docs/specs/mloop.md §4.2；src/mloop/storage.py goals 节。
- **D 改动**：NEW src/mloop/goals.py（GOAL_TRANSITIONS/validate_transition/transition_goal/should_run（ITEM-5））；MOD src/mloop/storage.py（TRANSITION 守卫辅助）；MOD src/mloop/cli.py lifecycle。
- **E 内嵌摘录**：§4.2 Goal 全部合法流转边（14 条）；pause_reason=provider_error/kill_switch/manual/eval_invalid；三个「不可达终态组合为零」的断言载体=report_only→done、blocked→archived、blocked→running→done 三条收尾路径可达（不存在永久卡死状态）。
- **F 顺序**：前置 TASK-2。
- **G 验证**：test_goals.py 表驱动全绿（AC-M2-3 达成测试面）；gate PASSED。
- **H 阻塞**：无。

## TASK-4: Todo 五态与 quota 门【状态：完成（r7；test_goals.py todo/quota 节绿）】

- **A 背景**：F2.2/F2.3——todo 五态工作项与 per-goal quota 的确定性 should-run 门（控制面零 LLM 调用）。
- **B 验收**：B1 todos CRUD+五态流转（open→claimed→done；分支 blocked/skipped）存储 API；B2 claim CAS（两连接争抢恰一胜出）；B3 should_run(goal) 纯确定性判定：kill→lease→eval 绑定→quota budget_state→审批队列→status 六查，返回 (bool, reason)，零模型调用；B4 run 每 iteration 建一条 kind=iterate todo（claimed→done settlement_id 关联）。
- **C 必读**：docs/specs/mloop.md §5.2 todos 行、F2.3；src/mloop/storage.py。
- **D 改动**：MOD src/mloop/storage.py（todos API）；NEW src/mloop/goals.py should_run（并入 TASK-3 文件）；tests 并入 test_goals.py。
- **E 内嵌摘录**：todos 字段=todo_id/goal_id/kind(iterate|verify|report|approve)/title/status 五态/claimed_by/settlement_id；budget_state 三值 ok/warn(≥80%)/exhausted。
- **F 顺序**：前置 TASK-3。
- **G 验证**：test_goals.py todo/quota 节全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-5: approvals 队列 API（typed preview + 三选裁决）【状态：完成（r7 实现；r9 F-13 补 approve 类 todo 1:1；test_approvals.py 9 用例绿）】

- **A 背景**：F2.4/X6b——未命中 denylist 的危险动作进审批队列；三选=允许一次/拒绝/本 Goal 永远拒绝；schema 5.2 approvals 表已建（M1），补行为 API。
- **B 验收**：B1 request_approval 入队（typed preview JSON：action+goal+payload）；B2 decide 三选：approved（允许一次=该 preview 在下次 run 门阶段被应用一次后关闭）/denied/always_deny（(goal_id,action) 后续请求机械拒绝）；B3 always_deny 命中时 request_approval 直接拒绝不排队；B4 denylist 命中的动作在审批之前就被硬拒（审批不可越过——与 TASK-2 联动用例）。
- **C 必读**：docs/specs/mloop.md F2.4/X6a/X6b；src/mloop/storage.py approvals 表。
- **D 改动**：NEW src/mloop/approvals.py；MOD src/mloop/storage.py（approvals 查询/裁决 API）；tests/test_approvals.py。
- **E 内嵌摘录**：approvals 字段=approval_id/goal_id/action（M2 枚举 write_file/close_issue/merge_pr）/preview_payload(JSON)/decision(approved|denied|always_deny)/decided_by/decided_at。
- **F 顺序**：前置 TASK-2/3。
- **G 验证**：test_approvals.py 全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-6: approve CLI 与 TTY 门（AC-M2-7）【状态：完成（r7；非 TTY 腿机器绿；TTY 正路径=人工腿列验收包 #8；r9 F-12 y+--always 拒绝补钉）】

- **A 背景**：F2.4 用户面——approve list/show/y/n；y/n 仅交互式 TTY，非 TTY 拒绝退出码 2 且状态不变（X12）。
- **B 验收**：B1 四个子命令接通 TASK-5 API；B2 非 TTY stdin（管道）调 approve y → 退出码 2 且 decision 仍 NULL；B3 `n --always` 落 always_deny；B4 TTY 正路径（真实控制台三选裁决生效）=人工冒烟项，列入验收包 #8 人自验路径（无人值守轮不可自动化，如实标注）。
- **C 必读**：src/mloop/cli.py main 捕获结构；TASK-5 产物。
- **D 改动**：MOD src/mloop/cli.py（approve 命令组）；tests 并入 test_cli_m2.py（monkeypatch stdin.isatty）。
- **E 内嵌摘录**：AC-M2-7 原文——「非 TTY 路径（管道 stdin，isatty=False）调用 mloop approve y 退出码 2 且状态不变——双平台 CI 可测；TTY 正路径在 Windows 物理机手动冒烟一次并归档截图——两者合并判定通过」。
- **F 顺序**：前置 TASK-5。
- **G 验证**：test_cli_m2.py approve 节全绿；gate PASSED。
- **H 阻塞**：TTY 正路径人工腿（归验收包，不阻塞实现）。

## TASK-7: halt/unhalt 全局 kill switch 与 run 停止领取【状态：完成（r7；test_cli_m2 halt 节 + drills 三载体绿）】

- **A 背景**：F2.6——`mloop halt` 全停（≤5s 停止领取）、`mloop unhalt` 解除；与 Goal 级 pause/resume 严格区分；进行中迭代按单步 600s 收尾（X8）。
- **B 验收**：B1 halt 置 defaults 全局 kill_flag=1 + 全部现有 goal kill_flag=1 + audit 留痕；unhalt 反向；B2 新建 goal 继承全局 kill 态（halt 后 goal new → run 拒绝）；B3 run 每轮迭代前重读 kill 态，命中→停止领取：不再开始新迭代，Goal 转 paused(pause_reason=kill_switch)，输出 outcome=kill_switch；B4 迭代领取写 audit 时间戳（iteration_claim），供 AC-M2-10 读两行时间戳差。
- **C 必读**：src/mloop/cli.py cmd_run；src/mloop/storage.py set_kill_flag。
- **D 改动**：MOD src/mloop/storage.py（全局 flag+audit helper）；MOD src/mloop/cli.py（halt/unhalt 命令、cmd_run 中段检查）；tests 并入 test_cli_m2.py 与 test_goals.py。
- **E 内嵌摘录**：G2 口径「kill switch ≤5s 停止领取新迭代（进行中迭代按单步超时 600s 收尾）」；AC-M2-10「实测停止领取延迟 ≤5s（读台账两行时间戳差）」。
- **F 顺序**：前置 TASK-3。
- **G 验证**：halt/unhalt + 中段停止用例全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-8: run 门控升级（draft→running/收尾 done/warn 降级/双熔断）【状态：完成（r7；test_cli_m2 门控节绿；r9 F-05 dry 不再改状态/不落审批盘）】

- **A 背景**：规格 4.1 步 4 门序列与 4.2 状态边在 run 路径的完整化：draft→running（门过即转）、终止+收尾→done、budget warn≥80% 自动降级 report-only（F5.2）、连续 crash 3 次熔断（X4）、连续 unscored 3 次熔断（X9）。
- **B 验收**：B1 门过 → draft 转 running；自然终止（completed/budget_exhausted）→ running 转 done；B2 warn → running→report_only 停迭代（outcome=report_only）；B3 连续 crash 台账尾 ≥3 → running→blocked 停止消耗预算；B4 连续 unscored 尾 ≥3 → blocked（X9）；B5 熔断后 unblock 可恢复（合法边 blocked→running）。
- **C 必读**：docs/specs/mloop.md 4.1/4.2/F5.2/X4/X9；src/mloop/cli.py cmd_run。
- **D 改动**：MOD src/mloop/cli.py cmd_run；MOD src/mloop/goals.py（熔断尾扫描纯函数）；tests 并入 test_goals.py / test_cli_m2.py。
- **E 内嵌摘录**：默认参数（5.4）：crash 熔断=3（Goal 生命周期累计）、unscored 熔断=3、warn 阈值=80%。
- **F 顺序**：前置 TASK-2/3/7。
- **G 验证**：门控升级用例全绿（AC-M2-1①② 的机制面）；gate PASSED。
- **H 阻塞**：无。

## TASK-9: 断点恢复 --resume（AC-M2-4）【状态：完成（r8 taskkill 腿绿；r9 F-01 杀窗孤儿 trial 全新 rep 无分叉 + F-02 接管需持有者死亡/TTL 过期——test_resume.py 3 用例绿）】

- **A 背景**：F2.5/X7——强杀进程后 `mloop run --resume` 从 settlement 断点续、重复结算计费一次；M1 的 run 对 --resume 直接拒绝（未实现）。
- **B 验收**：B1 resume 计算 done_iterations（非 superseded trials 的 max rep+1）与已耗预算（rounds=已完迭代数、tokens=既有 trial 已知消耗和），从断点继续且台账 iter 单调不重复；B2 resume 遇 stale lease（强杀残留）→ 审计留痕的强制接管（X7 恢复凭据）；B3 settlement 幂等复验：同 settlement_id 重复回写恰一行（record_trial_settlement 既有语义保持）；B4 强杀→resume 双平台集成测试：Windows taskkill /F 腿本机实跑，POSIX kill -9 腿按平台跳过标记（CI 腿随行 1 计费 blocked）。
- **C 必读**：src/mloop/cli.py cmd_run（prior/resume 拒绝分支）；storage record_trial_settlement。
- **D 改动**：MOD src/mloop/cli.py cmd_run（resume 分支）；tests/test_resume.py（含子进程强杀用例，Windows 腿激活）。
- **E 内嵌摘录**：X7「进程被强杀：SQLite 事务保证一致；重启检测未完成迭代并给出恢复凭据；恢复=mloop run --resume」；AC-M2-4「强杀→重启 --resume 从 settlement 断点续、重复结算计费一次——双平台集成测试」。
- **F 顺序**：前置 TASK-8。
- **G 验证**：test_resume.py 全绿（Windows 腿实跑）；gate PASSED。
- **H 阻塞**：Ubuntu CI 腿随行 1（计费），不阻塞本地腿。

## TASK-10: budget 与 audit CLI【状态：完成（r7；test_cli_m2 budget/audit/repair-cap 节绿）】

- **A 背景**：5.3 表——`mloop budget show/raise`（raise 需二次确认；report_only→running 的 budget raise 边）、`mloop audit`（approvals+ledger 导出 JSON）。
- **B 验收**：B1 budget show 输出 goal 预算四元组+budget_state；B2 budget raise --yes 二次确认更新并执行 report_only→running 边（非 report_only 的 raise 只改额度）；无 --yes 拒绝退出 2；B3 audit 导出 {approvals, ledgers} JSON（--json 与人类同源）；B4 修复尝试上限台账：eval repair 第 4 次起拒绝（默认 3，audit.jsonl 计数，F5.2——与 crash 熔断为两个机制）。
- **C 必读**：docs/specs/mloop.md 5.3 表、F5.2。
- **D 改动**：MOD src/mloop/cli.py（budget/audit 命令、repair 计数）；tests 并入 test_cli_m2.py。
- **E 内嵌摘录**：「mloop budget show / raise | 预算 | raise 需二次确认」「mloop audit | 审计导出 | 从 approvals+ledger 导出 JSON」；修复尝试上限=3（5.4）。
- **F 顺序**：前置 TASK-3/5。
- **G 验证**：test_cli_m2.py budget/audit/repair-cap 节全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-11: doctor 健康评分（AC-M2-9）【状态：完成（r7；test_doctor.py 三档注入绿）】

- **A 背景**：F5.3——doctor 对工作区机检「是否适合交给 loop」，评分 0-100 + top-3 改进行动 + 退出码 0/1/2。
- **B 验收**：B1 检查集（.mloop 骨架/DB 可开/evals 有效性/goals 卡死态/审批积压/safety.yaml 在位/kill 开关态）带权重扣分；B2 输出 score + top-3 行动（按扣分排序）；B3 退出码三档：健康≥85 且无警告=0；有警告=1；阻断（无 .mloop/DB 损坏）=2；B4 AC-M2-9 三档注入夹具用例（健康=demo 流程工作区→0；警告注入→1；阻断注入→2）。
- **C 必读**：docs/specs/mloop.md F5.3；AC-M2-9 原文。
- **D 改动**：NEW src/mloop/doctor.py；MOD src/mloop/cli.py（doctor 命令）；NEW tests/test_doctor.py。
- **E 内嵌摘录**：「doctor 健康评分 0-100 + top-3 行动 | 0 健康/1 警告/2 阻断」。
- **F 顺序**：前置 TASK-3/5。
- **G 验证**：test_doctor.py 三档全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-12: 六模板 JSON 资产（AC-M2-8）【状态：完成（r7；test_template_m2.py 表驱动 + test_template.py 迁移不降）】

- **A 背景**：F4.1/F4.2——五要素模板规范 + 六模板迁 JSON 包数据（M1 为 Python 常量，M1 笔记预告 M2 迁移）；PRD 3.4 表给出六模板信号与终止。
- **B 验收**：B1 六 JSON（optimize-loop/auto-experiment/data-analysis/claim-verify/daily-triage/pr-babysitter）全量加载通过（表驱动）；B2 删除任一模板 termination 要素 → 拒载并报缺失要素名（X13）；B3 signal role/direction 校验保持（非法拒载）；B4 pyproject package-data 携带 templates/*.json，load_template 从包数据读取；optimize_loop.py 删除（迁移后无残留引用）；M1 test_template.py 迁移后断言强度不降（X13 拒载用例保留）。
- **C 必读**：PRD 3.4 六模板表（docs/prd/03-prd-mloop.md:255-262）；src/mloop/assets/__init__.py。
- **D 改动**：NEW src/mloop/assets/templates/*.json（6 文件）；MOD src/mloop/assets/__init__.py（JSON loader）；DEL src/mloop/assets/optimize_loop.py；MOD pyproject.toml；MOD tests/test_template.py；NEW tests/test_template_m2.py。
- **E 内嵌摘录**：PRD 3.4 表——optimize-loop：正确性 gate+metric(降)，plateau(3)或 budget(8)；auto-experiment：单标量 metric+基线对照，budget 或 threshold；data-analysis：finding 复现+效应量，无新 verified finding 或 budget；claim-verify：claim 状态，全部 verified 或 budget；daily-triage：事项清单 report-only 起步，每日一次；pr-babysitter：CI/review 状态，合并或放弃。
- **F 顺序**：独立（依赖 TASK-1 完成后任意时点）。
- **G 验证**：test_template_m2.py + test_template.py 全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-13: lease 互斥双进程用例（AC-M2-5）【状态：完成（r8 重叠证明版 10/10 连过 tmp/lease-race-r8/；r9 F-02 后复绿）】

- **A 背景**：X10/AC-M2-5——同 Goal 双进程并发 run，恰一个成功、另一个以 lease 冲突退出码 2 退出；M1 已有 acquire_lease CAS 与 run 拒绝分支，缺双进程级证明。
- **B 验收**：B1 双 `mloop run --termination dry` 子进程同起，轮询至恰一个退出：恰一 exit 0、另一 exit 2 且消息含 lease 冲突；B2 用例可重复（3 次内稳定）。
- **C 必读**：src/mloop/cli.py cmd_run 门序列（kill→eval→status→lease）。
- **D 改动**：NEW tests/test_lease_race.py（子进程双起）。
- **E 内嵌摘录**：AC-M2-5「双起用例断言（两进程同起，轮询至恰一个退出）」。
- **F 顺序**：前置 TASK-8（dry 路径经新门序列）。
- **G 验证**：test_lease_race.py 全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-14: G2 演练脚本三触发（AC-M2-1 + AC-M2-10）【状态：完成（r8 实跑三 PASS tmp/g2-drill-r8/；r9 drill3 改走 mloop halt CLI 入口后复跑 r9 归档）】

- **A 背景**：G2 验收——无人值守 8h 演练脚本依次触发①预算耗尽必停②终止条件生效（dry+熔断）③kill switch ≤5s 停止领取，三项留痕入台账，演练脚本输出三行 PASS；8h 场景用缩小预算等价触发（机制相同，时长缩放，脚本内声明缩放比）。
- **B 验收**：B1 演练①：budget 缩至 2 轮 + 慢速 FakeProvider → run 终止 outcome=budget_exhausted，台账留痕；B2 演练②：dry 终止 0 迭代 + crash 熔断（恒败模型连续 3 crash → blocked）留痕；B3 演练③：后台线程跑迭代、主线程 halt → 读 audit 两行时间戳差（halt vs 最后一次 iteration_claim）≤5s；B4 脚本输出三行 `PASS` + 全程日志落盘 tmp/（含轮次文件名，不复跑覆盖）。
- **C 必读**：TASK-7/8 产物；docs/specs/mloop.md G2/AC-M2-1/AC-M2-10。
- **D 改动**：NEW scripts/g2_drill.py（独立演练脚本，cmd_run 路径+FakeProvider 注入，离线零网络）；tests/acceptance/test_m2_drills.py（同机制的 pytest 载体，防回归）。
- **E 内嵌摘录**：AC-M2-1「无人值守 8h 演练脚本依次触发①②③，三项留痕入台账——演练脚本输出三行 PASS」；AC-M2-10「实测停止领取延迟 ≤5s（读台账两行时间戳差）——演练记录归档」。
- **F 顺序**：前置 TASK-7/8。
- **G 验证**：脚本实跑三行 PASS 日志落盘；test_m2_drills.py 全绿；gate PASSED。
- **H 阻塞**：无。

## TASK-15: G3 计时脚本（AC-M2-2）【状态：完成（r8 Windows 读数 15.9s tmp/g3-timing-r8/；Ubuntu CI 腿随行 1 blocked；r9 复跑归档）】

- **A 背景**：G3——干净环境从 pip install 到第一份 compare 报告 ≤30 分钟；Windows 物理机 + Ubuntu CI 各一次，计时脚本输出两行读数。
- **B 验收**：B1 scripts/g3_timing.py：干净 venv → pip install（wheelhouse 离线回退）→ init→eval→freeze→goal→run→compare 计时，输出单行读数（秒/是否≤30min）；B2 Windows 物理机实跑一次（模型路径按 D-6：离线 FakeProvider 注入计数——G3 计口径为安装+构建+首报告链路耗时）；B3 Ubuntu CI 腿随行 1 计费 blocked_on（与 AC-M1-7 同因，如实登记不冒充）。
- **C 必读**：pyproject 打包配置；AC-M1-6 demo 流程。
- **D 改动**：NEW scripts/g3_timing.py；证据落盘 tmp/g3-timing-r7/。
- **E 内嵌摘录**：AC-M2-2「Windows 物理机干净环境与 Ubuntu CI 干净环境各一次，从 pip install 到第一份 compare 报告 ≤30 分钟——计时脚本输出两行读数」。
- **F 顺序**：前置 TASK-8（compare 链路可用）。
- **G 验证**：Windows 读数落盘；脚本退出码 0（≤30min）。
- **H 阻塞**：Ubuntu CI 腿随行 1。

## TASK-16: 阶段收口【状态：完成（r9——评审修复收口：门禁×2/冒烟/独立评审+黑盒处置/验收包；提交由交互会话代落=d7434c2）】

- 门禁×2（同轮同树）、冒烟（run_smoke 升级为 M2 命令面实跑）、mutation 抽查 ≥2 关键断言（denylist 恒真变异/kill-switch 恒假变异，三连读数落 tmp/mutation-r7/）、阶段笔记八节（docs/phases/phase_03_notes.md）、验收包 9 项路径清单（docs/phases/phase_03_package.md）、ROADMAP 行 3 回写 ⏳+证据+SHA+摘「←当前」（不翻 ✅）、白名单提交。

## TASK-17: 行 2 门 2 承接首修消化（r10，autopilot-20270101-045934）【状态：完成（门禁×2 连绿 312 passed；冒烟 24/24；G2 三 PASS stop_delta=0.46s；G3 17.3s；mutation×2 三连读数 tmp/mutation-r10-*.log）】

- **① GAP-1 验证**（r7 已实现，r10 复验）：tests/test_cli_m2.py gap1 三用例 3 passed（frozen check 不降级/篡改后 invalid/draft 路径不变）。
- **② 防植入自证空转修复**（承接 2，R-A 发现 2）：storage.py `Store(evidence_root=…)` 武装 store 边界独立复检——scored trial 落库前必须在 runs 树上找到哈希匹配的 runner 证据文件（insert_trial 与 record_trial_settlement 两个写入口，幂等回放不复查）；cmd_run 以 `runs` 武装传入；cmd_run 内 validate 提前（known 集合=trial_digests|iter_digests，先验后登记自身 digest，消灭 add-then-validate 自证）；G1 组合路径 v23-v26 四用例（直写 Store 植入伪 digest 拒/有 digest 无文件拒/runner 真证据放行控制组/task_id 穿越直写拒）。mutation M1：比较符翻转→控制组红→还原绿（tmp/mutation-r10-m1-*.log）。
- **③ lease 续约修复**（承接 3 余项，R-A 发现 3；F-02/F-06 已由 r9 修）：storage.py `renew_lease`（owner 匹配 CAS 续约）；goals.py `LeaseHeartbeat`（独立连接后台线程，interval=ttl/3，CAS False 才判 lost、sqlite3.Error 下一 tick 重试）；cli.py cmd_run 持租即起心跳、每迭代边界查 lost→审计 lease_lost→outcome=lease_lost 退出码 2、finally 停线程；合法长跑（judge 串行>TTL）不再开双写者窗。mutation M2：renew 去 owner 匹配→forced-takeover 用例红→还原绿（tmp/mutation-r10-m2-*.log）。用例：续约保活 2.5×TTL+竞争者拿不到/强制接管被感知/续约 CAS 语义/run lost 接线（exit 2+audit+零 trial）。
- **④ task_id 路径穿越修复**（承接 4，R-A 发现 4）：model.py `TASK_ID_PATTERN`（与 eval_id 同规格 ^[a-z0-9-]{3,40}$），load_task 对声明值与 stem 回退都校验，违规 EvalValidationError；judge argv 与证据写盘路径的穿越入口在加载面封死；用例：穿越/绝对路径/特殊字符/长度界/stem 回退；store 复检侧对直写 scored trial 复用 assert_no_path_traversal（v26）。
- 验证读数（r10，最终树）：`python scripts/gate.py` ×2 连绿（tmp/gate-r10-run3.log、gate-r10-run4.log，312 passed+ruff[src tests scripts]+mypy）；过程读数留档 run1=2 失败（ruff C417+heartbeat 测试在途续约竞态——修正后绿）、run2=311 passed 1 失败（heartbeat 过期断言窗口不足，改轮询截止）；discipline_gate 81 文件零违规；doc_drift 两项形态误配维持笔记 §7.8 缓办声明；冒烟 24/24（tmp/m2-smoke-r10-console-r1.log）；G2 三 PASS（tmp/g2-drill-r10-console-r1.log+归档 tmp/g2-drill-run/g2-drill-20270101-052751.log）；G3 17.3s（tmp/g3-timing-r10-console-r1.log+归档 tmp/g3-timing-run/g3-timing-20270101-052808.log）。

## 覆盖对账

ITEM 18/18 全落 TASK（ITEM-3/5→T3/T4 同文件；ITEM-17→T10）。TASK 顺序 1→2→…→16。动线「无人值守可控闭环」路径=T3→T7→T8→T14，拼装点=T14；横切（控制面零 LLM/零运行时依赖/密钥纪律）由 gate 与 test_zero_deps 每 TASK 自动复验。Plan Self-Review：覆盖 ✓ / 控制面共享存储单包串行 ✓ / 歧义已按规格裁决（report-only 执行模式缓 M3，模板 termination 编码按 PRD 3.4 表）✓ / 默认行为保留（settlement 幂等/退出码/X13 拒载有测试钉）✓ / 拼装沿依赖图可通 ✓。

## 遗留与承接（行 2 门 2 委托专家评审移交，2027-01-01；记录=docs/phases/phase_02_gate_review.md）

> 优先级规则：【首修】=本行收口前必做（安全/契约正确性）；【顺手】=行内顺手项；【缓办】=登记去 M3 或报用户；【待裁定】=M2 收口时报用户。

1. 【首修·r10 已验证】（=ITEM-1/TASK-1）GAP-1：frozen eval check 静默降级 valid——r7 实现，r10 复验 gap1 三用例绿。
2. 【首修·r10 已修】防植入校验自证空转：store 边界独立复检（evidence_root 武装）+ cmd_run 校验提前 + G1 组合路径 v23-v26（TASK-17②）。compare 读侧未另加复检（处方「Store/读侧至少一处」取 Store 侧；读侧残留=直改 DB 的已植入行不被 compare 拒——记验收包披露）。
3. 【首修·r10 已修】lease 续约与强制接管审计失真：renew_lease+LeaseHeartbeat+run lost 接线（TASK-17③）；审计失真与 --force 旗标已由 r9 F-02/F-06 修；长跑续约由心跳用例覆盖，双进程 race 用例既有。
4. 【首修·r10 已修】task_id 路径穿越：TASK_ID_PATTERN 加载面白名单 + store 复检侧 traversal 断言（TASK-17④）。
5. 【顺手】judge 执行 agent 代码的防作弊盲区（demo judge exec_module 工作区文件，恒真 __eq__ 即满分）：M2 最小处置=文档化 adopt 政策（第三方判据须声明执行语义）+ g2/g3 演练不变；judge 沙箱化设计列 M3（R-A 发现 5，设计级）。
6. 【顺手】F1.7 接线：compaction.py 零调用点（loop.py 无 compact），长循环永不压缩；且 _summarize 丢 middle 段工具结果（只取 TextPart）。修法：AgentLoop/cmd_run 接阈值压缩 + 摘要含工具结果占位。R-C-4/R-A-18。
7. 【顺手】wrapup 轮 ModelCallError 未捕获（裸 traceback 退 1、无 crash 台账行）vs 口径「crash 退 2 记台账」。R-A-6。
8. 【顺手】traversal 批：compare 报告文件名内插（cli.py:670）、read_ledger 裸拼（storage.py:410-412）、check/freeze/repair/goal new --eval 的 eval_id 未过 slug 校验（cli.py:177,201-202,226-227,249-251）、eval new 非法 id 留半成品目录（165-171）。R-A-7/8/15/16。
9. 【顺手】口径批：summary 轮 tie 记 unscored 但 signal_value 有效（与 X9 冲突，M2 熔断会误计）（R-A-9）；trial_id uuid4 vs 规格 5.2 UUIDv7（R-A-14）；ledger 无锁/无 fsync/无 iter 单调校验（R-A-12）；audit open() 未关句柄（R-A-20）；interrupt 后 tool_use 无配对 tool_result（loop.py:222-231，R-A-21）；anthropic 流式 input_tokens 恒 0（R-A-19）；ModelCallError 401/403 补指引（R-C-11）；tests 裸 os.chdir 改 monkeypatch.chdir（R-B-6）；v15 宽匹配收窄（R-B-8）。
10. 【顺手】mloop.toml 零读取点（F2.3 quota 覆盖消费方）——M2 实现 quota 时接线。R-C-12。
11. 【缓办→文档回填批（本行收口提交内做）】README Status/里程碑表刷新（R-C-3）；规格 §1 锚点刷新（R-C-8）；规格 §5.1 补 audit.jsonl 登记（拟 D-7，待用户追认）（R-C-7）；规格「14 命令」算术口径统一（R-C-10）；docs/README.md api_contract 行修正（R-C-9）；tmp/ 过程证据入库（本次提交已随包落盘：gate-r5/r8/r9 日志、m1/m2-cli-smoke、mutation-r2/r3/r8/r9、g2-drill、g3-timing、doc-drift、gap1-verify 复现沙箱）。
12. 【待裁定】F3.2（D-5）独立复审 brief「工具生成」零实现：两案——(a) 实现 `eval brief` 类命令（产品化）；(b) 规格改口径为过程通道（M1 已以 phase_02_review.md 文档方式运转）。M2 收口报用户裁定，默认 (b)（与本仓 D-5 原意「文档通道」一致）。R-B-2。
13. 【登记】CI 远端腿（AC-M0-2/AC-M1-7/AC-M2-2 Ubuntu 腿）随行 1 blocked_on（GitHub 计费）；账单修复后统一复跑。R-B-4。
