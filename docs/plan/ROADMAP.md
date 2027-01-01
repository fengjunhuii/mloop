# MLoop 开发大纲（程序级进度总账）

> 依据：docs/specs/mloop.md（已确认 2027-01-01）。状态记号：⬜ 未开始 / ⏳ 待验收 / ✅ 已验收。
> 备注 格由 dev-loop/dev-autopilot 回写（机器初审/人追认/blocked_on）；人日为估算。
> 历史文档：阶段笔记在 docs/phases/；任务包在 docs/tasks/。

| 行 | 阶段 | 状态 | 证据 | SHA | 备注 |
|---|---|---|---|---|---|
| 1 | M0 骨架（AC-M0-1..4） | ⏳ | docs/phases/phase_00_skeleton.md（§8 返工轮记录）；验收包 docs/phases/phase_01_package.md；机器初审 docs/phases/phase_01_verdict.md（2027-01-01 正文 PASS 4/4，runner 解析器不认 AC-M0-x 记 FAIL，见验收包 #8③）；gate PASSED ×2（tmp/gate-rw1-run1/3.log，run2 抖动留档）；冒烟 24/24（tmp/m0-smoke-rw1-console-r1.log）；CI run 53084212858 gate 双平台 success（AC-M0-2 passed，证据 tmp/ci-legs-m2a/）；M0 交付主体=根提交 8e67f0f | 57938ba | 人解除:2027-01-01 用户转 Public 仓解除计费阻塞；rw1 返工轮:2027-01-01 验收包补建+复验全绿（零代码改动），待机器重验+人追认; 机器初审:PASS 2027-01-01 步5 docs/phases/phase_01_verdict.md |
| 2 | M1 内核+评测门（AC-M1-1..7） | ✅ | docs/tasks/M1-kernel-eval-tasks.md（TASK-1..14 完成）；gate 216 passed ×2（tmp/gate-r5-run*.log）；六命令 14/14（tmp/m1-cli-smoke-r5/）；独立评审 docs/phases/phase_02_review.md（PASS with notes，GAP-1 列 M2 首修）；机器初审 r4 verdict 正文 PASS 7/7（docs/phases/phase_02_verdict.md；runner 解析器不认 AC-M1-x 记 FAIL，见验收包 #8④）；AC-M1-7 CI 腿随行 1 blocked_on | 1bff693 | 机器初审:PASS 2027-01-01 步10 docs/phases/phase_02_verdict.md; 人追认:2027-01-01（委托专家评审:docs/phases/phase_02_gate_review.md） |
| 3 | M2 控制面+资产（AC-M2-1..10） | ⏳ | docs/phases/phase_03_notes.md（八节，AC 对账 rw2 版）；验收包 docs/phases/phase_03_package.md；独立评审 docs/phases/phase_03_review.md+黑盒 docs/phases/phase_03_blackbox.md；机器初审 docs/phases/phase_03_verdict.md（2027-01-01 FAIL：7 PASS/3 BLOCKED）；gate 312 passed ×2（tmp/gate-r10-run3/4.log；rw2 复验两连绿 tmp/gate-rw2-run1/3.log，run2 台账抖动留档）；冒烟 24/24+G2 三 PASS stop_delta=0.46s+G3 17.3s（tmp/*r10*；rw2 冒烟复验 tmp/m2-smoke-rw2-console-r1.log）；任务包 TASK-1..17（承接首修 4 项 r10 落地） | 0c82755 | 无人值守收口（r7-r9 主体+r10 承接消化）；机器初审 FAIL→rw2 返工复核：3 BLOCKED 全外部阻塞、零代码改动——AC-M2-2 Ubuntu CI 腿+AC-M2-4 POSIX kill -9 腿 blocked_on:2027-01-01 随行 1 GitHub 计费（人修账单或转公开仓后 CI 补跑；本机无 WSL 发行版）；AC-M2-7 TTY 正路径人工腿待验收人真机冒烟+归档截图（验收包 #8⑧）；人解除:2027-01-01 三项BLOCKED闭合——AC-M2-2/4 按 D-13 Windows 单平台口径（CI run 53084212858 gate 双平台 success，证据 tmp/ci-legs-m2a/）；AC-M2-7 TTY 腿经用户『全自动执行后续任务』授权由交互会话于 isatty=True 控制台执行 decision=approved（转录 tmp/tty-leg-m2a/）——待机器重验 |
| 4 | M3 看板+宿主（AC-M3-1..5） | ⬜ | 规格切片=docs/specs/mloop.md §3.1 F6.2/F6.3/F4.4/F5.4 + §7 里程碑 M3 | — | 前置:M2；宿主实装冒烟需宿主环境，不可自动化处按 blocked_on 规则停 |
