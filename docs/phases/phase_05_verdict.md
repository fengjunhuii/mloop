m2 冒烟 24/24 exit 0,且收尾 `git status` 全仓干净——本初审零副作用(门禁/冒烟日志均留档克隆外 ../m05_verify_*.log)。全部证据核查完毕，出具最终 verdict。

# 第 5 行 机器验收初审(run autopilot-20270102-001718,第 4 次)

结论： PASS

AC 总数： 15

## 逐条验收

初审人独立复跑证据:`python scripts/gate.py` 全绿 **407 passed**(335.30s)+ruff 全绿+mypy 40 文件 clean+gate PASSED,与执行者声称的 407×2(tmp/gate-m4-t16-final-r2-run1/run3.log)与 r5 返工 run2(tmp/m4-r5-gate-run2.log)精确一致；冒烟当场复跑 m3 **17/17** + m2 **24/24** exit 0;`grep -rn os.chdir tests/` 当场复测**零匹配**；门禁/冒烟日志留档克隆外 `../m05_verify_gate_run1.log`/`-smoke_m3_run1.log`/`-smoke_m2_run1.log`,收尾 `git status` 全仓干净。首列用裸 AC-n(对应规格 AC-M4-1..15,D-14 防伪影口径)。

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | src/mloop/dashboard.py:39(timeout=30)+:84-90(do_GET 兜底网 500 JSON,与 mcp -32603 对称)+:142-189(排空 1MiB cap/chunked/Connection: close);tests/test_dashboard.py::test_corrupt_ledger_file_still_serves_json(:300)、::test_405_drain_bounds_close_oversized_and_chunked(:319)、::test_post_405_survives_late_arriving_body(:280),含于本初审 407 门禁 | 连接超时为代码审读证据，见盲区 |
| AC-2 | PASS | src/mloop/goals.py:36(_HB_INIT_RETRIES=12)+:246-272(重试→耗尽置 lost+audit lease_lost);tests/test_lease_race.py::test_heartbeat_store_init_failure_sets_lost_and_writes_audit(:248)、::test_heartbeat_store_init_retry_then_success_recovers(:289);变异三连(tmp/mutation-m4-t16-hblost-*)本初审读档：红档恰目标测试 1 failed、还原档 6 passed | 心跳静默死亡 R-A-3 闭环 |
| AC-3 | PASS | src/mloop/safety.py:137-146(_normcase)+:165-167(首规则比对)；tests/test_safety.py::test_bare_directory_pattern_catches_case_variants_windows(:61)、::test_exact_pattern_catches_case_variant_file_windows(:75);变异三连(tmp/mutation-m4-t16-normcase-*)读档：红档恰裸目录用例、还原档 18 passed | POSIX 恒等不收紧，通配经 fnmatch 不回退(红档互证) |
| AC-4 | PASS | src/mloop/cli.py:297-301(eval_freeze 审计含 freeze_digest)+:440-442(goal_delete 审计)；tests/test_cli.py::test_audit_rows_for_goal_delete_and_eval_freeze(:145);本初审复跑 m2 冒烟 24/24 含审计面 | AC-G-3 清偿 |
| AC-5 | PASS | src/mloop/cli.py:990-1006(收尾轮 ModelCallError→crash 台账行+wrapup_crash audit)+:1037-1038(crash→EXIT_USAGE=2);tests/acceptance/test_m2_drills.py::test_drill_4_wrapup_model_failure_crash_row_exit_2(:179) | X1 口径一致(含 stderr 无 Traceback) |
| AC-6 | PASS | src/mloop/storage.py:649-655(read_ledger 读侧双检查镜像 append 侧)；cli.py:218-224 _eval_id_or_fail 五点位(eval new :229 校验前置零残留/check :242/freeze/freeze repair :308/goal new --eval)+compare 变体名；tests/test_cli.py::test_eval_new_traversal_id_exits_2_with_zero_residue(:384)、::test_compare_traversal_variant_exits_2(:417) | 校验单源 EVAL_ID_PATTERN |
| AC-7 | PASS | 5 子项全落实：①UUIDv7(types.py:11 new_uuid_v7;trial_id cli.py:884+approval_id approvals.py:92;test_cli.py:429+test_approvals.py:165)②fsync+iter 单调(storage.py:633-646;test_storage.py:201)③interrupt 配对(loop.py:245-258 "interrupted" 信封；test_loop.py:373)④message_start input_tokens(llm/clients.py:205-212;test_llm_clients.py:253)⑤**tests os.chdir 全量清零=本次返工项**：返工提交 59a9890(6 文件：test_cli 24/test_resume 8/test_dashboard 6/test_cli_m2 4/test_lease_race 4/test_doctor 2)+本初审 grep 零匹配+门禁 run2 407 归档+本初审独立 407 全绿 | 返工核对见下节；r5 run1 转换漏一处 TypeError 如实留档 |
| AC-8 | PASS | loop.py:192-203(每工作轮前 should_compact→compact→CONTEXT_COMPACTED)+compaction.py:91-109(占位行 [tool result omitted: …]);tests/test_loop.py:405/:446+tests/test_context.py:157;第 14 内核事件计数钉同步 | 阈值默认 200000=5.4 口径 |
| AC-9 | PASS | src/mloop/config.py 全文(load_run_defaults 五键三层 CLI>toml>5.4+正值校验+未知键忽略)；cli.py:843/:946 熔断阈值经 circuit_breaker_tripped 接线+:868 单步超时注入；tests/test_cli_m2.py::test_ac_m4_9_* 共 6 条(:648-:749) | 旋钮落到运行点，非只读配置 |
| AC-10 | PASS | src/mloop/cli.py:425-432(goal done 仅 report_only,他态 UsageError);tests/test_cli_m2.py::test_ac_m4_10_goal_done_closes_report_only(:759)、::test_ac_m4_10_goal_done_refuses_non_report_only(:781) | lifecycle 同构，goal_done audit 自动入账(:454) |
| AC-11 | PASS | src/mloop/cli.py:474-496(MLOOP_LIVE_MODEL!=1→UsageError 文案指引 D-6;设 1 走 MLOOP_LLM_CONFIG);tests/test_llm_config.py:49/:58/:72 三用例 | 全离线；FakeProvider 路径不经此函数 |
| AC-12 | PASS | tmp/m4-live-smoke-r1.log(PASS,glm-4-flash,13 tokens,END_TURN,reply=OK)+tmp/m4-live-smoke-r1-attempt1-401.log(失败形态如实留档)；本初审独立 regex 扫描三归档+脚本：零 key 形态(key 仅经仓外凭证文件运行时读取)；未重跑付费调用 | 归档采信；脚本 docstring 仍写 fallback_keys[0] 而代码用 [1],见盲区 |
| AC-13 | PASS | docs/judge-adopt-policy.md(七项声明表+沙箱六分项，本初审读全文)；本初审 grep「向上找」：integrations 两 README+api_contract 零残留；三清单(.mcp.json/plugin.json/config-snippet.toml)启动形态均=mloop-mcp,与 README 对齐 | 沙箱层=政策文档显式后续里程碑，符合 AC 字面 |
| AC-14 | PASS | src/mloop/mcp.py:62-63(支持集常量)+:126-130(id 三型校验，bool 排除，null=通知放行)+:135-147(集内回显/集外回最新版)；tests/test_mcp.py:49/:59;本初审复跑 m3 冒烟含 initialize 握手 17/17 | 规格两可选形态取「按最新支持版应答」且已登记 |
| AC-15 | PASS | tests/test_zero_deps.py(pkgutil 手工栈全子模块遍历+fresh subprocess+env 全替换+stdlib 过滤+__main__ 排除；原顶层哨兵保留；:61 变异推演注记)；含于本初审 407 门禁 | fresh subprocess 35 叶子逐一 import |
| AC-G-1(随行) | PASS | pyproject dependencies=[] 自 M4 立项(0664ba7)起零 diff(本初审实测)；407 门禁含零依赖哨兵×2 | 每里程碑复跑口径 |
| AC-G-3(随行) | PASS | AC-4 落实后 D-7 动作集闭合(goal_delete/eval_freeze+存量 lease_force/approve);m2 冒烟 24/24 含 --yes 二次确认拒绝路径 | 二次确认语义存量不回退 |

