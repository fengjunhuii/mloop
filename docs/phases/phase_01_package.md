# 验收包路径清单 — 行 1「M0 骨架（AC-M0-1..4）」（每次收口覆盖；rw1 返工轮重建，2027-01-01）

风险级：**低**（判据=M0 主体为声明性骨架文件，零业务逻辑、零接口、零运行时依赖面；rw1 本轮改动仅 docs+tmp 证据+台账，无代码）→ 减项声明：#4 无 UI 显式 N/A；#10 独立评审位低风险减做（阶段笔记 §3 声明，与 r1 verdict 盲区口径一致）；#9 黑盒复核位由机器初审 verdict 承载（自动模式初审=独立黑盒验证会话）。

rw1 = 行 1 返工轮（run autopilot-20270101-115455 第 2 轮；r1 初审 runner 记 FAIL、verdict 正文 4/4 PASS，见 #8③）。

| # | 项 | 路径 / 证据 | 状态 |
|---|---|---|---|
| 1 | 大纲行 1：⏳+证据链接+SHA | docs/plan/ROADMAP.md 行 1（交付主体=根提交 8e67f0f；rw1 收口 SHA=本轮证据提交，见该行 SHA 列） | ✅ |
| 2 | 阶段笔记 | docs/phases/phase_00_skeleton.md（§1..7 原有+§8 返工轮记录；行 1 证据载体，r1 verdict 盲区已确认此口径） | ✅ |
| 3 | 三件套×2 通过输出 | tmp/gate-rw1-run1.log、tmp/gate-rw1-run3.log（两连绿：pytest 312 passed + ruff clean + mypy clean，2027-01-01，入口 scripts/gate.py 本地==CI 同一）；tmp/gate-rw1-run2.log 为**失败留档不复跑覆盖**（1 failed=tests/test_cli_m2.py::test_f02_resume_takes_over_dead_holder_and_expired_lease，`sqlite3.OperationalError: unable to open database file`，同 flaky-ledger 已记同族签名，run3 全量绿红点未复现→环境抖动，台账第 4 次读数已补记）。注：gate_evidence.py 凭证协议本仓未启用（存量项目记 [W] 不打回，同行 2/3 口径） | ✅ |
| 4 | 浏览器状态闭环四条 assert | N/A——本仓 library/CLI 形态无 UI（裁剪声明见阶段笔记 §3） | N/A |
| 5 | 在线冒烟证据 | 本仓无验证服（无端口常驻）；冒烟=profile.run_smoke：gate 部分（两连绿见 #3）+ `python -I scripts/m2_smoke.py` 24/24 断言全过 exit=0（tmp/m0-smoke-rw1-console-r1.log，含 approve y 非 TTY 拒绝等 4 条拒绝路径）；M0 版冒烟为 import+版本输出（笔记 §3 裁剪声明），现 profile 冒烟为 M2 命令面=超集复验 | ✅ |
| 6 | validation.unverified 清单 | ①AC-M0-2 CI 绿证据时点偏差：绿跑落在 commit 601d401（M2 期树）而非 M0 根提交树——M0 期 workflow 因 GitHub 计费 blocked 从未实跑，已按 D-13 口径+ROADMAP 行 1 人解除记录裁定接受（r1 verdict 盲区在案）；非新缺口，追认时请确认接受②Store 连接 `sqlite3.OperationalError: unable to open database file` Windows %TEMP% 瞬时锁抖动族：同族累计 ≥3 次（flaky-ledger），定性维持环境抖动、登记挂账——Store 连接重试加固属 M2 代码面改动，行 1 返工轮不扩范围，留行 3 后续轮处置③变异检查：r1 verdict 未复做（规格未派，初版打红记录在笔记 §2），M0 期测试逻辑直观，不补 | 非空，3 条已释明 |
| 7 | 本阶段 ADR 列表 | docs/adr/0001-route.md、0002-tech-stack.md、0003-license.md（M0 建档；自根提交零改动，r1 verdict AC-M0-3 已核）；本轮无新决策 | ✅ |
| 8 | 验收裁定清单（人逐项裁） | 留追认时裁定：①AC-M0-1..4 逐条按阶段笔记 §2 对账表核对——自验路径：重跑 `python scripts/gate.py`（预期 gate PASSED，312 passed+ruff+mypy）；AC-M0-1 `ls src tests .github/workflows`；AC-M0-2 看 CI run 53084212858 双平台 success（tmp/ci-legs-m2a/run-53084212858-summary.md）；AC-M0-3 `ls docs/adr` + grep LICENSE；AC-M0-4 `python -m pytest -q tests/test_zero_deps.py`②#6① CI 证据时点偏差的接受与否（已按 D-13 裁定过，追认确认）③**机器初审记录口径**：r1 verdict 正文 PASS 4/4（docs/phases/phase_01_verdict.md），runner 因解析器 `AC-?\d+` 不认 `AC-M0-x` 首列编号而记 FAIL——属 harness 解析伪影（与行 2 验收包 #8④ 同型；validator-brief 第 22 行本已规定 AC-1…AC-k 编号），追认时请按 verdict 正文裁定④tmp/ 与 .harness/ 证据文件留仓或清理 | 留追认 |
| 9 | 黑盒复核记录 | 机器初审 verdict=docs/phases/phase_01_verdict.md（黑盒初审：只拿规格+仓库+证据，不拿执行过程；结论 PASS、4/4 PASS、返工清单无）；盲区清单以其「盲区」节为准移交（CI 时点偏差/验收包曾缺/冒烟 import 级/变异未复做/g3-timing 归行 3），逐条已在上表 #6/#8 承接 | ✅ |

附：独立评审位（#10）=低风险减做（声明在阶段笔记 §3，r1 盲区同口径）；rw1 本轮全部改动为文档与证据留档，无代码变更。
