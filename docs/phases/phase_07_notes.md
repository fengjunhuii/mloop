# 阶段笔记：M6 信任补强包（phase_07）

> 规格锚点：docs/specs/mloop.md §7 里程碑 M6（AC-M6-1..5）+ D-19；口径以该规格为准（无人值守授权禁止修改规格）。
> 任务包：docs/tasks/M6-hardening-tasks.md（TASK-1..6；T1–T5 由 run `autopilot-20270102-154435` 完成，T6 收口与评审修复由 run `autopilot-20270102-174544` r1 完成）。
> 调研依据：docs/research/mloop-improvement-survey-r1.md §2.1 S1/S2/S3/S6 + §2.2 P1。
> 自动模式：行收口写 ⏳ 不翻 ✅；零付费调用（paid_calls_max_tokens=0，全离线 FakeProvider）；不改规格、不 push、不装依赖。

## 1. 目标与范围

本阶段交付 D-19 批准的五项信任补强能力：
1. **AC-M6-1（S1）**：单轮 assistant 响应内同 id 重复工具调用确定性归一（同名同参 JSON 深等值单次 dispatch + 信封复用；冲突组零 dispatch + `duplicate_tool_call_conflict` error 信封 + 循环继续自愈，对话历史保持 1:1 唯一 wire 配对）。
2. **AC-M6-2（S2）**：同错误指纹（工具名 + `error_type` + 空白归一化文本前 200 字符）N 连击熔断（`TOOL_ERROR_FUSE_LIMIT = 3`），完成当前批信封配对（envelope-all）后抛出携带已耗 `TokenUsage` 的 `FuseTrigger`，CLI 走既有 crash 家族收尾（回滚未评分写 + ledger `decision=crash` + calibration `realized=crash, hit=None` + 审计 `tool_error_fuse` + Goal 暂停 `pause_reason=tool_error_fuse` + exit 2）。
3. **AC-M6-3（S3）**：judge parse-first（「文件说了算，不信退出码」）：非零退出先解析 stdout verdict JSON，合法 verdict 按 `SCORED`/`RUNTIME_FAILURE`/`UNSCORED` 语义处置；不可解析/越界/非法 outcome/布尔分数回退 `EVALUATOR_ERROR` 且保留 `judge exit <code>`、stderr 摘要与解析器诊断详情；exit 0 路径行为不变（并同步补齐布尔分数与非法 outcome 防护）。
4. **AC-M6-4（S6）**：`compare` 结论由二值 `unclear` 升级为四级 `verdict_level`（`clear` / `leaning` / `too_close` / `no_evidence`）+ 独立推荐文案常量表 `VERDICT_RECOMMENDATIONS`，`unclear` 保留为派生布尔（`too_close | no_evidence`），`recommendation` 保持既有兼容口径，compare 退出码族（0/1/2）与 M1 快照零回退。
5. **AC-M6-5（P1）**：工作区自定义模板装载面（`<mloop_dir>/templates/*.json` 工作区优先→包内兜底、同名全量覆盖且失败关闭不静默回退、五要素 X13 机检带文件路径报错、`available_templates` 两源合并按 `os.path.normcase` 统一口径并标注 `workspace`/`package`、纯 `json.loads` 零代码执行与路径穿越/符号链接逃逸防护、cwd-only `.mloop/` 寻址对齐契约），配套 `docs/loop-authoring.md`（authoring rubric）及 `TerminationChecker` `direction="down"` 阈值方向支持。

**不做（显式边界）**：
- S4/S5/S7/P2/P3/L1–L3 留调研报告不立项；不新增运行时第三方依赖（AC-G-1 哨兵复跑绿）；不做模板编辑器/市场；不翻 ✅；不修改 `docs/specs/mloop.md`（F-10 规格枚举同步留 #8 人裁定）。
- **终点锚漂移自检**：全部改动收敛于 D-19 批准的五项信任机制，无范围蠕变；全景图既定承诺（M0–M5）零回退。

## 2. 设计决策

1. **AC-M6-1 对话历史 1:1 wire 归一 vs 事件全量保留**（TASK-1 + 评审修复 F-1）：
   - 选型：在 `AgentLoop._run_turns` 中，`TurnResult.tool_events` 保留批次内全部项（同 id 重复项各收复用信封或冲突错误信封），而追加进 `messages` 的 `assistant` 消息与 `Message.tool_result` 按首次出现顺序对每个 `call.id` 仅保留一条，保证 Anthropic Messages 与 OpenAI Chat Completions 双 wire 协议均满足唯一 id 不变式（不会在 Turn 2 触发 `anthropic._validate_tool_ids` 的 `ModelCallError`）。同时 `conflicting_duplicate_calls` 采用 `_json_deep_equal`（区分 JSON `bool` 与 `int`，修复 F-9）。
   - 放弃：在 wire 层放宽 `_validate_tool_ids`（会破坏 M1 AC-M1-2 契约测试且真实 Anthropic API 拒收重复 id）或重命名生成伪造 `#dup1` id（会污染历史上下文并放大 token 消耗）。
