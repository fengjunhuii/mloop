# 任务包：M6 信任补强包（M6-hardening-tasks）

> REQUIRED：执行者走 dev-loop 八步迷你循环——每 TASK 步 2 实现→步 3 离线单测→步 4 门禁（`python scripts/gate.py`）→状态行当场回写→白名单提交（每 TASK 一提交）；全包闭环后阶段级步 6/7/8。
> Goal：D-19 五项（调研报告 §2.1 S1/S2/S3/S6 + §2.2 P1）全部转正闭环，AC-M6-1..5 全绿。
> Architecture：零运行时第三方不变；全部离线 FakeProvider（D-6）；既有 wire/envelope 语义（AC-M4-7 envelope-all）与 compare 退出码语义不回退。
> Tech Stack：Python 3.12 标准库，dev 工具 pytest/ruff/mypy。
> 对账：前例=M4/M5 任务包节奏；6 TASK 串行。
> 方案确认：范围=用户 2027-01-02「可以」（D-19）；规格 §7 M6 切片同批登记；依据报告 docs/research/mloop-improvement-survey-r1.md。

## ITEM 清单（5+1）

| ITEM | 类型 | 一句话描述 | AC |
|---|---|---|---|
| ITEM-1 | 硬化 | 同 id 重复工具调用归一（相同去重/冲突组失败） | AC-M6-1 |
| ITEM-2 | 硬化 | 同错误指纹 N 连击熔断（crash 家族收尾+goal 暂停） | AC-M6-2 |
| ITEM-3 | 演进 | judge parse-first（文件说了算，退出码仅兜底） | AC-M6-4 前（AC-M6-3） |
| ITEM-4 | 演进 | compare 四级判定（unclear 转派生布尔保兼容） | AC-M6-4 |
| ITEM-5 | 功能 | 工作区自定义模板装载面+docs/loop-authoring.md rubric | AC-M6-5 |
| ITEM-6 | 收口 | 阶段笔记 phase_07+验收包+ROADMAP ⏳ | — |

## TASK 清单

## TASK-1: 同 id 重复工具调用归一【状态：完成（2027-01-02，gate 436 passed+ruff+mypy exit 0=tmp/m6-t1-gate-run3.log；run1 killed-partial/run2 ruff I001 如实留档；变异双三连绿/红/绿=tmp/m6-t1-mutation-{dedup,reuse}-*.log）】

- **A 背景**：调研报告 S1（rt loop.py:362-397 对照）；ml loop.py:221-297 对 calls 逐个 dispatch 无去重——网关重放/宿主重发同 id 调用会双执行烧预算。现 `_dispatch` 前无 id 检查；tool_result 按 call.id 配对（wire 要求 id 唯一）。
- **B 验收**：B1 同 id 同名同参（arguments JSON 深等值）→仅 dispatch 一次（dispatcher 侧执行计数=1），全部重复项各收同一信封的 tool_result（wire 配对完整）；B2 同 id 名或参不一致→该冲突组全部不 dispatch（执行计数=0），各项收 error 信封 `{"ok": false, "error_type": "duplicate_tool_call_conflict", ...}`，循环不中断（下一轮模型可见错误自愈）；B3 不同 id 的相同调用不受影响（正常各执行）；B4 零 LLM 判定纯确定性（无新模型调用）；B5 测试四形态全覆盖+现存 loop 测试零回退。
- **C 必读**：loop.py:221-297（calls 构建+dispatch 循环+envelope-all）；loop.py:154-162（_dispatch）；tests/ 现存 loop 用例形态（fake provider 注入）。
- **D 改动**：src/mloop/loop.py（dispatch 循环内归一层）；tests/test_loop_m1.py 或新 tests/test_loop_dedup.py。
- **E 内嵌摘录**：AC-M4-7 envelope-all 语义不回退；wire 配对不变式（每个 tool_use 恰一个 tool_result）。
- **F 顺序**：先于 TASK-2（同文件不同段，避免冲突）。
- **G 验证**：新用例绿+loop 面零回退+gate 全绿+m3 冒烟不回退。
- **H 阻塞**：无。

## TASK-2: 同错误指纹 N 连击熔断【状态：完成（2027-01-02，gate 443 passed+ruff+mypy exit 0=tmp/m6-t2-gate-run3.log；run1 中断截断/run2 ruff F541 如实留档；变异三连绿/红/绿=tmp/m6-t2-mutation-fuse-{baseline,red,restored}.log；m2 冒烟 24/24=tmp/m6-t2-smoke-m2-run1.log）】

