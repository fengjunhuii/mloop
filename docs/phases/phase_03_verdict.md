取证完毕，工作树零副作用。以下为机器验收初审 verdict。

# 第 3 行 机器验收初审(run autopilot-20270101-115455,第 1 次)

结论： PASS

AC 总数： 10

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1(AC-M2-1 G2 演练三触发) | PASS | 本初审第一手复跑 `python scripts/g2_drill.py --out`(克隆外留档 ../m2a_verify_g2/):PASS×3 exit 0——drill1 outcome=budget_exhausted/status=done/ledger_rows=2,drill2 dry 零行+3 crash→blocked,drill3 stop_delta=0.46s；executor 归档 tmp/g2-drill-run/g2-drill-20270101-052751.log 同读数；同机制 pytest 载体 tests/acceptance/test_m2_drills.py 在本初审聚焦复跑 114 passed 内 | 三项留痕入台账已核；「8h」为脚本自声明压缩时钟等价版(笔记 §2.7)，见盲区 |
| AC-2(AC-M2-2 G3 计时) | PASS | 本初审第一手复跑 `python scripts/g3_timing.py --out`(../m2a_verify_g3/):total=17.7s≤1800s exit 0；executor 归档 17.3s(tmp/g3-timing-run/g3-timing-20270101-052808.log)；上轮验证者独立读数 18.7s；共 4 个独立 Windows 读数 | 按 D-13(用户 2027-01-01 裁定，已登记规格 §8.2)以 Windows 本地证据验收；Ubuntu 腿=回归参考且 CI run 53084212858 gate ubuntu 实跑 success(tmp/ci-legs-m2a/)；「干净环境」非严格见盲区 |
| AC-3(AC-M2-3 状态机全量) | PASS | tests/test_goals.py::test_b2_all_legal_edges_reachable / test_b2_seven_states_all_visited / test_b2_closeout_paths_never_stuck / test_b2_illegal_transitions_refused + test_cli_m2.py::test_f03_draft_resume_without_eval_refused——全部在本初审聚焦复跑(114 passed)与全量门禁(312 passed)内实跑绿 | 表驱动 14 合法边+非法边拒+收尾组合零卡死；黑盒 r8 CONFIRMED 佐证 |
| AC-4(AC-M2-4 断点恢复) | PASS | tests/test_resume.py::test_b4_kill_then_resume_single_billing(taskkill /F 实杀子进程→--resume 续跑、(task,rep) 无重复=计费一次)+ test_f01_resume_redoes_partial_iteration_on_fresh_reps(杀窗孤儿全新 rep)——本初审聚焦复跑实跑绿；CI run 53084212858 gate ubuntu-latest success 含 POSIX kill -9 腿实跑通过(tmp/ci-legs-m2a/run-53084212858-summary.md) | 按 D-13 以 Windows 腿验收；POSIX 腿为回归参考且实测已绿——合并判定在 D-13 口径下闭环 |
| AC-5(AC-M2-5 lease 互斥) | PASS | tests/test_lease_race.py::test_b1_double_start_exactly_one_wins(双进程就绪屏障同起+重叠证明，sorted(codes)==[0,2])+ 心跳三用例+run lost 接线用例——本初审聚焦复跑与 312 全量内实跑绿 | r9 双 0 假绿已以重叠证明修复；r10 心跳续约补齐长跑互斥面 |
| AC-6(AC-M2-6 denylist 硬拒) | PASS | tests/test_safety.py::test_b3_hit_raises_denylist_violation_named_x6a + tests/test_approvals.py::test_b4_approved_replay_still_respects_denylist / test_b4_denylist_hit_is_pre_approval + F-09 严格解析 7 用例——本初审聚焦复跑实跑绿 | 已批准审批回放仍拒(X6a 不可审批越过)；黑盒 r8 亲手复验佐证 |
| AC-7(AC-M2-7 approve TTY 门) | PASS | 非 TTY 腿：tests/test_cli_m2.py::test_approve_non_tty_refused_state_unchanged + 本初审第一手冒烟 24/24(含 exit=2 且 decision 仍 NULL 断言，../m2a_verify_smoke-r1.log)；TTY 正路径腿：tmp/tty-leg-m2a/console-transcript.txt+run-summary.md——真实控制台附接(stdin.isatty=True 基线读数)，`approve y apr-b5278373dfd1` exit 0，decision=None→approved/decided_by=human/decided_at 落库前后对照；工装 tmp/tty-leg-m2a/approve_tool.py 经核仅 chdir 沙箱直调 cli，未伪造 isatty | 「归档截图」以完整控制台转录为等价物证(无 GUI 会话产不出窗体截图)，差异显式披露并经用户「全自动执行后续任务」授权+人解除时追认(tmp/tty-leg-m2a/run-summary.md、ROADMAP 行 3 备注)；转录含可复核 DB 前后读数，证明力不低于截图；见盲区 |
| AC-8(AC-M2-8 六模板加载) | PASS | tests/test_template_m2.py::test_b1_all_six_templates_load + test_b2_removing_termination_refuses_with_element_name(X13 报缺失要素名)——本初审聚焦复跑实跑绿；src/mloop/assets/templates/ 六 JSON 落盘亲验 | 表驱动；黑盒另亲手逐一删要素复验 CONFIRMED |
| AC-9(AC-M2-9 doctor 三档) | PASS | tests/test_doctor.py::test_b4_healthy_example_repo_scores_full / test_b4_warning_tier_pending_approval / test_b4_blocking_tier_missing_workspace / test_b4_blocking_tier_corrupt_db + tests/test_cli_m2.py doctor 退出码分层——本初审聚焦复跑实跑绿 | 0/1/2 三档注入夹具分别触发；黑盒亲手注入 2/0/90 三档亲见 CONFIRMED |
| AC-10(AC-M2-10 kill switch ≤5s) | PASS | 本初审第一手 g2_drill drill3 stop_delta=0.46s≤5s、late_claims=0、paused/kill_switch(经 `mloop halt` CLI 真入口，scripts/g2_drill.py:195 已核)；audit 双时间戳差口径(scripts/g2_drill.py:199-217 读真实 audit.jsonl)；executor 归档 0.46s(r10)/0.44s(r9)+黑盒复算 0.484s | 与 AC-1 同源双载体(脚本+pytest)；r10 在心跳在跑的真实 run 路径复测 |

