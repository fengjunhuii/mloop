两处变异复现均红（恰目标测试）→字节还原→绿，全仓 `git status` 干净。全部核查完毕，出 verdict。

# 第 5 行 机器验收初审(run autopilot-20270102-001718,第 2 次)

结论： FAIL

AC 总数： 15

## 逐条验收

初审人独立复跑证据：`python scripts/gate.py` 全绿 **407 passed**(338.51s)+ruff+mypy exit 0,与执行者声称 407×2 精确一致；冒烟当场复跑 m3 17/17 + m2 24/24 exit 0;两处变异(hblost/normcase)独立复现红→字节还原→绿，全程留档克隆外 `../m04_verify_mutation-hblost.log`/`-normcase.log`/`../m04_verify_gate_run1.log`,收尾 `git status` 全仓干净。首列用裸 AC-n(对应规格 AC-M4-1..15,D-14 防伪影口径)。

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | src/mloop/dashboard.py:39(timeout=30)+:84-87(do_GET 兜底网 500 JSON)+:156-180(排空 capped/chunked+Connection: close)；tests/test_dashboard.py::test_corrupt_ledger_file_still_serves_json、::test_405_drain_bounds_close_oversized_and_chunked、::test_post_405_survives_late_arriving_body | 含 407 门禁；连接超时本身为代码审读证据，见盲区 |
| AC-2 | PASS | src/mloop/goals.py:36(_HB_INIT_RETRIES=12)+:246-272(重试→耗尽置 lost+audit lease_lost)；tests/test_lease_race.py::test_heartbeat_store_init_failure_sets_lost_and_writes_audit、::test_heartbeat_store_init_retry_then_success_recovers；变异三连(tmp/mutation-m4-t16-hblost-*)+初审人独立复现红(恰目标测试) | 心跳静默死亡 R-A-3 已闭环 |
| AC-3 | PASS | src/mloop/safety.py:137-146(_normcase=normcase+分隔符折回)+:165-167(首规则比对)；tests/test_safety.py::test_bare_directory_pattern_catches_case_variants_windows、::test_exact_pattern_catches_case_variant_file_windows(本机 Windows 实跑)；变异三连+初审人独立复现红 | POSIX 恒等不收紧，通配行为经 fnmatch 不回退(变异红档互证) |
| AC-4 | PASS | src/mloop/cli.py:297-301(eval_freeze 含 freeze_digest)+:442(goal_delete)；tests/test_cli.py::test_audit_rows_for_goal_delete_and_eval_freeze；本初审复跑 m2 冒烟输出当场可见 eval_freeze 行 | AC-G-3 清偿 |
| AC-5 | PASS | src/mloop/cli.py:986-1005(wrapup try/except ModelCallError→crash 台账行+wrapup_crash audit)+:1037-1038(crash→EXIT_USAGE=2)；tests/acceptance/test_m2_drills.py::test_drill_4_wrapup_model_failure_crash_row_exit_2 | X1 口径一致(含 stderr 无 Traceback 断言) |
| AC-6 | PASS | src/mloop/storage.py:649-654(read_ledger 读侧双检查)；cli.py:218-224 _eval_id_or_fail 五点位(:229/:242/:275/:308/:342 先校验后拼路径)+eval new 校验前置零残留(:229-233)+compare 变体名(:1077-1078)；tests/test_cli.py::test_eval_new_traversal_id_exits_2_with_zero_residue、::test_eval_and_goal_commands_reject_traversal_ids、::test_compare_traversal_variant_exits_2 | 校验单源 EVAL_ID_PATTERN(测试 import 不复制) |
| AC-7 | FAIL | 已落实 4/5：UUIDv7(tests/test_cli.py::test_trial_ids_are_uuid_v7+tests/test_approvals.py::test_generated_approval_id_is_uuid_v7)；fsync+iter 单调(storage.py:636-646+tests/test_storage.py::test_ledger_append_fsyncs_and_enforces_iter_monotonic)；interrupt 配对(loop.py:243-260+tests/test_loop.py::test_b5_interrupt_mid_batch_pairs_pending_tool_result)；message_start input_tokens(llm/clients.py:205-211+tests/test_llm_clients.py::test_stream_anthropic_message_start_input_tokens)。**未落实：tests os.chdir 全量改 monkeypatch.chdir——仅 test_m2_drills.py 完成(8→0)，6 文件 48 处存量原样(grep 实测: test_cli.py 24\|test_resume.py 8\|test_dashboard.py 6\|test_cli_m2.py 4\|test_lease_race.py 4\|test_doctor.py 2)，且 test_cli.py 较行 4 基准净增 2 处裸 chdir(无 try/finally)** | 任务包 TASK-7 B5 擅自收窄为单文件；笔记 §9 对账行仍标 ✅ 系超出实际范围的声称 |
| AC-8 | PASS | loop.py:192-201(每工作轮前 should_compact→compact→CONTEXT_COMPACTED)+LoopConfig.compact_trigger_tokens=200000(:90-92)；compaction.py:91-109(占位行 [tool result omitted: …])；tests/test_loop.py::test_ac_m4_8_loop_compacts_over_threshold_and_continues、::test_ac_m4_8_loop_under_threshold_never_compacts；tests/test_context.py::test_ac_m4_8_summarize_transcript_keeps_tool_result_placeholders、::test_ac_m4_8_placeholder_falls_back_to_call_id_when_call_outside_middle | 第 14 内核事件计数钉同步 |
| AC-9 | PASS | src/mloop/config.py 全文(load_run_defaults 五键三层覆盖 CLI>toml>5.4+正值校验+未知键忽略声明)；cli.py 熔断 circuit_breaker_tripped 新参+EvalRunner timeout 注入；tests/test_cli_m2.py::test_ac_m4_9_* 共 6 条 | T9 混合态读数缺口已被收口同树 407×2 覆盖(含本初审复跑) |
| AC-10 | PASS | src/mloop/cli.py:425-432(goal done 仅 report_only,他态 UsageError 退 2)；tests/test_cli_m2.py::test_ac_m4_10_goal_done_closes_report_only、::test_ac_m4_10_goal_done_refuses_non_report_only | lifecycle 同构，goal_done audit 自动入账 |
| AC-11 | PASS | src/mloop/cli.py:474-491(MLOOP_LIVE_MODEL!=1→UsageError,文案指引 D-6)；tests/test_llm_config.py::test_ac_m4_11_real_provider_refused_without_live_switch、::test_ac_m4_11_live_switch_with_external_config_constructs_offline、::test_ac_m4_11_live_switch_without_config_still_refused | 全离线;FakeProvider 路径不经此函数 |
| AC-12 | PASS | tmp/m4-live-smoke-r1.log(13 tokens/END_TURN/reply=OK)+tmp/m4-live-smoke-r1-attempt1-401.log(失败形态如实留档)+tmp/m4_live_smoke.py(凭证仅进程内存)；初审人独立 grep：三归档+全量新增行均无 key 形态 | 归档证据采信(初审人不重跑付费调用)；脚本 docstring 与代码换 key 不一致见盲区 |
| AC-13 | PASS | docs/judge-adopt-policy.md(七项声明表+沙箱六分项，存在且内容完整)；integrations 两 README 无「向上找」残留(python -I 表述均带系统级安装兼容性注)；docs/api_contract.md §2 已同步 | 沙箱层=政策文档显式后续里程碑，符合 AC 字面 |
| AC-14 | PASS | src/mloop/mcp.py:62-63(支持集常量)+:126-130(id 三型校验，bool 排除，null=通知放行)+:137-147(集内回显/集外回最新版)；tests/test_mcp.py::test_ac_m4_14_unknown_version_gets_server_latest_not_echo、::test_stdio_subprocess_protocol_tolerance；本初审复跑 m3 冒烟含 initialize 握手 17/17 | AC-M3-3 恰 3 工具闭集不回退；规格「协商错误或按最新版应答」两可，选后者且已登记 |
| AC-15 | PASS | tests/test_zero_deps.py(pkgutil 手工栈全子模块遍历+fresh subprocess+env 全替换+stdlib 过滤+__main__ 排除)；::test_ac_m4_15_every_submodule_is_third_party_free 含于本初审 407 门禁 | 原顶层哨兵保留；变异推演注记在案 |
| AC-G-1(随行) | PASS | pyproject dependencies=[] 不变；407 门禁含零依赖哨兵×2 | 每里程碑复跑口径 |
| AC-G-3(随行) | PASS | AC-4 审计行补齐后 D-7 四类动作集闭合(goal_delete/eval_freeze 本轮+lease_force/approve 存量)；budget raise/halt 审计在 m2 冒烟可见 | 二次确认语义存量不回退(冒烟 24/24 含 --yes 拒绝路径) |

