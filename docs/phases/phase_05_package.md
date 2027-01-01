# 验收包路径清单 — 行 5「M4 硬化与闭环清偿（AC-M4-1..15）」（每次收口覆盖）

风险级：**高**（判据=安全面[denylist 大小写语义/traversal 五点位/mcp 协议容忍级]+跨层口径[UUIDv7/ledger fsync/熔断注入]+付费外部调用[AC-M4-12 智谱真冒烟，授权上限 20M tokens 实耗 13]+门禁面[零依赖哨兵扩面]）→ 全项出包。减项声明：#9 黑盒复核位与 #10 独立评审位本包未另行委托——本轮 16 TASK 中 12 条即行 4 门 2 返工清单与行 3 移交清单的**上游评审产物**（发现方=独立评审，见行 3/行 4 验收包），逐条修复后由 mutation 三连（×2 关键断言）与门禁/冒烟复验承接复核职能；如需对本轮新增面（T9 toml 消费方/T11 开关门/T14 协议容忍级）另做独立评审，属验收人裁定项（#8⑥）。

| # | 项 | 路径 / 证据 | 状态 |
|---|---|---|---|
| 1 | 大纲行 5：⏳+证据链接+SHA | docs/plan/ROADMAP.md 行 5（SHA=本轮收口提交，见该行 SHA 列；按授权 ⏳ 不翻 ✅） | ✅ |
| 2 | 阶段笔记（八节齐全） | docs/phases/phase_05_notes.md（§1-§8+AC-M4 对账表 §9；§6 含门禁读数链/冒烟/变异三连/付费冒烟纪律；§7 踩坑 6 条） | ✅ |
| 3 | 三件套×2 通过输出 | **收口双门禁同轮同树 407×2：tmp/gate-m4-t16-final-r2-run1.log、tmp/gate-m4-t16-final-r2-run3.log**（各 pytest 407 passed+ruff 全绿+mypy 40 文件 clean+gate PASSED exit 0×2；两连间一次后台时限截断如实留档 tmp/gate-m4-t16-final-r2-run2-killed-partial.log，树零变化）；过程读数链 T1..T15 见笔记 §6（每 TASK 一读数；T11 run1 截断留档=证据纪律样本）；凭证协议：本仓 .harness/gate-logs/gate.json 机制自 M3 起（phase_04 #3），本轮 runner 侧初审走同协议 | ✅ |
| 4 | 浏览器状态闭环四条 assert | N/A——library/CLI 形态无 Web 前端（同 phase_04 #4 口径：看板为 stdlib 内联 HTML，端点面由 test_dashboard+m3 冒烟承接；本轮零看板页面变更） | N/A |
| 5 | 在线冒烟证据 | ①m3 冒烟 17/17（tmp/m4-smoke-m3-r2-run1.log exit 0：7737 真打 9 端点+零写 mtime 门+MCP stdio 真握手三工具真数据——T14 协议变更后复验不回退）；②m2 冒烟 24/24（tmp/m4-smoke-m2-r2-run1.log exit 0）；③**AC-M4-12 付费真冒烟**（tmp/m4-live-smoke-r1.log：MLOOP_LIVE_MODEL=1+凭证提取→glm-4-flash complete() 13 tokens stop=END_TURN reply=OK；401 失败形态如实留档 tmp/m4-live-smoke-r1-attempt1-401.log；无 key 形态 grep 自检三文件全净；脚本 tmp/m4_live_smoke.py 留 tmp/） | ✅ |
| 6 | validation.unverified 清单 | 空（AC-M4-1..15 全部有测试/归档证据；唯一付费项 AC-M4-12 已实跑归档；judge 沙箱层=政策文档显式后续里程碑非本轮 AC；T9 混合态读数缺口已被收口双门禁全同树读数覆盖——详见笔记 §8） | 空 |
| 7 | 本阶段 ADR 列表 | 无新增 ADR（spec §8.2 决策登记 D-1..D-17 不变；实现级选型 12 条记录于笔记 §2——开关门位置/凭证提取选型/toml 键语义/收尾边形态/协议协商集/normcase/哨兵口径/F1.7 阈值/judge 政策口径/wrapup X1 一致化/审计最小形/traversal 单源） | ✅ |
| 8 | 验收裁定清单（人逐项裁，每件=裁定什么+自验路径） | ①**AC 逐条复核自验**：重跑 `python scripts/gate.py`（预期 407 passed）+`python -I scripts/m3_smoke.py`（预期 17/17）+`python -I scripts/m2_smoke.py`（预期 24/24），对照笔记 §9 对账表逐条②**付费冒烟追认**：13 tokens 智谱调用与 401 失败归档是否接受（自验=读 tmp/m4-live-smoke-r1.log+attempt1-401.log+tmp/m4_live_smoke.py；注意 fallback_keys[0] 已失效若人复跑需用 [1]）③**mutation 复核**：两处三连读数（自验=读 tmp/mutation-m4-t16-hblost-*/normcase-* 三件套；可选复现=还原 goals.py:262 恒假形态跑 test_lease_race 应红 / 还原 safety.py _normcase 恒等跑 test_safety 应红）④**MLOOP_LIVE_MODEL 开关门追认**：真实调用需显式开关的默认拒绝形态是否接受（自验=不设开关跑任一真实 provider 路径应 UsageError 拒绝；测试 tmp/gate-m4-t11-run2.log 403 含 3 条开关用例）⑤**mcp 版本协商集裁定**：支持集 {2024-11-05,2025-06-18} 与集外回最新版是否够用（自验=读 mcp.py 常量与 api_contract §2；如需新版本加入集合=一行常量改动）⑥**新增面独立评审裁定**：T9 toml 消费方/T11 开关门/T14 协议容忍级是否另行委托独立评审（减项声明见包首）⑦**judge 政策文档追认**：七项声明+沙箱六分项作为后续里程碑设计输入是否接受（自验=读 docs/judge-adopt-policy.md）⑧**行收口追认**：本行 ⏳ 是否翻 ✅（自验=本包全部路径复核后裁定） | 留追认（8 件） |
| 9 | 黑盒复核记录 | 本包减项（见包首减项声明）：本轮 12 TASK 为上游独立评审发现（行 3/行 4 验收包评审记录为复核起点）；新增三面（T9/T11/T14）若验收人裁另行评审→#8⑥ | 减项已声明 |
| 10 | 独立评审记录 | 本包减项（同上）：上游评审=行 4 门 2 R-A 清单与行 3 移交清单的产出方；本轮变异三连×2+门禁 15 读数链+双冒烟承接复验职能；#8⑥ 留人裁定 | 减项已声明 |
