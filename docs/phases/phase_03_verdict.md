# 第 3 行 机器验收初审(run autopilot-20270101-111415,第 1 次)

结论： FAIL

AC 总数： 10

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-M2-1 | PASS | scripts/g2_drill.py 本初审第一手复跑 3 PASS(exit 0,归档 ../m03_verify_g2/)；executor 归档 tmp/g2-drill-run/g2-drill-20270101-052751.log(PASS×3)+ tests/acceptance/test_m2_drills.py 同机制载体在 312 套件内 | 三项留痕入台账已核(drill1 outcome=budget_exhausted/status=done/ledger_rows=2;drill2 dry 零行+熔断 blocked;drill3 audit 双时间戳)；8h 为声明缩放版(笔记 §2.7)，见盲区 |
| AC-M2-2 | BLOCKED | Windows 腿：本初审第一手 G3 复跑 total=18.7s≤1800s exit 0(../m03_verify_g3/)；executor 归档 17.3s(tmp/g3-timing-run/)+r9 16.9s 同留 | Ubuntu CI 干净环境腿未产出——随大纲行 1 GitHub 计费 blocked_on；AC 原文「两行读数」合并判定未闭环，本地证据不足以判 PASS |
| AC-M2-3 | PASS | tests/test_goals.py::test_b2_all_legal_edges_reachable / test_b2_seven_states_all_visited / test_b2_closeout_paths_never_stuck(三收尾组合为 0)/ test_b2_illegal_transitions_refused + test_cli_m2.py::test_f03_draft_resume_without_eval_refused(draft→running 边条件) | 表驱动 14 合法边+非法边拒；我方 pytest 复跑该文件全绿 |
| AC-M2-4 | BLOCKED | Windows 腿 PASS：tests/test_resume.py::test_b4_kill_then_resume_single_billing(taskkill /F 实跑，(task,rep) 无重复=计费一次)+ test_f01_resume_redoes_partial_iteration_on_fresh_reps(杀窗孤儿全新 rep) | POSIX kill -9 腿为平台条件激活、本环境(Windows)未产出，CI 腿随行 1 blocked——双平台合并判定未闭环 |
| AC-M2-5 | PASS | tests/test_lease_race.py::test_b1_double_start_exactly_one_wins(双进程+重叠证明，sorted(codes)==[0,2])+ r10 心跳三用例(test_lease_heartbeat_keeps_long_run_alive / test_lease_heartbeat_detects_forced_takeover 等) | 我方复跑全绿；r9 双 0 假绿已以重叠证明修复 |
| AC-M2-6 | PASS | tests/test_safety.py::test_b3_hit_raises_denylist_violation_named_x6a + tests/test_approvals.py::test_b4_approved_replay_still_respects_denylist / test_b4_denylist_hit_is_pre_approval + F-09 严格解析 7 用例 | 已批准审批回放仍拒(X6a 不可越过)；黑盒亲测佐证 |
| AC-M2-7 | BLOCKED | 非 TTY 腿 PASS：tests/test_cli_m2.py::test_approve_non_tty_refused_state_unchanged + 本初审第一手冒烟(exit=2 且 decision 仍 NULL，tmp/m2-smoke-r10-console-r1.log 同读数 24/24) | TTY 正路径人工腿(真实控制台三选裁决+归档截图)未发生：全仓 Glob 无 png/jpg 归档物；AC 原文「两者合并判定通过」未闭环 |
| AC-M2-8 | PASS | tests/test_template_m2.py::test_b1_all_six_templates_load + test_b2_removing_termination_refuses_with_element_name(X13 报缺失要素名)+ src/mloop/assets/templates/ 六 JSON 落盘核验 | 表驱动；黑盒另亲手逐一删要素复验 |
| AC-M2-9 | PASS | tests/test_doctor.py::test_b4_healthy_example_repo_scores_full / test_b4_warning_tier_pending_approval / test_b4_blocking_tier_missing_workspace / test_b4_blocking_tier_corrupt_db + tests/test_cli_m2.py::test_doctor_exit_codes_three_tiers | 0/1/2 三档注入夹具分别触发；top-3 封顶用例在内 |
| AC-M2-10 | PASS | 本初审第一手 g2_drill drill3 stop_delta=0.52s≤5s(late_claims=0，paused/kill_switch)；executor 归档 0.46s(r10)/0.44s(r9，经 mloop halt CLI 真实入口，scripts/g2_drill.py:195 已核) | audit 两行时间戳差口径与 AC 原文一致；r10 在心跳在跑的真实 run 路径复测 |

补充读数:本初审独立复跑 `python scripts/gate.py`(克隆外留档)出现 4 failed/308 passed，单独复跑 pytest 1 failed/311 passed(且非同批用例)，聚焦复跑 5 用例 7/7 全绿——失败形态为 `sqlite3.OperationalError`(Store 连接)与判据临时目录 rmtree `WinError 145`，属 Windows %TEMP% 环境抖动族(首轮与冒烟/演练并发跑放大；与 .harness/flaky-ledger.md 首条同族)，executor 归档 r10 两连绿(tmp/gate-r10-run3/4.log,312 passed+ruff+mypy×2)与聚焦复绿共同支撑上表 PASS 判定；非 AC 机制失败。