2. **AC-M6-2 熔断收尾与用量记账**（TASK-2 + 评审修复 F-5）：
   - 选型：复用既有 X1 crash 家族收尾（`predict_iteration` + `journal.revert` + `ledger decision=crash` + `calibration realized=crash, hit=None` + `goal paused(pause_reason="tool_error_fuse")` + exit 2），并将 `usage_total` 挂在 `FuseTrigger.usage` 上由 `cli.py` 记账入 `goal_budget`（修复 F-5 超预算仍显示 `ok`），同时将 `fuse.error_type` 写入 `audit.jsonl` 的 `tool_error_fuse` 审计行（消除反模式 #8 未消费字段）。
   - 放弃：把工具错误熔断并入 D-8 连续 crash 计数或直接置 `blocked`（规格明确要求暂停 `pause_reason=tool_error_fuse`，人可通过 `goal resume` + `run --resume` 恢复）。
3. **AC-M6-3 parse-first 诊断保留与严格 JSON 类型校验**（TASK-3 + 评审修复 F-4/F-8）：
   - 选型：非零退出先走 `_parse_output(stdout)`，合法 `SCORED`/`RUNTIME_FAILURE`/`UNSCORED` 直接采信；回退 `EVALUATOR_ERROR` 时保留 `judge exit <code>`、非空 stderr 摘要及 `declared.detail`（如越界 `(possible implant)` 即使 stderr 为空也不丢诊断，修复 F-8）。`_parse_output` 显式校验 `outcome` 合法闭集、显式处置 `outcome == EVALUATOR_ERROR`，并拒绝 `bool` 与非有限浮点（`NaN`/`inf`）分数（修复 F-4）。
4. **AC-M6-4 四级判定兼容层**（TASK-4）：
   - 选型：新增 `verdict_level` 与 `verdict_recommendation` 字段（四级互异常量表 `VERDICT_RECOMMENDATIONS`），`unclear` 派生为 `verdict_level in {too_close, no_evidence}`，既有 `recommendation` 在 `clear`/`leaning` 保持 `None` 以确保 M1 端到端快照零回退；`render_report` 与 `cli.render_human` 同步首行呈现 `verdict: <level> — <recommendation>`。
5. **AC-M6-5 工作区模板单源扫描与 cwd-only 寻址**（TASK-5 + 评审修复 F-2/F-3/F-6）：
   - 选型：`_discover_mloop_dir()` 对齐 `cli.find_mloop_dir()` 与 `docs/api_contract.md:51` 改为仅查当前 cwd 的 `.mloop/`（修复 F-3 跨目录泄露）；新增 `_scan_template_dir()` 按 `os.path.normcase(path.stem)` 统一产出 `(valid, invalid)`，使 `available_templates()` 与 `resolve_template_path()`/`load_template()` 在 Windows 大小写覆盖、目录同名陷阱、符号链接逃逸与 `v1..2` 词干上完全一致（修复 F-6）；为 `budget.TerminationPolicy` 增补尾置默认字段 `direction: str = "up"` 并由 `cli.py:869` 传入 `_metric_direction` 结果，使 `docs/loop-authoring.md` 示例 `latency-tune.json`（`direction: "down"`, `threshold: 50.0`）按 `best_score <= threshold` 正确终止（修复 F-2）。
- **ADR/口径合规抽查**：合规（零运行时第三方依赖 AC-G-1 保持；无新增 ADR，D-1..D-19 均未推翻；未修改规格）。

## 3. 接口变更

- **Python 库面**：
  - `mloop.loop`：新增常量 `TOOL_ERROR_FUSE_LIMIT = 3`、异常 `FuseTrigger(tool, consecutive, error_type, usage=None)`、函数 `conflicting_duplicate_calls(calls)`。
  - `mloop.budget`：`TerminationPolicy` 新增可选尾置字段 `direction: str = "up"`（向后兼容位置构造）；`TerminationChecker.evaluate` 按 `direction` 判定阈值（`down` 用 `<=`，`up` 用 `>=`）。
  - `mloop.evals.stats`：`CompareReport` 新增 `verdict_level` 与 `verdict_recommendation`；新增常量 `VERDICT_CLEAR`/`VERDICT_LEANING`/`VERDICT_TOO_CLOSE`/`VERDICT_NO_EVIDENCE`/`VERDICT_LEVELS`/`VERDICT_RECOMMENDATIONS`；`unclear` 保留为派生布尔。
  - `mloop.assets`：`load_template(template_id, mloop_dir=None)`、`available_templates(mloop_dir=None) -> list[dict[str, str]]`（返回 `[{"template_id", "source"}]`）、新增 `resolve_template_path` / `workspace_templates_dir` / `WORKSPACE_TEMPLATES_SUBDIR` / `TEMPLATE_SOURCE_WORKSPACE` / `TEMPLATE_SOURCE_PACKAGE`。