## 范围漂移

- 规格文本零改写：docs/specs/mloop.md 自 M4 立项提交 0664ba7 起 zero diff(本初审 git diff 实测)，AC-M4-1..15 原文未被改写。
- M4 区间(0664ba7..HEAD)非 tmp 改动面与 TASK-1..15+收口+verdict 入库+r5 返工一一对应：src 14 模块(新模块 config.py=TASK-9,规格内)+tests 16 文件+docs/integrations;.harness/session-state.json/ROADMAP 为簿记。无规格外功能模块、无新增依赖(pyproject 本区间零 diff)。
- c97745f..0664ba7 区间为行 4 收官/追认簿记(行 4 已 ✅,按指令不重验);pyproject 仅 +1 行 mloop-mcp console script 系该区间行 4 收官提交 46c00f6,非本轮。
- r5 返工提交 59a9890 动面=6 个被点名测试文件+phase_05_notes/package/verdict 入库+5 个 tmp 证据日志，零 src 改动——无顺手扩范围。
- tmp/ 证据入库(门禁读数链/变异三连/付费冒烟/合成夹具工作区含 61KB mloop.db)系既定留档实践，内容全为合成夹具；git ls-files 无 .pyc/__pycache__/.coverage 等杂物，非 add -A 痕迹。

## 返工核对