## 范围漂移

- 规格未被改动：`git diff 1bff693..HEAD -- docs/specs/` 为空；无被改写的验收条目。
- 无新增运行时依赖：pyproject 仅 package-data 增 `assets/templates/*.json`；零依赖门(test_zero_deps)在套件内绿。
- 轻微:audit.jsonl 为规格 §5.1 布局之外的存储物——执行侧按 spec_changes 禁区未动规格、以拟 D-7 报用户追认(验收包 #8⑨)，属报批中的规格外新增，不算违规但待人裁。
- 声明性缩水两处(执行者披露):report-only 执行面缓 M3(状态边+停迭代已落地，§2.8)、mloop.toml 零读取点(quota 覆盖消费未接线，列 M3)——属「规格写了未做全」，无 AC 直接承载，列盲区。
- 1bff693..HEAD 区间另含行 2 追认/委托专家评审 docs(c7b6a64、4684aba)与本行 ledger 收口提交(5acd440)——非本行漂移。

## 返工核对

- 不适用(返工依据=无)

## 盲区

- G2 的「8h」为压缩时钟等价版(budget_rounds=2+0.05s/call，脚本自声明缩放；guardrail 语义声明不缩放但字面 8h 未发生)——AC 原文「无人值守 8h」措辞未逐字满足。
- G3「干净环境」非严格：venv 带 --system-site-packages、roaming 有旧装 mloop 0.0.1(pip 日志明示不卸载)；import 来源已以 venv 路径前缀断言钉死，残余=构建后端来自外层环境。
- 套件在本机存在环境性抖动族(见逐条验收补充读数)：建议后续把判据 judge 子进程的 __pycache__ 写入与 TemporaryDirectory 清理隔离(如 PYTHONDONTWRITEBYTECODE)以消除 WinError 145 竞态。
- mutation 留档偏薄:tmp/mutation-r10-*.log 仅单行 pytest 汇总(无命令行、无失败用例名)；baseline 选择集(31)与变异/还原选择集(26)不一致；三连形态自洽但复核成本高。规格未把变异检查派给验收，本初审未重做变异。
- 执行者已披露的封口残余:resume 接管 PID 复用误判窗(TTL 600s 界定)、心跳周期间隔内单迭代 force 窗、compare 读侧不复查绕过 Store API 直改 DB 的 trial 行。
- 4+2 条待人裁:F-04 熔断口径(连续尾 vs §5.4 生命周期累计，规格内双口径)、F-07 quota per-run 口径、F-08 审批门粒度、F-14 pause_reason 不可达形态;F-15(init 四问)/F-16(compare --last)M1 遗留随行 2 追认。
- 本环境不可验证:AC-M2-2/4 的 Ubuntu CI 腿、AC-M2-7 真实控制台人工腿(见逐条 BLOCKED)。

## 红线扫描

- 无。密钥:src/tests/scripts/docs/tmp 全查，仅离线测试占位 key(tests/test_llm_config.py:42 防泄漏断言用假值)与 D-6 仓外路径引用，无真实 key;真实数据目录未碰:测试/演练/冒烟均在 %TEMP% 沙箱，tests/fixtures 本区间 diff 为空，唯一删除文件=仓内源文件 src/mloop/assets/optimize_loop.py(被六模板 JSON 替代，笔记 §4 声明)；提交树无 __pycache__/.pyc/OS 杂物(tmp/ 226 个证据文件为前序里程碑延续的归档惯例)；本初审全程只读+克隆外落盘，收尾 `git status` 干净。

## 返工清单

- AC-M2-2 第二行读数:现象=仅 Windows 一行计时读数(17.3s/18.7s)，Ubuntu CI 干净环境腿未产出，「两行读数」未闭环；期望=Ubuntu 干净环境从 pip install 到首份 compare 报告的计时读数一行(≤30min);最小修复=待大纲行 1 GitHub 计费 blocked_on 解除后，在 Ubuntu CI job(或手动 workflow)跑 scripts/g3_timing.py 产出第二行并归档日志。
- AC-M2-4 POSIX 腿:现象=kill -9 强杀腿按平台条件仅在非 Windows 激活(tests/test_resume.py:3 注明 CI leg pending row-1)，本环境不可达；期望=Ubuntu 上该腿实跑绿并留档；最小修复=同上 CI 解封后随 CI job 全量跑 tests/test_resume.py 并归档日志(断点续+计费一次断言随腿生效)。
- AC-M2-7 TTY 人工腿:现象=真实控制台三选裁决生效冒烟与截图未发生，仓内无归档物(全仓无 png/jpg);期望=验收人在真实控制台对含 pending 审批的仓执行 `mloop approve y <id>` 确认裁决生效并归档截图；最小修复=人工执行后将截图与读数归档进仓(docs/phases/ 或 tmp/)并在阶段笔记 AC 对账表回写。