- **CLI / 投影 / MCP 面**：
  - `mloop goal new` / `mloop run` / `mloop status` / 看板 `projection.py` 统一消费工作区模板（含 `termination` 与 `signals.direction`）。
  - `mloop compare` JSON 与人类输出同步新增 `verdict_level` 与 `verdict_recommendation`，退出码族（0/1/2）不变。
  - `mloop run` 遇 `FuseTrigger` 落库 `goal.pause_reason = "tool_error_fuse"`（`storage.PAUSE_REASONS` 扩为 5 值）并写 `audit.jsonl` `action="tool_error_fuse"`。
  - 看板 HTTP 端点集合与 MCP 3 只读工具集合无新增写路径，安全三问核查见验收包 #10。

## 4. 数据结构与存储

- SQLite schema 版本不变（`SCHEMA_VERSION = 1`）；`goals.pause_reason` 允许值增 `"tool_error_fuse"`（TEXT 列，无表迁移）。
- 工作区新增可选用户模板目录 `<mloop_dir>/templates/*.json`（纯 JSON 声明，不落库、零代码执行）。
- `.mloop/audit.jsonl` 新增动作 `"tool_error_fuse"`（含 `goal_id`/`iter`/`tool`/`error_type`/`consecutive`）。
- 对比报告 JSON（`.mloop/reports/<goal_id>/*.json`）新增 `verdict_level` 与 `verdict_recommendation` 两键，向后兼容旧消费方。

## 5. 关键实现

- `src/mloop/loop.py:70-95`：`TOOL_ERROR_FUSE_LIMIT = 3`、`FuseTrigger`（含 `usage`）、`_normalized_error_text`（空白折叠 + 200 字符截断）。
- `src/mloop/loop.py:110-145`：`_json_deep_equal`（bool/int 严格区分）与 `conflicting_duplicate_calls`。
- `src/mloop/loop.py:316-415`：批次 `assistant` 去重与 `resolved_ids` 1:1 `tool_result` 配对（覆盖正常与中断路径）、`tool_events` 全量记录、以及真实 dispatch 结果指纹计数与 `fuse_tripped` 锁存后批末抛出（envelope-all 不变）。
- `src/mloop/cli.py:869-871, 957-1015, 1597-1601`：`TerminationPolicy(..., direction=direction)` 接线、`FuseTrigger` 捕获后 `goal_budget.record_usage(fuse.usage)` + `_audit(tool_error_fuse)` + crash 家族收尾与 `pause_reason="tool_error_fuse"`、`render_human` 顶部输出 `verdict`。
- `src/mloop/budget.py:74, 99-102`：`TerminationPolicy.direction` 与上下行阈值比较。
- `src/mloop/evals/runner.py:195-275`：非零退出 parse-first 与诊断保留、`_parse_output` outcome 闭集与 bool/非有限数拒载。
- `src/mloop/evals/stats.py:22-40, 143-173, 211, 234-235`：四级判定逻辑、`unclear` 派生、常量表与渲染/JSON 导出。
- `src/mloop/assets/__init__.py:215-358`：cwd-only `_discover_mloop_dir`、统一 `_is_valid_template_id` / `_scan_template_dir`（`os.path.normcase` + 逃逸/目录陷阱标记）、`resolve_template_path`、`available_templates` 与带文件路径的 X13 报错包装。
- `src/mloop/projection.py:97-105, 148-186, 272-278`：看板与 MCP 投影统一透传 `mloop_dir` 给 `load_template` 解析指标方向。
- `docs/loop-authoring.md`：双源目录与覆盖规则、五要素与示例、用户向 7 条反模式、上线 checklist。

## 6. 测试策略

