# 验收包路径清单 — 行 2「M1 内核+评测门（AC-M1-1..7）」（每次收口覆盖）

风险级：**高**（判据=跨层数据结构[存储六表/冻结摘要]+安全面[guard G1 防作弊线]+新增 CLI 用户面）→ 全项出包。

| # | 项 | 路径 / 证据 | 状态 |
|---|---|---|---|
| 1 | 大纲行 2：⏳+证据链接+SHA | docs/plan/ROADMAP.md 行 2（SHA=本行收口提交，见该行 SHA 列） | ✅ |
| 2 | 阶段笔记（八节齐全） | docs/phases/phase_02_notes.md | ✅ |
| 3 | 三件套×2 通过输出 | tmp/gate-r5-run1.log、tmp/gate-r5-run2.log（pytest 216 passed + ruff clean + mypy clean ×2，2027-01-01，r5 收口轮；评审修复前 r3 读数 210 留档 tmp/gate-r3-run*.log）。注：gate_evidence.py 凭证协议本仓未启用（存量项目记 [W] 不打回）；失败凭证=logs/s004-smoke.log（r2 超时留下的返工依据，保留不复跑覆盖） | ✅ |
| 4 | 浏览器状态闭环四条 assert | N/A——本仓为 library/CLI 形态无 UI（八步裁剪声明见阶段笔记 §2/§3） | N/A |
| 5 | 在线冒烟证据 | 本仓无验证服（无端口常驻）；冒烟=profile.gate（scripts/gate.py，本地==CI 同一入口）×2 全绿（r5）+ AC-M1-7 六命令 Windows 本机实跑 14/14 退出码（r3：tmp/m1-cli-smoke-r3/；r5 收口复跑同读数：tmp/m1-cli-smoke-r5/run-six-commands.py + six-commands-r5.log，含 4 条拒绝路径） | ✅ |
| 6 | validation.unverified 清单 | ①AC-M1-7 CI 腿：GitHub 计费问题 blocked（大纲行 1 blocked_on；本地实跑为主证据，push 后随账单修复）②真实模型冒烟未发生（授权开关 MLOOP_LIVE_MODEL=1 在，非 AC 必需，离线证据已足）③GAP-1（r5 独立评审发现）：`eval check` 把冻结态静默降级回 valid 解除 X5 检测，规格状态机无此边——已知未修缺陷，列 M2 首修（docs/phases/phase_02_review.md），AC-M1-4 判据本体不受影响。前两条为环境性/可选性缺口，第三条为实现偏差已披露待修 | 非空，3 条已释明 |
| 7 | 本阶段 ADR 列表 | docs/adr/0001..0003（M0 建档）；本阶段实现级决策（keep/revert 基线语义、模板 Python 常量层、夹具 lint 豁免）记录于阶段笔记 §2，未升独立 ADR | ✅ |
| 8 | 验收裁定清单（人逐项裁） | 留追认时裁定：①AC-M1-1..7 逐条按阶段笔记「AC 对账」表核对（自验路径=重跑 `python scripts/gate.py` + `python -m pytest -q tests/acceptance`）②AC-M1-7 CI 腿 blocked_on 的接受与否 ③tmp/ 证据文件留仓或清理 ④机器初审记录口径：r4 verdict 正文为 PASS（docs/phases/phase_02_verdict.md），runner 因解析器 `AC-?\d+` 不认 `AC-M1-x` 命名而记 FAIL——属 harness 解析伪影，追认时请按 verdict 正文与 docs/phases/phase_02_review.md 裁定 | 留追认 |
| 9 | 黑盒复核记录 | 机器初审 verdict=docs/phases/phase_02_verdict.md（r1 FAIL 清单已闭合；r4 正文 PASS 7/7，被 runner 解析伪影记 FAIL，见 #8④）；独立评审正式记录=docs/phases/phase_02_review.md（r5 重建，未继承实现上下文，7/7 AC 实测 CONFIRMED、无假绿，结论 PASS with notes，GAP-1 披露见 #6③）；盲区清单以 verdict「盲区」节为准移交 | ✅ |

附：独立评审位（#10）正式记录=docs/phases/phase_02_review.md；mutation 三连读数 tmp/mutation-r2/（r2 五份）+ tmp/mutation-r3/（r3 两份），脚本与日志同处落盘。