- **A 背景**：调研报告 S2（le loop-context README:9-13 对照）；ml loop.py:159-160 工具错误仅转信封、cli.py:911-923 熔断只数 ModelCallError crash——judge 持续返回同错会静默烧满预算。
- **B 验收**：B1 指纹=（工具名+error_type+归一化错误文本前 200 字符），仅对 ok=false 信封计数，跨 turn 连续（异指纹或 ok=true 即重置）；B2 连续达 TOOL_ERROR_FUSE_LIMIT=3（模块常量）→当前批剩余调用照常收信封（envelope-all 不变）→循环停止发起新模型调用；B3 收尾走既有 crash 家族：predict_iteration+revert 未评分写+ledger decision=crash（change 文本含 `tool error fuse: <n> consecutive identical errors from <tool>`）+calibration realized=crash 不计分+goal 暂停 pause_reason=tool_error_fuse+run 退出码 2；B4 阈值内恢复（两连后成功）不触发且计数重置；B5 测试：三连触发全链（outcome/ledger/pause/exit）/异错重置/两连成功重置三形态+现存熔断（D-8 尾熔断与 X1 crash）零回退。
- **C 必读**：loop.py run/_run_turns 状态位形态；cli.py:900-935 crash 收尾段（X1 家族）；goals.py 暂停路径；D-8 连续尾熔断语义（判据面，勿混淆：本条是工具错误面）。
- **D 改动**：src/mloop/loop.py（计数器+FuseTrigger 信号）；src/mloop/cli.py（run 收尾分支）；tests/test_loop_dedup.py 或新 tests/test_loop_fuse.py。
- **E 内嵌摘录**：X1 crash 家族语义（never score，hit null）；AC-M6-2 常量名 TOOL_ERROR_FUSE_LIMIT=3；D-6 全离线。
- **F 顺序**：TASK-1 后。
- **G 验证**：新用例绿+loop/cli 面零回退+gate 全绿+m2 冒烟不回退。
- **H 阻塞**：无。

## TASK-3: judge parse-first【状态：完成（2027-01-02，gate 449 passed+ruff+mypy exit 0=tmp/m6-t3-gate-run1.log；变异三连绿/红/绿=tmp/m6-t3-mutation-parsefirst-{baseline,red,restored}.log）】

- **A 背景**：调研报告 S3（rel native.md:40-41「文件说了算，不信退出码」对照）；ml runner.py:195-203 退出码非零即 EVALUATOR_ERROR 并丢弃 stdout——判据「写了合法 verdict 但 exit 非零」（如 shell 包装层的清理函数返回非零）被误判丢评分。
- **B 验收**：B1 退出码非零→先 `_parse_output(stdout)`：合法 verdict 按其 outcome 处置（SCORED/RUNTIME_FAILURE/UNSCORED 语义全部不变）；B2 非零且 stdout 非合法 verdict→EVALUATOR_ERROR 且 detail 含 `judge exit <code>` 与 stderr 摘要（现形态保留）；B3 退出码 0 路径逐字节不变；B4 测试三形态+既有 judge 面（check/freeze/compare/沙箱）零回退。
- **C 必读**：evals/runner.py:190-240（_run_judge+_parse_output）；judge-adopt-policy.md 输出契约节；tests/test_evals_runner.py 现存形态。
- **D 改动**：src/mloop/evals/runner.py；tests/test_evals_runner.py 或新 tests/test_judge_parse_first.py。
- **E 内嵌摘录**：judge stdout 契约（verdict JSON 为唯一事实源）；X6a/denylist 不涉 judge（保持）。
- **F 顺序**：独立。
- **G 验证**：新用例绿+eval 面零回退+gate 全绿。
- **H 阻塞**：无。

## TASK-4: compare 四级判定【状态：完成（2027-01-02，gate 452 passed+ruff+mypy exit 0=tmp/m6-t4-gate-run2.log；run1 r2 超时截断留档 tmp/m6-t4-gate-run1.log；变异双三连绿/红/绿=tmp/m6-t4-mutation-verdict-{baseline,red,restored}.log + tmp/m6-t4-mutation-verdict-r2-{baseline,red,restored}.log）】

- **A 背景**：调研报告 S6（rel verdict.py:25-40 对照）；ml stats.py:117-128 CI 重叠→unclear 二值+单一 UNCLEAR_RECOMMENDATION——小样本边界结论被过度简化。
- **B 验收**：B1 CompareReport 增 verdict_level 字段：clear（双侧 CI 完全分离）/leaning（分离但 warning_small_sample=true）/too_close（CI 重叠）/no_evidence（任一侧 scoreable=0）；B2 `unclear` 字段保留为派生布尔（=verdict_level ∈ {too_close, no_evidence}），既有消费面（cli --json/看板/现存测试）零回退；B3 四级各有独立 recommendation 文案（常量清单化）；B4 compare 退出码语义不变（0/1/2 族）；B5 测试：四级逐一离线构造+unclear 派生一致性断言+报告渲染含级别词。
- **C 必读**：evals/stats.py:60-130（compare 主体+CompareReport）；cli.py compare 渲染段；tests/test_evals_stats.py 现存形态。
- **D 改动**：src/mloop/evals/stats.py；src/mloop/cli.py（compare 渲染）；tests/test_evals_stats.py。
- **E 内嵌摘录**：Wilson 95% CI 口径不变（kit M4 吸收面）；小样本 SMALL_SAMPLE_TASKS 阈值不变。
- **F 顺序**：TASK-3 后（同包 evals 面）。
- **G 验证**：新用例绿+compare 面零回退+gate 全绿。
- **H 阻塞**：无。