**分层与 Oracle**：
- 离线单测 + CLI 端到端集成测试（全部离线 FakeProvider，无网络、无付费调用）：
  - `tests/test_loop_dedup.py`（9 用例）：分组单测含 `bool` vs `int`、B1 单次 dispatch + 复用信封 + wire 1:1 配对、B2 参数/名字冲突零 dispatch + 自愈、B3 异 id 各自执行、B4 三连重放确定性、F-1 Anthropic + OpenAI 双 wire 序列化验证与中断去重验证。
  - `tests/test_loop_fuse.py`（8 用例）：三连同批/跨 turn 熔断、异错重置、空白归一化、200 字符截断与异工具名重置、两连后成功重置、熔断后批内 envelope-all、CLI 全链 crash/pause/exit 2，以及评审回归 F-5/F-11（真实工作区文件 `calculator.py` 写入回滚、`calibration.hit is None` & `scoreable == 0`、`budget_state == "exhausted"`、`audit.jsonl` `tool_error_fuse` 记录）。
  - `tests/test_judge_parse_first.py`（8 用例）：非零退出下 `SCORED`/`RUNTIME_FAILURE`/`UNSCORED` 合法 verdict 生效、无 verdict/垃圾 stdout 回退 `judge exit <code>` + stderr、越界防植入含空 stderr 保留诊断（F-8）、布尔分数与未知/`evaluator_error` outcome 拒载（F-4）。
  - `tests/test_evals_stats.py`（16 用例，含 M6 新增 3 条）：四级离线构造（含左右空集与全非分态）、常量表互异、`unclear` 派生一致性、`render_report` / `cli.render_human` 含级别、CLI compare 退出码 0/2 回归。
  - `tests/test_templates_workspace.py`（10 用例）：工作区显式与 cwd-only 自动发现、祖先目录不泄露（F-3）、无 templates 目录回退包内、同名覆盖与非法失败关闭、两源合并与 `.py` 零代码执行、五要素缺项/永不停/非法信号/语法错/类型错/路径穿越拒载含文件路径、大小写覆盖去重/`v1..2` 词干/目录陷阱/符号链接逃逸一致性（F-6）、`direction=down` 阈值单测与 CLI 端到端 90ms 不停→40ms 停（F-2）、包内六模板零回退、`goal new`/`run --dry`/`projection` 端到端。
- **测试纪律检查**：`discipline_gate.py --paths tests src` 报告 2 处 `R1 skipif`（`tests/test_safety.py:60,74`，M4 TASK-3 D-13 存量留痕，M6 零新增违规，日志 `tmp/discipline-gate-m6-t6-r2.log`）。

**门禁读数链（含失败与过程件全量如实留档）**：
- T1–T5 过程链（run `autopilot-20270102-154435`）：T1 `436 passed`（`tmp/m6-t1-gate-run3.log`；run1 截断/run2 ruff I001 留档）→ T2 `443 passed`（`tmp/m6-t2-gate-run3.log`）→ T3 `449 passed`（`tmp/m6-t3-gate-run1.log`）→ T4 `452 passed`（`tmp/m6-t4-gate-run2.log`；run1 超时截断留档）→ T5 `459 passed`（`tmp/m6-t5-gate-run1.log`）。
- T6 评审修复后最终同树双跑（run `autopilot-20270102-174544` r1，新增 10 条回归用例 → 469 用例）：
  - **Run 1**（`tmp/m6-t6-gate-run1.log`，717.95s，18:30:33–18:42:32）：**468 passed, 1 failed** + ruff PASS + mypy PASS（`EXIT=1`）。唯一失败用例为未改动的 `tests/test_cli_m2.py::test_run_patience_completion_keeps_running`，报错 `src/mloop/storage.py:146 sqlite3.OperationalError: unable to open database file`（既有 Windows %TEMP% AV/SQLite `CANTOPEN` 抖动台账族第 10 次复发，见 `.harness/flaky-ledger.md` 第 6 行）。日志原名留档未覆盖。
  - **聚焦复跑**（`tmp/m6-t6-focus-av-repro-r1.log`，5.05s）：`test_run_patience_completion_keeps_running` **1 passed (`EXIT=0`)**。
  - **Run 2**（`tmp/m6-t6-gate-run2.log`，645.56s，18:42:33–18:53:20，同树零改动）：**469 passed, 0 failed + ruff All checks passed! + mypy 40 source files 0 issues (`gate PASSED`, `EXIT=0`)**。
  - **凭证复核**：`.harness/gate-logs/gate.json`（`scripts/gate_evidence.py verify --step gate --require` → OK GREEN fresh）与 `.harness/gate-logs/gate-20270102-185320.json`（`dev-loop/scripts/gate_evidence.py verify --step gate --require` → OK fresh）；`.harness/gate-logs/smoke.json` 与 `smoke-20270102-183014.json` 均 GREEN fresh。
  - **诚实披露（未达连续 2×全绿）**：因 run1 遭遇既有 AV `CANTOPEN` 持锁抖动且剩余会话时长（~7 min）不足再跑一次 ~11 min 全量门禁，本树证据为「run2 全量 469 passed + run1 失败件留档 + 聚焦复跑 1 passed」，未宣称 469×2；是否接受该口径或补跑一次全量门禁留验收包 #6/#8 人裁定。

