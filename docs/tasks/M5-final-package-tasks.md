# 任务包：M5 收尾包（M5-final-package-tasks）

> REQUIRED：执行者走 dev-loop 八步迷你循环——每 TASK 步 2 实现→步 3 离线单测→步 4 门禁（`python scripts/gate.py`）→状态行当场回写→白名单提交（每 TASK 一提交）；全包闭环后阶段级步 6/7/8。
> Goal：五个明示不做/待人裁项全部转正闭环（D-18），AC-M5-1..5 全绿。
> Architecture：零运行时第三方不变；init 四问只在 TTY 生效（脚本/CI 行为零变化）；judge 沙箱=stdlib 可行子集+不可行项如实文档化；MCP/dashboard 只读双门不回退。
> Tech Stack：Python 3.12 标准库（argparse/tomllib/tempfile/shutil/http.server），dev 工具 pytest/ruff/mypy。
> 对账：纯收尾轮，16 前例节奏；6 TASK 串行。
> 方案确认：范围=用户 2027-01-02 指令（D-18）；规格 §7 M5 切片已登记（本轮同批）。

## ITEM 清单（5+1）

| ITEM | 类型 | 一句话描述 | AC |
|---|---|---|---|
| ITEM-1 | 功能 | init 四问引导（TTY 提问/非 TTY 静默默认/答案落 mloop.toml） | AC-M5-1 |
| ITEM-2 | 硬化 | judge 沙箱可行子集（env 净化+只读快照+输出分离+不可行项标注） | AC-M5-2 |
| ITEM-3 | 测试 | 看板 HTML 结构断言+浏览器验证清单（真机腿归交互会话） | AC-M5-3 |
| ITEM-4 | 演进 | mcp 支持集补 2025-03-26+演进判据文档化 | AC-M5-4 |
| ITEM-5 | 文档 | AV 环境隔离评估文档（判据点名处置前置完成） | AC-M5-5 |
| ITEM-6 | 收口 | 阶段笔记 phase_06+验收包+ROADMAP ⏳ | — |

## TASK 清单

## TASK-1: init 四问引导【状态：待办】

- **A 背景**：F-15 清偿（D-16 再延→D-18 转正）。PRD 426 行定义四问：①改进什么（artifact 绑定）②怎么算变好（信号类型）③跑在哪（本地命令）④预算上限（默认保守 8 轮/200k，Q-05）。现状 init 静默生成骨架（cli.py init 段）。
- **B 验收**：B1 TTY（sys.stdin.isatty() 且无 --yes）依次四问，input() 空回车=推荐默认；①artifact 绑定→mloop.toml 注释/字段（形态自选，写明）②信号类型→默认 tests③③本地命令→确认提示（无选项，声明型）④预算→mloop.toml [runner] budget_rounds/budget_tokens（与 M4 三层覆盖兼容：CLI>toml>默认不变）；B2 非 TTY：静默默认零提问（现行为不变，全部现存 init 测试不回退）；B3 --yes 跳过提问；B4 Ctrl+C/EOFError→优雅退出不写半截骨架（或全部用默认完成——写明选型）；B5 测试：TTY 形态 monkeypatch input 序列（全回车=默认落盘；自定义预算=落盘值生效）+非 TTY 形态零提问。
- **C 必读**：cli.py init 段与 mloop.toml 写出段；config.py load_run_defaults（M4 TASK-9）；PRD 426 行四问定义；spec §5.4 默认值表。
- **D 改动**：src/mloop/cli.py（或新 init_wizard 段）；tests/test_cli_m2.py 或新 tests/test_init_wizard.py。
- **E 内嵌摘录**：Q-05 默认 8 轮/200k；D-16/D-18；「一路回车即可」。
- **F 顺序**：独立。
- **G 验证**：新用例绿+现存 init 测试零回退+gate 全绿。
- **H 阻塞**：无。

## TASK-2: judge 沙箱可行子集【状态：待办】