## 范围漂移

- 规格文本零改写：docs/specs/mloop.md 自 M4 立项提交 0664ba7 起至 HEAD 零 diff(git log/diff 实测)，AC-M4-1..15 原文未被改写。
- src/tests 改动面与 TASK-1..15 一一对应(dashboard/goals/safety/cli/storage/loop/compaction/clients/mcp/approvals/types/errors/events+新模块 config.py=TASK-9)，无规格外功能模块。
- 无新增依赖:pyproject dependencies=[] 与 dev 依赖不变(pyproject 仅 +1 行 mloop-mcp console script，属行 4 收官链提交 46c00f6，非本轮)。
- c97745f..0664ba7 区间为行 4 收官/追认簿记(行 4 备注已载)，不计入本轮漂移；8355f81..HEAD 仅 session-state/ROADMAP 回写/1 个 tmp 证据日志，锚点树与 HEAD 代码等价——本初审门禁跑于 HEAD 即覆盖锚点 8355f81。
- tmp/ 大批证据入库(门禁 15 读数链/变异三连/付费冒烟/tty-n-leg 合成工作区含 61KB mloop.db 二进制)系既定证据留档实践，内容均为合成夹具，非功能漂移。

## 返工核对

- 不适用(返工依据=无)。

## 盲区

- AC-1 的 handler 连接超时(30s)与 daemon 线程模型为代码审读证据，无直接测试钉(离线难以注入挂起连接；验收包未将此项声明为减项)。
- AC-12 为归档采信：初审人不重跑付费调用；tmp/m4_live_smoke.py docstring 仍写「用 fallback_keys[0]」而代码已用 [1](一次性脚本注释未同步；换 key 过程在任务行/笔记 §6/踩坑 4 如实记录，401 归档完整，不构成不实陈述)。
- mcp stdio 探针依赖真子进程(笔记 §6 已披露)；零依赖哨兵的 env 全替换口径与环境(user-site/.pth)强耦合，换环境行为依赖笔记踩坑 2 的说明。
- 无人值守 8h 演练(G2)、worktree 隔离等均不在 M4 AC 集内，本行不判。
- notes §9 对账表 AC-M4-7 行的 ✅ 与实际实现范围不符(见逐条 AC-7)——对账表可信度需在返工时一并修正。