**冒烟（最终修复树）**：
- `python -I scripts/m3_smoke.py`：**17/17 checks matched (`EXIT=0`)**（`tmp/m6-t6-smoke-m3-r2-run1.log`，7737 端口已释放；r1 轮半截留档 `tmp/m6-t6-smoke-m3-run1.log`）。
- `python -I scripts/m2_smoke.py`：**24/24 invocations matched (`EXIT=0`)**（`tmp/m6-t6-smoke-m2-r2-run1.log`；r1 轮留档 `tmp/m6-t6-smoke-m2-run1.log`）。

**Mutation 字节级三连（全部基线绿 / 变异红 / 还原绿，SHA-256 校验还原字节一致）**：
- T1–T5 历史变异留档：`tmp/m6-t1-mutation-{dedup,reuse}-*`、`tmp/m6-t2-mutation-fuse-*`、`tmp/m6-t3-mutation-parsefirst-*`、`tmp/m6-t4-mutation-verdict-*` & `verdict-r2-*`、`tmp/m6-t5-mutation-template-*`。
- T6 最终修复树新增变异脚本 `tmp/m6_t6_mutation_fixes.py` 及三组输出：
  - `wire-dedup`（`loop.py` `assistant` 去重恒假）：`tmp/m6-t6-mutation-wire-dedup-{baseline,red,restored}.log`（0 → 1 → 0，sha256=`3cabdccff898`）。
  - `down-thresh`（`budget.py` `direction=="down"` 恒假）：`tmp/m6-t6-mutation-down-thresh-{baseline,red,restored}.log`（0 → 1 → 0，sha256=`f98e7c918be8`）。
  - `verdict-level`（`stats.py` `leaning` 分支恒假）：`tmp/m6-t6-mutation-verdict-level-{baseline,red,restored}.log`（0 → 1 → 0，sha256=`2ecc65ea9c6e`）。

**独立评审记录（高风险必做，双轮：初审 + 修复后复审，均由全新上下文子代理执行，未参与实现）**：
- **初审（对象 `64e6042..f061e41`，2027-01-02）**：产出 11 条已证实发现（F-1..F-11）+ 9 条已排除候选（E-1..E-9）：
  - **F-1 [高] 已证实 → 已修**：`loop.py:286-291,325-378` 在对话历史保留重复 `tool_use`/`tool_result` id，Anthropic wire Turn 2 必抛 `ModelCallError` → 改为 `assistant` 与 `tool_result` 按唯一 id 1:1 归一（`tool_events` 保留全量），补 Anthropic+OpenAI 双 wire 序列化回归测试与 `wire-dedup` 变异。
  - **F-2 [高] 已证实 → 已修**：`docs/loop-authoring.md:63-81` 示例 `direction="down", threshold=50.0` 与 `budget.py:98` 硬编码 `>=` 冲突 → `TerminationPolicy` 增 `direction="up"`、`TerminationChecker` 支持 `<=`、`cli.py:869` 透传 `direction`、补单测 + CLI e2e 回归与 `down-thresh` 变异、更新 rubric §1.4。
  - **F-3 [中] 已证实 → 已修**：`assets._discover_mloop_dir()` 向上遍历父目录违背 cwd-only 契约 → 收敛为仅查 cwd `.mloop/`，补祖先不泄露回归测试。
  - **F-4 [中] 已证实 → 已修**：`runner.py:_parse_output` 接受 `bool` 分数并忽略非法 `outcome` → 校验 outcome 闭集、处置 `evaluator_error`、拒绝 `bool`/非有限浮点，补回归测试。
  - **F-5 [中] 已证实 → 已修**：`FuseTrigger` 丢弃已耗 token 导致超预算仍写 `budget_state="ok"` → 携带 `usage=usage_total` 并在 `cli.py:963` 记账，同时审计消费 `fuse.error_type`，补回归测试。
  - **F-6 [中] 已证实 → 已修**：`available_templates()` 与 `resolve_template_path()` 在 Windows 大小写/逃逸符号链接/目录陷阱/`..` 词干上口径分裂 → 统一 `_is_valid_template_id` + `_scan_template_dir`（`os.path.normcase`），补四形态回归测试。
  - **F-7 [低] 已证实 → 已修**：`loop.py:348-350` 注释声称 `collaboration blocks` 不计熔断与实现相反 → 修正注释准确描述行为。
  - **F-8 [低] 已证实 → 已修**：非零退出越界分数且空 stderr 丢弃 `(possible implant)` 诊断 → 回退详情保留 `declared.detail`，补回归测试。
  - **F-9 [低] 已证实 → 已修**：`conflicting_duplicate_calls` 用 Python `!=` 误合 `True`/`1` → 改为 `_json_deep_equal`，补回归测试。
  - **F-10 [低] 已证实 → 显式缓办留人裁**：`docs/specs/mloop.md:111,131` `pause_reason` 仍写四值未含 `tool_error_fuse` → 无人值守授权明禁 `spec_changes`，不越权改规格，转交验收包 #8③ 人追认时同步修订。
  - **F-11 [低] 已证实 → 已修**：`tests/test_loop_fuse.py` CLI 用例未触发真实文件写入回滚与校准不计分 → 补 `test_ac_m6_2_f1_to_f11_real_revert_calibration_and_token_accounting` 实测回滚 `calculator.py` + `hit is None` + `scoreable == 0`。
