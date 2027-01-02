# 验收包路径清单 — 行 6「M5 收尾包（AC-M5-1..5）」（每次收口覆盖）

风险级：**高**（判据=跨层[接口面 mcp 协商集+评测核心 runner 沙箱+用户面 init TTY 交互]+安全面[judge env 净化形态]）→ 全项出包，#9 黑盒/#10 独立评审均实际执行（未减项）。执行链：run autopilot-20270102-110022 r1（TASK-1..3+EOL 修复，T4 截断于门禁）→ r2 续做（2027-01-02：T4 复跑收口/T5/T6 收口+独立评审 F-1..F-5 处置+修复回归）。

| # | 项 | 路径 / 证据 | 状态 |
|---|---|---|---|
| 1 | 大纲行 6：⏳+证据链接+SHA | docs/plan/ROADMAP.md 行 6（SHA=本轮收口提交；按授权 ⏳ 不翻 ✅，追认由人） | ✅ |
| 2 | 阶段笔记（八节齐全） | docs/phases/phase_06_notes.md（§1-§8+AC-M5 对账表 §9；§6 含读数链/冒烟/变异×5/独立评审记录全文；§7 踩坑 5 条+黑盒记录；§8 遗留 5 条含真机腿移交） | ✅ |
| 3 | 三件套×2 通过输出 | 收口双门禁同轮同树（**评审修复后的树**）**GATE-X2 达成：430 passed ×2**（run1 tmp/m5-t6-gate-run1.log=594s、run2 tmp/m5-t6-gate-r3-run2.log=587s，均 ruff+mypy 全绿+exit 0；两跑间被跟踪文件零改动）；过程链 418→425→427→428→430 见笔记 §6；凭证 .harness/gate-logs/gate.json（record+verify --require GREEN fresh exit 0）；截断过程件如实留档×2：修复前叫停半截 tmp/m5-t6-gate-run1-killed-partial.log、修复后 run2 首跑被 r2 超时杀于 pytest ~66% tmp/m5-t6-gate-run2.log | ✅ |
| 4 | 浏览器状态闭环四条 assert | N/A——library/CLI 形态无 Web 前端（同 phase_04/05 #4 口径）；AC-M5-3 执行者侧=pytest 结构契约双源断言（test_dashboard 2 条+served 逐字节）已绿；ego-browser 真机腿归交互会话（#8④） | N/A |
| 5 | 在线冒烟证据 | m3_smoke 17/17 exit 0（7737 真打 9 端点+MCP stdio 真握手三工具：T4 腿 tmp/m5-t4-m3smoke-r2-run1.log；T6 收口腿 tmp/m5-t6-smoke-m3-r3-run1.log）+m2_smoke 24/24 exit 0（T6 收口腿 tmp/m5-t6-smoke-m2-r3-run1.log）；脚本自管验证服生命周期（起/杀内聚，端口 7737=授权端口表内） | ✅ |
| 6 | validation.unverified 清单 | ①AC-M5-3 ego-browser 真机腿未跑——为何仍可验收：任务包 B3 明文分工「真机腿归交互会话 run 后执行」，执行者侧交付物=结构断言（已绿）+八步清单（已备），AC 收口形态=笔记 §9 如实标注；②judge 网络隔离未实现——stdlib 不可行为规格内明示边界（adopt-policy 已知边界节），非本轮 AC 缺口。其余全部有测试/归档证据 | 2 项披露 |
| 7 | 本阶段 ADR 列表 | 无新增 ADR（spec §8.2 决策登记 D-1..D-18 不变；实现级选型 6 条记录于笔记 §2——init 落盘形态/取消语义/沙箱子集边界/结构双源钉死/版本判据注释化/AV 照单执行文档） | ✅ |
| 8 | 验收裁定清单（人逐项裁，每件=裁定什么+自验路径） | ①**AC 逐条复核自验**：重跑 `python scripts/gate.py`（预期 430 passed+ruff+mypy）+`python -I scripts/m3_smoke.py`（预期 17/17）+`python -I scripts/m2_smoke.py`（预期 24/24），对照笔记 §9 对账表逐条 ②**评审修复追认**：F-1（快照 copytree OSError→EVALUATOR_ERROR 映射而非崩溃）与 F-2（清理耗尽 stderr 留痕）处置是否接受——自验=读 src/mloop/evals/runner.py 快照段+tests/test_judge_sandbox.py 末 2 条+tmp/mutation-m5-t6-snapmap-* 三连 ③**F-3 边界文档追认**：PYTHONPATH 不在沙箱白名单、judge import mloop 需已安装形态——自验=读 docs/judge-adopt-policy.md「已知边界」+`python -c "from mloop.evals.runner import judge_sandbox_env; print('PYTHONPATH' in judge_sandbox_env({'PYTHONPATH':'x'}))"`（预期 False） ④**AC-M5-3 真机腿裁定**：交互会话按 docs/phases/phase_06_browser-checklist.md 八步执行+截图归档（何时 run 由人排期） ⑤**mutation ×5 复核**：自验=读 tmp/mutation-m5-t{1,2,3,4,6}-* 十五件套（绿/红/绿）；可选复现=t6（runner.py 快照段 EVALUATOR_ERROR→RUNTIME_FAILURE 跑 test_judge_sandbox 应红）/t1（cli.py:236 恒假跑 test_init_wizard 应恰 7 红） ⑥**行收口追认**：本行 ⏳ 是否翻 ✅（自验=本包全部路径复核后裁定） ⑦**纪律门 R1 存量追认**：tests/test_safety.py:60/:74 两处 skipif（M4 TASK-3 引入、理由内嵌 D-13 引用、ubuntu CI 回归腿依赖）是否维持现状——自验=读 tmp/discipline-gate-m5-t6-r2.log+1193715+spec D-13 行 | 留追认（7 件） |
| 9 | 黑盒复核记录 | 执行者侧已做（笔记 §7 黑盒块：按 AC 可见行为逐条核+零盲区声明）；机器初审（独立验证会话，verdict→docs/phases/phase_06_verdict.md）收口后承接；F-4 形态偏差（B5 断言形态）已如实记录笔记 §6 | 执行侧完成 |
| 10 | 独立评审记录 | **已做（未减项）**：评审者=全新上下文子代理（未参与实现）；逐 TASK B1..B5 判定全达标；发现 F-1..F-5 三态+处置（F-1/F-2 已修+测试+变异、F-3 实证后文档化、F-4 记录不返工、F-5 笔误已改）；反模式清单 8 条对照+测试纪律抽查 3 断言+实跑 32 passed；全文=笔记 §6「独立评审记录」 | ✅ |