## TASK-5: 工作区自定义模板装载面+authoring rubric【状态：完成（2027-01-02，gate 459 passed+ruff+mypy exit 0=tmp/m6-t5-gate-run1.log；变异三连绿/红/绿=tmp/m6-t5-mutation-template-{baseline,red,restored}.log；新增 docs/loop-authoring.md + README/docs/README 索引行）】

- **A 背景**：调研报告 P1（als skill-authoring-rules.md:213-220 对照）；ml assets/__init__.py:138-146 load_template 只读包内目录——用户无法装自己的模板；M11 用户向反模式文档半吸收。
- **B 验收**：B1 用户模板目录=`<mloop_dir>/templates/*.json`（mloop_dir=工作区 .mloop 根）；解析顺序=工作区优先→包内兜底；B2 用户模板过与包内同一 validate_template 五要素机检（X13 家族），非法拒绝且 TemplateError 信息含具体文件路径与原因；B3 同名模板工作区覆盖包内（行为写进 rubric 文档）；B4 `available_templates` 合并两源并标注来源（workspace/package）；纯 json.loads 零代码执行；B5 docs/loop-authoring.md：五要素+反模式（用户向，含「信号不可抄输入」「termination 必填」等机检背后的为什么）+checklist+同名覆盖/装载顺序说明；README 文档地图补行；B6 测试：工作区装载+覆盖包内+非法拒绝（含路径断言）+包内六模板零回退+goal new 端到端用工作区模板。
- **C 必读**：assets/__init__.py 全文（validate_template/template_from_json/REQUIRED_ELEMENTS）；cli.py goal new 段模板解析点；docs/specs/mloop.md §5.4 模板表；als docs/skill-authoring-rules.md:28-37,213-220（理念来源，MIT，理念移植不抄文本）。
- **D 改动**：src/mloop/assets/__init__.py（或新 src/mloop/templates_loader 段）；src/mloop/cli.py（goal new 解析顺序）；docs/loop-authoring.md（新）；README.md（文档地图行）；tests/test_templates_workspace.py（新）。
- **E 内嵌摘录**：X13 缺要素拒载语义不放宽；零依赖纪律（json.loads only）；D-19 P1 范围=装载面+rubric，不做模板编辑器/市场。
- **F 顺序**：独立。
- **G 验证**：新用例绿+模板面零回退+gate 全绿。
- **H 阻塞**：无。

## TASK-6: 阶段收口【状态：完成（2027-01-02，run autopilot-20270102-174544 r1：独立评审 F-1..F-11+复审零新发现+F-1..F-9/F-11 修复落地[F-10 因 spec_changes 禁改留 #8 人裁]+字节级变异三组绿/红/绿 tmp/m6-t6-mutation-{wire-dedup,down-thresh,verdict-level}-*+冒烟 m3 17/17 & m2 24/24+凭证 GREEN+门禁 run1 468+1 AV CANTOPEN 留档 tmp/m6-t6-gate-run1.log/聚焦复跑 1 passed/同树 run2 469 passed+ruff+mypy exit 0 tmp/m6-t6-gate-run2.log[未补跑第 3 轮达成 2×全绿已如实披露验收包 #3/#6/#8]+阶段笔记 phase_07_notes+验收包 phase_07_package+ROADMAP ⏳ 不翻 ✅）】

- 门禁×2 同轮同树+冒烟（profile 现值）+mutation ≥2（重复调用去重恒假变异/四级判定恒真变异）三连读数落 tmp/；阶段笔记 docs/phases/phase_07_notes.md（八节+AC-M6 对账）；验收包 docs/phases/phase_07_package.md；ROADMAP 行 7 回写 ⏳+SHA+摘「←当前」（不翻 ✅）；白名单提交。

## 覆盖对账

ITEM 6/6 全落 TASK（ITEM-3/4 合占 AC-M6-3/AC-M6-4）。顺序 1→2→3→4→5→6（1/2 同文件 serial，3/4 同包 serial，5 独立，6 收口）。动线「五项转正」=T1..T5 全绿+T6 收口，拼装点=T6；横切（零依赖/D-6 离线/wire 不变式/compare 退出码）由 gate 每 TASK 复验。Plan Self-Review：覆盖 ✓/串行 ✓/歧义裁决（指纹归一化文本 200 字符/熔断走 crash 家族/工作区覆盖包内——均写明选型）✓/默认行为保留（wire 配对/退出码/unclear 派生/包内模板）✓/可通 ✓。

## 遗留与承接

S4/S5/S7/P2/P3/L1-L3 留 docs/research/mloop-improvement-survey-r1.md（不立项）；DEBT-1..3 在 docs/specs/mloop-log.md；新发现按行规登记 mloop-log.md 或下一行规格。