- **反模式清单（#1–#8）对照结果（修复后复审）**：#1/#2/#3/#4/#6/#8 全部零命中（初审命中 #3 轻命中、#5 注释失实、#8 未消费字段均已清零）；#7 维持弱观察（`cli.py` 存量巨文件延续，本轮仅做参数/记账/审计小修，不越界重构）。
- **测试纪律与安全三问对照**：九禁令中初审指出 #8（仅内存替身漏检 wire）与 #9（受保护路径未触发真实回滚）均已通过新增回归用例补齐；安全三问覆盖工作区模板面、judge parse-first、loop 去重/熔断、compare 四级判定四面（详见验收包 #10）。
- **修复后复审结论（全新子代理，2027-01-02）**：F-1..F-9 与 F-11 全部 **RESOLVED**，F-10 **DEFERRED-WITH-REASON**，**无新发现**；复审实跑 50 聚焦 + 65 关联回归全绿、ruff 全绿、mypy 40 文件 0 error。
- `已验证:` 全量 diff `64e6042..f061e41` 初审 + 本轮修复 diff 独立复审；复审亲跑 50 聚焦 + 65 回归全绿 + ruff/mypy 0 error + Windows 模板 id 边界探针；随后最终树全量 `gate.py` run2 469 passed + run1 AV 失败聚焦复跑 1 passed + m3 17/17 + m2 24/24 + 三组字节级变异三连。
- `未验证:` 连续第 2 次同树全量绿门禁（run1 命中既有 AV `CANTOPEN` 第 10 次且剩余会话时长不足补第 3 轮）；本机真实操作系统符号链接创建（Windows 非提权账户 `WinError 1314`，仅以 `Path.resolve` 模拟 + 路径逻辑验证）；真实远端付费 LLM/Anthropic HTTP 调用（D-6 离线范围，paid=0）。

## 7. 踩坑记录

1. **仅用内存 FakeModelClient 测 loop 会漏检 wire 协议不变式**（F-1 实证，根因=测试替身跳过了 `anthropic._validate_tool_ids` 校验）：在 Anthropic Messages 协议中，历史消息出现重复 `tool_use.id` 或 `tool_result.tool_use_id` 会在下一轮发送前必崩。解法=对话历史与观测事件解耦（历史保唯一 id 1:1 配对，`tool_events` 保留批次全量），并用真实 `anthropic.request_to_wire` + `openai.request_to_wire` 包装客户端做离线单测。**回写判定：跨项目 agent loop 通用坑，暂留本笔记（首次出现，未达 2 次回写线）。**
2. **Python 中 `isinstance(True, (int, float))` 与 `True == 1` 的双面陷阱**（F-4 & F-9 同源，本仓 M6 在 `loop.py` 和 `runner.py` 两处同时踩中）：JSON 中 `true`/`false` 与 `1`/`0` 类型严格不同。解法=所有 JSON 数值校验显式排除 `isinstance(x, bool)`，JSON 深等值显式区分 `bool` 与 `int/float`。**回写判定：数据语义通用坑，已在仓内多处规避，留本笔记待下次复盘统一回写 `dev-known-pitfalls` data-semantics。**
3. **列表接口与加载接口分裂（Windows 大小写 + 目录陷阱 + 符号链接逃逸）**（F-6 实证）：分别手写两套目录扫描必然在边界条件上漂移。解法=抽单源 `_scan_template_dir()` 返回 `(valid, invalid)`，列举与装载共享同一份 `os.path.normcase` 与安全边界判定。**回写判定：留本笔记。**
4. **文档示例未与运行期语义做端到端验证导致反向终止**（F-2 实证）：`docs/loop-authoring.md` 示例用 `direction="down"` + `threshold=50.0`，而 `TerminationChecker` 硬编码 `>=`。解法=把文档里的最小示例直接写进端到端测试。**回写判定：留本笔记。**
5. **同树双门禁受 Windows AV `CANTOPEN` 第 10 次复发打断**（`tmp/m6-t6-gate-run1.log`）：未改动的 `test_run_patience_completion_keeps_running` 在 `PRAGMA journal_mode=WAL` 持锁失败，聚焦复跑 5.05s 绿、同树 run2 469 全绿。已登记 `.harness/flaky-ledger.md` 第 6 行，运维隔离执行按 `docs/verification/av-isolation-assessment.md` §3 留人裁定。