- 点 1「AC-M4-7 第 5 子项 tests os.chdir 全量改 monkeypatch.chdir」：**落实**。6 文件 48 处全量转换(提交 59a9890 stat 与清单精确一致)，转换口径同先例(helper 加 monkeypatch 参数+monkeypatch.chdir,本初审抽查 test_resume.py:25-26 证实)；本初审当场复测 `grep -rn os.chdir tests/` 零匹配(读数档 tmp/m4-r5-grep-chdir-zero.log);门禁 run2 全绿 407 归档+本初审独立复跑 407 全绿；冒烟 m3 17/17+m2 24/24 归档+本初审独立复跑同读数。r5 run1 转换漏一处 `_run(argv)` 调用点 TypeError(1 failed)如实留档未覆盖，修复后 run2 全绿——证据纪律合格。
- 点 2「phase_05_notes.md §9 对账表 AC-M4-7 行按返工后实际范围如实更新」：**落实(附一项记录瑕疵)**。§9 该行已如实改写：r4 版单文件收窄+机器初审 FAIL 如实披露，r5 全量清偿范围(6 文件 48 处清单)如实记载——原「超出实际范围的 ✅ 声称」已消除。瑕疵：§9(行 89)与 §6(行 54)把返工复跑绿读数引为 `tmp/m4-r5-gate-run1.log`,该文件实际是 1 failed 的留档，正确绿读数文件是 run2(验收包 #3、大纲行 5、提交信息三处均引用正确)。绿的主张本身为真(本初审独立复跑证实)，真相在相邻权威记录中完整无误，不影响任何 AC 判定，故不构成本点未落实；修正建议已入盲区，待人追认时一并处置。

## 盲区

- AC-1 的 handler 连接超时(30s)与 daemon 线程模型为代码审读证据，无直接测试钉(离线难以注入挂起连接)。
- AC-12 为归档采信：本初审不重跑付费调用；tmp/m4_live_smoke.py docstring 仍写「fallback_keys[0]」而代码用 [1](一次性脚本注释未同步，换 key 过程已在任务行/笔记踩坑 4 如实记录，401 归档完整)。
- **phase_05_notes.md §6/§9 引用瑕疵**：返工复跑绿读数误引 run1(实为 1 failed 留档)，正确引用=run2;最小修复=两处文件名各改一字(run1→run2);真相在验收包/大纲/提交信息三处均已正确记载，不影响判定。
- 任务包 M4-hardening-closure-tasks.md TASK-7 状态行保留 r1 历史口径(B5 单文件)——返工依据未点名该文件，执行侧不改属纪律正确；交付范围已按规格「全量」执行，仅供人追认时知悉。
- 零依赖哨兵的 env 全替换口径与本机 user-site/.pth 行为强耦合(笔记踩坑 2 披露)；mcp stdio 探针依赖真子进程。
- cli.py find_mloop_dir 错误消息文案「at or above」残留与实现不符(笔记踩坑 5 披露；AC-13 范围=文档，源码文案未动)。
- 变异检查本轮未派给本初审(返工为机械测试重构，规格/返工清单均未要求新变异)；本初审读档核验两处既有三连(红档恰目标测试/还原档全绿)，未自行执行变异，无需 ../m0N_verify_mutation-*.log 留档。

## 红线扫描

- 无。密钥形态：本初审对 c97745f..HEAD 全量新增行 regex 扫描(仅命中 tmp/m4_live_smoke.py 的 api_key **变量引用**，无字面 key)+AC-12 三归档独立扫描零命中(key 仅经仓外凭证文件路径引用，D-6 纪律成立)；真实数据目录：未碰(tmp 工作区均为合成夹具)；fixture 真实文件：无(全 tmp_path/monkeypatch);删除用户文件：git diff --diff-filter=D 全区间零条目；git add -A 痕迹：无杂物入库(无 pyc/cache,新增 tmp 文件扩展名全部为证据类)；本初审收尾 `git status` 全仓干净(零副作用)。