## 红线扫描

- 无。密钥形态：付费冒烟三归档+脚本+本轮全量新增行独立 grep 均净(key 仅经仓外凭证文件，路径引用非 key 材料)；真实数据目录：未碰(tmp/tty-n-leg/ws 为合成 demo 夹具)；fixture 真实文件：无(全 tmp_path/合成)；删除用户文件：diff 无 D 条目；git add -A 痕迹：171 个变更文件均为源码/测试/文档/证据，无 .gitignore 外杂物。

## 返工清单

- AC-M4-7 第 5 子项「tests os.chdir 全量改 monkeypatch.chdir」未落实。现象：仅 tests/acceptance/test_m2_drills.py 完成转换(8→0)，其余 6 文件 48 处 os.chdir 原样保留(test_cli.py 24——含本轮新增 2 处无 try/finally 的裸 chdir、test_resume.py 8、test_dashboard.py 6、test_cli_m2.py 4、test_lease_race.py 4、test_doctor.py 2)。期望：spec AC-M4-7 原文「全量」清零，`grep -rn os.chdir tests/` 归零。最小修复建议：各文件 helper(如 `_run`/`_run_in`/`_json_out`)加 monkeypatch 参数改 `monkeypatch.chdir(cwd)`，用例内裸 chdir 对改 monkeypatch.chdir(tmp_path 自动还原)，完成后复跑 `python scripts/gate.py` 全绿+grep 归零读数留档 tmp/。
- phase_05_notes.md §9 对账表 AC-M4-7 行按返工后实际范围如实更新(现「monkeypatch.chdir ✅」表述超出实际单文件范围)；若验收人选择按任务包 B5 口径收窄验收该子项，须作为减项显式登记并经人裁定(spec 为唯一依据，收窄不可由执行侧自定)。