**静态门与流程门读数（TASK-6 最终树）**：
- **测试纪律门**（`tmp/discipline-gate-m6-t6-r2.log`）：`EXIT=1`，仅 2 处 M4 TASK-3 存量 `tests/test_safety.py:60,74` `R1 skipif`（内嵌 D-13 引用，M6 零新增违规），显式声明缓办并留验收包 #8⑦。
- **架构文档漂移门**（`tmp/doc-drift-m6-t6-r2.log`）：`EXIT=1`，仅 FastAPI 默认路径 `backend/app/{api,services}` 不存在（library 形态存量误配，同 M3/M4/M5 缓办先例），显式声明缓办。
- **密钥全量审计**（`tmp/secrets-audit-m6-t6-r2.log`）：`[secrets] OK 未发现疑似密钥`（`EXIT=0`）。
- **流程门 start 相**（briefing-r1 实测）：`session-state` 新鲜 PASS；缺仓根 `CLAUDE.md` FAIL（M0–M5 存量结构，按前例不越权创建，显式披露）；MANUAL 2 项已在本阶段闭合（现状勘察=通读 T1–T5 全量 diff 与调用链；调研拆分=`docs/research/mloop-improvement-survey-r1.md` + `docs/tasks/M6-hardening-tasks.md`）。

**黑盒复核记录（执行者侧，合上实现按规格 AC-M6-1..5 逐条核对公开契约与可观察行为）**：
- 总判：**PASS（带 2 项显式披露移交人裁：F-10 规格枚举文本同步、run1 AV `CANTOPEN` 第 10 次导致未补跑第 3 轮全量门禁）**。
- 逐条核验：AC-M6-1（单次 dispatch + 复用信封 + 双 wire 协议合法 + 冲突零 dispatch 自愈 + bool/int 冲突）PASS；AC-M6-2（三连熔断 + envelope-all + 真实文件回滚 + calibration 不计分 + token 记账 + pause_reason + exit 2 + 异错/成功重置）PASS；AC-M6-3（非零合法 verdict 生效 + 垃圾/越界/bool/非法 outcome 回退 EVALUATOR_ERROR 保留退出码与诊断）PASS；AC-M6-4（四级判定 + 独立推荐文案 + `unclear` 派生 + CLI 退出码 0/1/2 + M1 快照零回退）PASS；AC-M6-5（工作区优先 + 覆盖失败关闭 + X13 带路径报错 + `available_templates` 来源标注 + 零代码执行 + `docs/loop-authoring.md` 示例端到端生效）PASS。
- **盲区清单**：
  1. `docs/specs/mloop.md` §4.2/§5.2 `pause_reason` 仍声明四值，未同步写入 M6 新增的 `tool_error_fuse`（F-10，因无人值守禁改规格，移交人追认时补录规格）。
  2. `mloop run` 在工作区自定义模板事后损坏时，`cli.py:796` 会捕获 `TemplateError` 回退默认 `termination`/`direction="up"`（既有 M3 测试契约，规格未规定运行期模板损坏应否硬拒，移交人裁定是否保持或收紧）。
  3. 机器初审（独立黑盒验证会话）将在收口后产出 `docs/phases/phase_07_verdict.md`。

## 8. 遗留与下一步

1. **AV 隔离执行（升级判据第 3 版触发）**：M6 收口 run1 发生第 10 次同签名 `CANTOPEN`（聚焦复跑绿 + 同树 run2 469 全绿）；运维侧按 `docs/verification/av-isolation-assessment.md` §3 执行序落地需 `ops_authorization`（超出无人值守授权），留人排期执行；是否接受本次 1×全绿+聚焦复跑或要求补跑达成连续 2×全绿留验收包 #8④。
2. **F-10 规格文本同步**：`docs/specs/mloop.md` §4.2/§5.2 补录 `tool_error_fuse` 为第 5 个 `pause_reason`，留人追认时一并确认（`spec_changes` 禁改）。
3. **既有仓级缓办项**：`tests/test_safety.py:60,74` 两处 D-13 `skipif`（纪律门）、`doc_drift_check.py` library 形态 `drift.*` 画像配置、`cli.py` 巨文件拆分债（1650+ 行，反模式 #7 弱观察），均非本行引入，留后续维护项。
4. **下一阶段入口**：行 7 写 ⏳ 待机器初审（`phase_07_verdict.md`）与门 2 追认翻 ✅；调研报告中未立项候选（S4/S5/S7/P2/P3/L1–L3）留 `docs/research/mloop-improvement-survey-r1.md` 待后续按需立项。