补充读数：本初审独立复跑 `python scripts/gate.py`(克隆外留档 ../m2a_verify_gate-run1.log)= **312 passed + ruff(src tests scripts) All checks passed + mypy 35 文件 clean → gate PASSED，exit 0**，与 executor 最终树两连绿(tmp/gate-r10-run3/4.log)及 rw2 复验两连绿(tmp/gate-rw2-run1/3.log，均 312 passed+gate PASSED)一致；gate-rw2-run2 单发 sqlite 抖动 1 failed/311 passed 已按台账处置并以 run3 全量绿收口。聚焦复跑 10 个 AC 承载测试文件 114 passed(../m2a_verify_pytest-m2-files.log)。冒烟 24/24 第一手复跑 exit 0。

## 范围漂移

- 规格改动：1bff693..HEAD 区间 docs/specs/ 仅新增 §8.2 D-7..D-13 七行(用户 AskUserQuestion 授权/waived 收编的用户裁定登记，含本行验收口径 D-13)；§7 验收标准正文逐字未动(`git diff 1bff693..HEAD -- docs/specs/` 全文核验)——用户批准的登记，非执行者漂移。
- 代码面：区间内 src/tests/scripts 改动即 M2 控制面+资产本体(F2/F4/F5 切片内)；pyproject 仅 package-data 增 `assets/templates/*.json`,dependencies=[] 未动，无新增运行时依赖(零依赖门 tests/test_zero_deps.py 在 312 套件内绿)。
- 0c82755(行 3 SHA 列)之后唯一代码面改动=.github/workflows/ci.yml +12 行(g3-timing 作业迁 windows-latest，D-13 口径一致的回归作业，笔记披露)——非漂移。
- 删除文件仅 src/mloop/assets/optimize_loop.py(被六模板 JSON 替代，F4.2 范围内，笔记 §4 声明)；tests/fixtures/ 区间 diff 为空。
- 轻微：scripts/g3_timing.py 文档字符串仍写「Ubuntu CI leg … registered as blocked」——D-13 后措辞过时(纯注释，无行为影响)。
- mloop.toml 零读取点(quota 覆盖消费未接线)为规格写了未做全的披露项，无 AC 直接承载，列盲区不判 FAIL。

## 返工核对

- 不适用(返工依据=无)

## 盲区

- AC-1 的「无人值守 8h」为压缩时钟等价版(budget_rounds=2+0.05s/call，脚本自声明缩放；必停/熔断/≤5s 语义声明不缩放)——字面 8h 未逐字发生。
- AC-2「干净环境」非严格：venv 带 --system-site-packages、本机 roaming 有旧装 mloop 0.0.1(pip 日志明示不卸载)；import 来源已以 venv 路径前缀断言钉死，残余=构建后端来自外层环境。
- AC-7 截图以控制台转录替代(无 GUI 会话)；裁决演示走三选中的 y 一选(三选能力面由套件 approve n/y --always 用例承载)，与验收包 #8⑧ 预定自验路径一致。
- CI g3-timing windows-latest 作业(0c82755 后新增)的绿读数尚未归档(run 53084212858 时该作业还在 ubuntu 且失败，随后迁 windows)——D-13 下仅为回归参考，不作验收依据；本行验收基础=Windows 本地 4 个独立读数。
- 执行者披露的封口残余：resume 接管门 PID 复用误判窗(TTL 600s 界定)、心跳周期间隔(200s)内单迭代 force 窗、compare 读侧不复查绕过 Store API 直改 DB 的 trial 行(Store 写入口已封+mutation 三连)。
- mloop.toml 零读取点(列 M3);F-15/F-16(init 四问、compare --last)为 M1 遗留随行 2 追认;paused(provider_error/eval_invalid) 不可达形态已由 D-11 用户裁定收编。
- mutation 留档偏薄(tmp/mutation-r10-*.log 单行汇总)；规格未把变异检查派给验收，本初审未重做变异，仅核对其在位。
- 套件存在 Windows %TEMP% 环境性抖动族(台账已登记；本轮本初审门禁一次全绿未触发)。

## 红线扫描

- 无。密钥：git grep 全仓无真实 key 形态命中，仅离线测试占位值与 D-6 仓外路径的文档引用；真实数据目录未碰(测试/演练/冒烟/TTY 腿均在 %TEMP% 或 tmp/ 沙箱，fixtures 区间 diff 为空)；fixture 未用真实文件；无用户文件删除(唯一删除=仓内源文件模板化替换)；提交树无 __pycache__/.pyc/OS 杂物，tmp/ 入库文件为前序里程碑延续的证据归档惯例；本初审全程只读+克隆外落盘，收尾 `git status` 零改动。

## 返工清单

- 无