- **A 背景**：judge-adopt-policy.md「沙箱化设计要点（后续里程碑实现）」——D-18 转正。stdlib（Windows）可行子集=①环境净化 ②工作区只读快照视图 ③输出分离；网络隔离 stdlib 不可行（如实标注）。
- **B 验收**：B1 judge 子进程 env 净化：最小集（SYSTEMROOT/TEMP/TMP/PATH/PATHEXT/COMSPEC/PROCESSOR_*等系统必需），剥离敏感类键（含 *KEY*/*TOKEN*/*SECRET*/*CREDENTIALS* 形态与 MLOOP_* 全部），形态列表写明；B2 工作区快照：judge 执行前将 workspace 拷贝至临时快照目录（shutil.copytree），judge argv 指向快照——judge 写不落原工作区；B3 judge 产物（评分输出 stdout/JSON）路径不变（契约不破）；B4 adopt 政策文档补「已实现/不可行（网络隔离——stdlib 无进程级网络隔离，需宿主防火墙或容器，列后续）」两节；B5 测试：伪 judge 打印 os.environ 断言无敏感键/无 MLOOP_*；伪 judge 写文件断言落快照、原工作区 mtime/内容不变；超时杀进程行为不回退。
- **C 必读**：evals/runner.py judge spawn 段（:94-120 附近）；docs/judge-adopt-policy.md；evals 现有 scratch/overlay 语义（勿破坏）。
- **D 改动**：src/mloop/evals/runner.py；docs/judge-adopt-policy.md；tests/test_evals_runner.py 或新 tests/test_judge_sandbox.py。
- **E 内嵌摘录**：policy 六分项（进程隔离/文件系统边界/…）；X6a 语义不涉 judge（denylist 只约束 agent 工具——保持）；显式超时 600s 缺省不变。
- **F 顺序**：独立。
- **G 验证**：新用例绿+既有 eval 面（check/freeze/compare/e2e）零回退+gate 全绿。
- **H 阻塞**：无。

## TASK-3: 看板结构断言+浏览器验证清单【状态：待办】

- **A 背景**：AC-M3 盲区「看板页面 JS 无浏览器级断言（待人裁）」→D-18 裁：pytest 层结构断言（执行者）+ego-browser 真机腿（交互会话，run 后执行）。
- **B 验收**：B1 pytest：GET / 返回 HTML 含关键结构（`<html lang="zh">`、数据表格/卡片容器、`<script>` 恰内联 1 块、无外链 script src、无外链 css href——零外部依赖纪律）；B2 断言看板 JS 面向来源清单化（内联块的功能注释或文档化——fetch 端点集与 /api/ 白名单一致）；B3 产出「浏览器验证清单」docs/phases/phase_06_browser-checklist.md（URL 序/每步预期读数/console 检查项/截图归档位）供交互会话 ego-browser 照单执行。
- **C 必读**：dashboard.py HTML 模板段（:241-290 附近）；tests/test_dashboard.py 现有断言形态。
- **D 改动**：tests/test_dashboard.py；docs/phases/phase_06_browser-checklist.md。
- **E 内嵌摘录**：零外部依赖（无 CDN/外链）；GET-only 面。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-4: mcp 版本集演进【状态：待办】

- **A 背景**：AC-M4-14 支持集 ("2024-11-05","2025-06-18")；MCP 生态存在 2025-03-26 中间版本。
- **B 验收**：B1 支持集补 "2025-03-26"（三版本）；B2 集外仍回最新支持版；B3 演进判据文档化（mcp.py 注释或 adopt-policy 附录：新版本入库两条件=宿主生态采用+行为无 breaking）；B4 测试：三合法版本逐一回显+伪版本仍回最新版。
- **C 必读**：src/mloop/mcp.py:62-63/135-147；tests/test_mcp.py 探针。
- **D 改动**：src/mloop/mcp.py；tests/test_mcp.py。
- **E 内嵌摘录**：AC-M4-14 行为不回退（怪 id→-32600 等）。
- **F 顺序**：独立。
- **G 验证**：新用例绿+m3_smoke 17/17 不回退+gate 全绿。
- **H 阻塞**：无。

## TASK-5: AV 隔离评估文档【状态：待办】

- **A 背景**：flaky 台账升级判据第 3 版点名的处置（环境隔离评估）前置完成——复发时照单执行不再临场评估。
- **B 验收**：B1 docs/verification/av-isolation-assessment.md：①现排障层盘点（Defender 排除 pytest-of-27833/Store 重试窗 56s/三项结构卫生——各自 file:line 或 tmp 指针）②隔离选项评估（独立 venv+专用 TEMP 重定向/容器 runner（PRD Q-06 不进 MVP）/计划任务豁免——各项代价与收益）③复发执行序（判据触发→按选项排序逐步动作→何时升级为人）④flaky-ledger 第 5 行互链；B2 文档与台账互相指针。
- **C 必读**：.harness/flaky-ledger.md 全史；phase_03_notes §7.19；tmp/gate-post-av-run1/2.log 先例。
- **D 改动**：docs/verification/av-isolation-assessment.md；.harness/flaky-ledger.md（互链行）。
- **E 内嵌摘录**：升级判据第 3 版原文；Q-06 容器不进 MVP。
- **F 顺序**：独立。
- **G 验证**：文档在库+互链在位。
- **H 阻塞**：无。

## TASK-6: 阶段收口【状态：待办】

- 门禁×2 同轮同树+冒烟（profile 现值）+mutation ≥2（init 四问默认落盘恒假变异/judge env 净化恒真变异）三连读数落 tmp/；阶段笔记 docs/phases/phase_06_notes.md（八节+AC-M5 对账，AC-M5-3 标「结构断言已绿；ego-browser 真机腿归交互会话 run 后执行」）；验收包 docs/phases/phase_06_package.md；ROADMAP 行 6 回写 ⏳+SHA+摘「←当前」（不翻 ✅）；白名单提交。

## 覆盖对账

ITEM 6/6 全落 TASK（1:1）。顺序 1→6 串行。动线「五项转正」=T1..T5 全绿+T6 收口，拼装点=T6；横切（零依赖/只读双门/密钥纪律）由 gate 每 TASK 复验。Plan Self-Review：覆盖 ✓/串行 ✓/歧义裁决（四问落盘形态/沙箱不可行项/报告 naming 均写明选型）✓/默认行为保留（非 TTY init 零变化+eval 契约不破+双门不回退）✓/可通 ✓。

## 遗留与承接

无（本包为终版收尾包；新发现按行规登记 docs/specs/mloop-log.md 或下一行规格）。