**复盘三问自检**：
- 最贵的决定：F-1 选择在 `loop.py` 对话历史做 1:1 wire 归一同时保留 `tool_events` 全量，而非放宽 Anthropic wire 校验或重造伪 id——既彻底消除 Anthropic Turn 2 崩溃，又不破坏 AC-M1-2 与 AC-M6-1 契约。
- 差点犯下的错：直接拿 T1–T5 既有提交收口而不做真独立评审——独立评审一次挖出 F-1（Anthropic 必崩）和 F-2（rubric 示例反向终止）两项高危缺陷及 F-3..F-11；复审后零新发现。
- 下一步最可能卡住的地方：Windows 环境下全量 `gate.py` 仍可能偶发 AV `CANTOPEN`（第 10 次），若机器初审或追认重跑撞到，直接按 `.harness/flaky-ledger.md` 与 `docs/verification/av-isolation-assessment.md` §3 处置，不重复排查。

## 9. AC-M6 对账表

| AC | 状态（执行者侧） | 证据（测试 / 实测留档 / commit） |
|---|---|---|
| AC-M6-1 同 id 重复工具调用归一 | ✅ | `src/mloop/loop.py`（`4db0d68` + 本提交 F-1/F-9 修复）；`tests/test_loop_dedup.py` 9 passed（含 Anthropic+OpenAI wire 双向校验、bool/int 冲突、中断去重）；变异 `tmp/m6-t1-mutation-{dedup,reuse}-*` + `tmp/m6-t6-mutation-wire-dedup-*` 绿/红/绿；gate run2 469 passed |
| AC-M6-2 同错误指纹 N 连击熔断 | ✅ | `src/mloop/loop.py` + `src/mloop/cli.py` + `src/mloop/storage.py`（`96ef8f2` + 本提交 F-5/F-7 修复）；`tests/test_loop_fuse.py` 8 passed（三连同批/跨 turn、异错/200 字符/异工具重置、两连成功重置、envelope-all、CLI 真文件回滚+校准不计分+token 记账+审计+pause+exit 2）；变异 `tmp/m6-t2-mutation-fuse-*` 绿/红/绿；注：F-10 规格正文枚举同步留 #8③ |
| AC-M6-3 judge parse-first | ✅ | `src/mloop/evals/runner.py`（`043ef8a` + 本提交 F-4/F-8 修复）；`tests/test_judge_parse_first.py` 8 passed + `tests/test_evals_runner.py` 全绿（非零 SCORED/RUNTIME_FAILURE/UNSCORED、垃圾/越界含空 stderr 保留退出码与诊断、bool/NaN/非法 outcome 拒载、exit 0 路径不变）；变异 `tmp/m6-t3-mutation-parsefirst-*` 绿/红/绿 |
| AC-M6-4 compare 四级判定 | ✅ | `src/mloop/evals/stats.py` + `src/mloop/cli.py`（`f464978`）；`tests/test_evals_stats.py` 16 passed（四级构造、常量表、`unclear` 派生一致性、文本/人类渲染、CLI 退出码 0/2、M1 快照零回退）；变异 `tmp/m6-t4-mutation-verdict-*` + `tmp/m6-t6-mutation-verdict-level-*` 绿/红/绿 |
| AC-M6-5 工作区自定义模板装载面 + rubric | ✅ | `src/mloop/assets/__init__.py` + `src/mloop/cli.py` + `src/mloop/projection.py` + `src/mloop/budget.py` + `docs/loop-authoring.md` + `README.md` + `docs/README.md`（`f061e41` + 本提交 F-2/F-3/F-6 修复）；`tests/test_templates_workspace.py` 10 passed（cwd-only 发现、祖先不泄露、覆盖失败关闭、大小写/目录陷阱/`..` 词干/逃逸一致、`direction=down` 阈值端到端、六内置模板零回退、`goal new`/`run`/`projection` e2e）；变异 `tmp/m6-t5-mutation-template-*` + `tmp/m6-t6-mutation-down-thresh-*` 绿/红/绿 |
