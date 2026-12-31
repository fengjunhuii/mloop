# MLoop 开发大纲（程序级进度总账）

> 依据：docs/specs/mloop.md（已确认 2027-01-01）。状态记号：⬜ 未开始 / ⏳ 待验收 / ✅ 已验收。
> 备注 格由 dev-loop/dev-autopilot 回写（机器初审/人追认/blocked_on）；人日为估算。
> 历史文档：阶段笔记在 docs/phases/；任务包在 docs/tasks/。

| 行 | 阶段 | 状态 | 证据 | SHA | 备注 |
|---|---|---|---|---|---|
| 1 | M0 骨架（AC-M0-1..4） | ⏳ | docs/phases/phase_00_skeleton.md；gate PASSED 2027-01-01 | 8e67f0f | blocked_on:2027-01-01 AC-M0-2 CI 实跑被 GitHub 账号计费问题挡住（jobs 未启动；本地 gate 全绿；等用户修账单或转公开仓后 gh run rerun）; 「←当前」 |
| 2 | M1 内核+评测门（AC-M1-1..7） | ✅ | docs/tasks/M1-kernel-eval-tasks.md（TASK-1..14 完成）；gate 216 passed ×2（tmp/gate-r5-run*.log）；六命令 14/14（tmp/m1-cli-smoke-r5/）；独立评审 docs/phases/phase_02_review.md（PASS with notes，GAP-1 列 M2 首修）；机器初审 r4 verdict 正文 PASS 7/7（docs/phases/phase_02_verdict.md；runner 解析器不认 AC-M1-x 记 FAIL，见验收包 #8④）；AC-M1-7 CI 腿随行 1 blocked_on | 1bff693 | 机器初审:PASS 2027-01-01 步10 docs/phases/phase_02_verdict.md; 人追认:2027-01-01（委托专家评审:docs/phases/phase_02_gate_review.md） |
| 3 | M2 控制面+资产（AC-M2-1..10） | ⬜ | 规格切片=docs/specs/mloop.md §3.1 F2/F4/F5 + §7 里程碑 M2 | — | 前置:M1；任务包由执行者按规格与任务包模板先行落盘 |
| 4 | M3 看板+宿主（AC-M3-1..5） | ⬜ | 规格切片=docs/specs/mloop.md §3.1 F6.2/F6.3/F4.4/F5.4 + §7 里程碑 M3 | — | 前置:M2；宿主实装冒烟需宿主环境，不可自动化处按 blocked_on 规则停 |
