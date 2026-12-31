# 验收包路径清单 — 行 3「M2 控制面+资产（AC-M2-1..10）」（每次收口覆盖）

风险级：**高**（判据=安全面[denylist/审批/lease/kill switch 控制面]+跨层数据结构[todos/approvals/lease PID 标签]+新增 CLI 用户面+门禁面[gate 纳 scripts]）→ 全项出包；独立评审位与黑盒复核位均已做。

| # | 项 | 路径 / 证据 | 状态 |
|---|---|---|---|
| 1 | 大纲行 3：⏳+证据链接+SHA | docs/plan/ROADMAP.md 行 3（SHA=本行收口提交，见该行 SHA 列） | ✅ |
| 2 | 阶段笔记（八节齐全） | docs/phases/phase_03_notes.md（§7.5=r9 复验读数；AC 对账表为 r9 版） | ✅ |
| 3 | 三件套×2 通过输出 | 最终树两连绿：tmp/gate-r9-run4.log、tmp/gate-r9-run5.log（pytest 300 passed + ruff check src tests scripts 全绿 + mypy clean，×2，2027-01-01）；过程读数留档：run1=1 失败（M1 用例钉旧 lease 行为，按规格 §5.3 对齐后绿，见笔记 §7.9）、run2/run3=299 passed（F-11 用例补入前树）；r8 基线 279（tmp/gate-r8-run*.log）。注：gate_evidence.py 凭证协议本仓未启用（存量项目记 [W] 不打回） | ✅ |
| 4 | 浏览器状态闭环四条 assert | N/A——本仓为 library/CLI 形态无 UI（八步裁剪声明见阶段笔记 §2/画像） | N/A |
| 5 | 在线冒烟证据 | 本仓无验证服（无端口常驻，授权端口 7737 未动用）；冒烟=①profile.gate ×2（#3）②M2 命令面实跑 24/24 退出码断言（r9：tmp/m2-smoke-r9-console-r1.log，含 lease --force 契约/y--always 拒绝/非 TTY 拒绝）③G2 三触发演练 exit 0（tmp/g2-drill-r9-console-r1.log + 归档 tmp/g2-drill-r9/）④G3 计时 exit 0（tmp/g3-timing-r9-console-r1.log + 归档 tmp/g3-timing-r9/） | ✅ |
| 6 | validation.unverified 清单 | ①AC-M2-2 Ubuntu CI 干净环境腿 + AC-M2-4 POSIX kill -9 CI 腿：随大纲行 1 GitHub 计费 blocked_on（本地 Windows 腿 16.9s/实跑为主证据）②AC-M2-7 TTY 正路径人工腿：真实控制台三选裁决+截图未发生（无人值守不可自动化，验收包 #8 人自验）③G3「干净环境」非严格（venv 带 system-site-packages 供离线构建，import 来源已钉死；黑盒盲区①）④resume 接管门 PID 复用残余风险（TTL 600s 界定，笔记 §2.11）⑤G2 为压缩时钟等价版（缩放声明笔记 §2.7）——均为环境性/声明性缺口并已逐条释明 | 非空，5 条已释明 |
| 7 | 本阶段 ADR 列表 | docs/adr/0001..0003（M0 建档）；本阶段实现级决策 16 条记录于阶段笔记 §2（控制面零 LLM/quota 口径/状态机唯一入口/denylist 前置/lease PID 活性/全新 rep/dry 零副作用/严格解析/approve todo 1:1/termination 声明性等），未升独立 ADR | ✅ |
| 8 | 验收裁定清单（人逐项裁，每件=裁定什么+自验路径） | **裁定 8 件**：①F-04 熔断口径：规格 §5.4「Goal 生命周期累计」vs X4/§4.2「连续 3 次」双口径冲突，实现取连续尾——裁口径，如改累计需规格定稿+两测试收敛（自验=读 docs/phases/phase_03_review.md F-04 + goals.py CRASH_CIRCUIT 注释）②F-07 quota per-run 口径：新 run 不读持久化 gauge 是否追认为 D-登记（自验=goals.py should_run docstring + review F-07）③F-08 审批门粒度：全局（现状，宁严）vs per-goal（Storage 已支持）——裁取舍（自验=review F-08 探针场景）④F-10 模板 termination：声明性现状（已文档化）vs goal new 烙默认/运行期接线——裁是否列 M3（自验=笔记 §2.15 + 模板 JSON termination 字段 vs cli.py run 旗标）⑤F-14 paused(provider_error/eval_invalid) 不可达形态：删枚举（规格变更）或保持预留——裁（自验=review F-14）⑥F-15/F-16（init 四问、compare --last）M1 遗留：随行 2 追认一并裁修期⑦AC 逐条对账：按阶段笔记 AC 表核对，特别复核 r9 修复后的 AC-M2-4/5（自验=重跑 `python scripts/gate.py` + `python -m pytest -q tests/test_resume.py tests/test_lease_race.py tests/acceptance` + 读 tmp/mutation-r9/ 三读数）⑧AC-M2-7 TTY 人工腿：真实控制台跑 `mloop approve y <id>`（有 pending 审批的仓）确认裁决生效并归档截图 | 留追认 |
| 9 | 黑盒复核记录 | docs/phases/phase_03_blackbox.md（r8，独立子代理，未读实现；7 CONFIRMED / 0 FAILED / 3 部分，盲区 8 条移交）；互补记录=docs/phases/phase_03_review.md（r8 独立评审，探针实跑证实黑盒未覆盖的 F-01/F-02，r9 修复后全套复绿——两记录互补关系见笔记 §7.12 r9 附注） | ✅ |

附（#10 独立评审位）：正式记录=docs/phases/phase_03_review.md（20 发现三态清单+反模式九类对照+测试纪律对照+§5.3 契约逐条核对+收尾两行）；r9 处置对照表=阶段笔记 §6（9 修复/4 待人裁/2 移交行 2/5 披露处置）；mutation 三连读数：tmp/mutation-r9/（F-01 resume rep 变异，基线绿/变异红/还原绿）+ tmp/mutation-r8/（denylist/killswitch 两组，检查函数 r9 未触碰故读数仍有效）。
