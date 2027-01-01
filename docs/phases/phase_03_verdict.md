# 第 3 行 机器验收初审(run autopilot-20270101-151506,第 1 次)

结论： PASS

AC 总数： 10

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | 本初审第一手复跑 `python scripts/g2_drill.py --out`(克隆外 m2a-verify-r151506/g2-drill-run):PASS×3 exit 0——drill1 budget_exhausted/status=done/ledger_rows=2,drill2 dry 零行+3 crash→blocked,drill3 stop_delta=0.49s；executor 归档 tmp/g2-drill-run/g2-drill-20270101-052751.log 同读数；防回归载体 tests/acceptance/test_m2_drills.py 在本初审聚焦复跑(88 passed)与全量门禁(321×2)内实跑绿 | 三项留痕入台账已核；「8h」为脚本自声明压缩时钟等价版(笔记 §2.7)，见盲区 |
| AC-2 | PASS | 本初审第一手复跑 `python scripts/g3_timing.py --out`(克隆外)：total=19.9s≤1800s exit 0，产出含 Wilson 区间的 compare 报告；executor 归档 17.3s(tmp/g3-timing-run/g3-timing-20270101-052808.log)；上轮验证者独立读数 17.7s/18.7s、黑盒 16.7s——共 5 个独立 Windows 读数 | 按 D-13(用户裁定，规格 §8.2)以 Windows 本地证据验收；Ubuntu 腿=回归参考且 CI run 53084212858 gate ubuntu 实跑 success(tmp/ci-legs-m2a/)；「干净环境」非严格见盲区 |
| AC-3 | PASS | tests/test_goals.py::test_b2_all_legal_edges_reachable / test_b2_seven_states_all_visited / test_b2_closeout_paths_never_stuck / test_b2_illegal_transitions_refused + test_cli_m2.py::test_f03——全部在本初审聚焦复跑(88 passed)与全量门禁(321 passed×2)内实跑绿 | 表驱动 14 合法边+非法边拒+收尾组合零卡死；黑盒 r8 CONFIRMED 佐证 |
| AC-4 | PASS | tests/test_resume.py::test_b4_kill_then_resume_single_billing(taskkill /F 实杀子进程→--resume 续跑、(task,rep) 无重复=计费一次)+ test_f01_resume_redoes_partial_iteration_on_fresh_reps(杀窗孤儿全新 rep)——本初审聚焦复跑实跑绿；POSIX kill -9 腿为平台条件腿，CI run 53084212858 ubuntu-latest 实跑 success(tmp/ci-legs-m2a/run-53084212858-summary.md) | 按 D-13 以 Windows 腿验收，POSIX 腿实测已绿为回归参考；注：test_f01 即台账族 9 次抖动的常挂用例，本初审全量两连绿+聚焦绿均未触发 |
| AC-5 | PASS | tests/test_lease_race.py::test_b1_double_start_exactly_one_wins(双进程就绪屏障同起+重叠证明，sorted(codes)==[0,2])+ 心跳续约三用例+run lost 接线用例——本初审聚焦复跑与全量 321×2 内实跑绿 | 重叠证明与 decisive≥1 断言源码亲核(tests/test_lease_race.py:138-174)——竞争真实发生才判互斥 |
| AC-6 | PASS | tests/test_safety.py::test_b3_hit_raises_denylist_violation_named_x6a + tests/test_approvals.py::test_b4_approved_replay_still_respects_denylist / test_b4_denylist_hit_is_pre_approval + F-09 严格解析用例——本初审聚焦复跑实跑绿 | 已批准审批回放仍拒(X6a 不可审批越过)；黑盒 r8 亲手复验佐证 |
| AC-7 | PASS | 非 TTY 腿：tests/test_cli_m2.py isatty=False 三用例+本初审第一手冒烟 24/24(exit=2 且 decision 仍 NULL 断言亲见)；TTY 正路径腿：tmp/tty-leg-m2a/console-transcript.txt+run-summary.md(stdin.isatty=True 基线读数，`approve y apr-b5278373dfd1` exit 0,decision None→approved/decided_by=human/decided_at 落库前后对照) | 「归档截图」以完整控制台转录为等价物证(无 GUI 会话产不出窗体截图)，差异显式披露并经用户授权(「全自动执行后续任务」)；两腿合并判定成立 |
| AC-8 | PASS | tests/test_template_m2.py::test_b1_all_six_templates_load + test_b2_removing_termination_refuses_with_element_name(逐模板删 termination,断言报文含 termination 与 X13)+ NEVER STOP 变体拒载——本初审聚焦复跑实跑绿；六 JSON 落盘亲验(src/mloop/assets/templates/) | 表驱动；断言形态源码亲核；黑盒另亲手逐一删要素复验 CONFIRMED |
| AC-9 | PASS | tests/test_doctor.py::test_b4_healthy_example_repo_scores_full / test_b4_warning_tier_pending_approval / test_b4_blocking_tier_missing_workspace / test_b4_blocking_tier_corrupt_db + tests/test_cli_m2.py doctor 退出码分层——本初审聚焦复跑实跑绿；冒烟 doctor score=100/exit_code=0 亲见 | 0/1/2 三档注入夹具分别触发；黑盒亲手注入 0/90/2 三档佐证 |
| AC-10 | PASS | 本初审第一手 g2_drill drill3 stop_delta=0.49s≤5s、late_claims=0、status=paused/pause_reason=kill_switch(经 `mloop halt` CLI 真入口，scripts/g2_drill.py:195 已核；audit halt/kill_switch_stop 双时间戳差口径，scripts/g2_drill.py:199-217 已核)；executor 归档 0.46s(r10)/0.44s(r9)+黑盒复算 0.484s | 与 AC-1 同源双载体(脚本+pytest);r10 在心跳在跑的真实 run 路径复测 |

补充读数：本初审独立复跑 `python scripts/gate.py` 两连绿(克隆外留档 m2a-verify-r151506/gate-run1.log、gate-run2.log)= **321 passed + ruff(src tests scripts) All checks passed + mypy 35 文件 clean → gate PASSED,exit 0 ×2**(132.3s/140.9s)，与 executor r1 两连绿(tmp/gate-151506-r1-run1/2.log)一致；冒烟 `python scripts/m2_smoke.py` 第一手复跑 24/24 exit 0；聚焦复跑 9 个 AC 承载测试文件 88 passed exit 0；G2/G3 第一手复跑读数见 AC-1/AC-2 行。全程只读+克隆外落盘，收尾 `git status` 零改动(HEAD=04432c4)。

## 范围漂移

- 规格改动：1bff693..HEAD 区间 docs/specs/ 仅 §8.2 新增 D-7..D-16 十行(用户 AskUserQuestion 授权/waived 收编的用户裁定登记，含本行验收口径 D-13 与重验格式口径 D-14)；§7 验收标准正文逐字未动(`git diff 1bff693..HEAD -- docs/specs/` 全文核验)——用户批准的登记，非执行者漂移。
- 代码面：区间内 src/tests/scripts 改动即 M2 控制面+资产本体(F2/F4/F5 切片，38 文件+5646/-905)；pyproject 仅 package-data 增 `assets/templates/*.json`,dependencies=[] 未动，零新增运行时依赖(零依赖门在全量 321 套件内绿)。
- rw7 收口(3aad60d)以来代码面零改动(`git diff 3aad60d..HEAD -- src tests scripts pyproject` 为空)——返工链(rw7 登记→菜单 A 落地→r1 机器重验)确为环境面+文档面。
- 0c82755 后 CI 仅 +12 行(g3-timing 作业迁 windows-latest,D-13 一致回归作业)；tests/fixtures 区间 diff 为空；唯一删除文件=src/mloop/assets/optimize_loop.py(被六模板 JSON 替代，F4.2 范围内，笔记 §4 声明)。
- 轻微：大纲行 3 SHA 列=3aad60d,r1 收口提交 04432c4 无法自引(惯例：下一轮提交刷新)——不判问题。

## 返工核对

- 依据=冒烟门(profile.gate)未过(runner 冒烟 s001,台账族第 9 次单发，菜单 A 排除落地后 3 分钟首复发；按打回原因为准)。逐点：
- 点 1 冒烟门复绿：**落实**——本初审第一手门禁两连绿 321 passed×2+ruff+mypy 全绿 exit 0×2(自跑，与 executor tmp/gate-151506-r1-run1/2.log 双源一致)+冒烟 24/24 exit 0(自跑，与 tmp/m2-smoke-151506-r1-console-r1.log 双源一致)；s001 单发定性佐证=聚焦复跑绿(tmp/gate-151506-r1-focus-run1.log,1 passed 4.13s),本初审全量两连绿+聚焦绿同未复触发。
- 点 2 返工只动依据点名处：**落实**——按 rw7 菜单 A 落地协议(环境面处置，人已裁定解除)收口，零代码改动亲核(3aad60d..HEAD 代码面 diff 为空)；无顺手扩范围。
- 点 3 台账与升级判据登记：**落实**——.harness/flaky-ledger.md 第 5 行(第 9 次+处置+判据第 3 版)、阶段笔记「返工轮 r1 记录」节、验收包 #8⑮ 三处同文在位。

## 盲区

- AC-1 的「无人值守 8h」为压缩时钟等价版(budget_rounds=2+0.05s/call,脚本自声明缩放；必停/熔断/≤5s 语义声明不缩放)——字面 8h 未逐字发生。
- AC-2「干净环境」非严格：venv 带 --system-site-packages、本机 roaming 有旧装 mloop 0.0.1(pip 日志明示不卸载)；import 来源已以 venv 路径前缀断言钉死，残余=构建后端来自外层环境。
- AC-7 截图以控制台转录替代(无 GUI 会话)；裁决演示走三选中的 y 一选(三选能力面由套件 n/--always 用例承载)。
- 环境抖动族未根除：Windows %TEMP% AV 持锁族累计 9 次，字段持锁者在 Win32 层未钉死(rw6 探针口径)，Defender 排除落地 3 分钟后同签名复发(r1 s001)——本初审四类第一手读数全绿为当前时点读数，不构成稳态保证；升级判据第 3 版(再挂同签名→环境隔离评估，运维面)与「单发容忍流程(rw7 菜单 B 型)」均待人追认/人明示。
- CI g3-timing windows-latest 作业的绿读数尚未归档——D-13 下仅为回归参考，不作验收依据。
- 执行者披露的封口残余：resume 接管门 PID 复用误判窗(TTL 600s 界定)、心跳周期间隔(200s)内单迭代 force 窗、compare 读侧不复查绕过 Store API 直改 DB 的 trial 行(Store 写入口已封+mutation 三连)、report-only 执行模式缓 M3(warn 降级已落状态边+停迭代)。
- mloop.toml 零读取点(quota 覆盖消费未接线，列 M3);F-15/F-16 列 M3 候选(D-16);paused(provider_error/eval_invalid) 不可达形态已由 D-11 收编。
- 变异检查：规格未把变异检查派给验收，本初审未重做；rw5/rw6 mutation 三连读数(tmp/mutation-rw5-store-retry-*、tmp/mutation-rw6-rmtree-*、tmp/mutation-rw6-judgeenv2-*，均绿/红/绿)在位核对。
- 冒烟门 runner 侧日志属执行者过程面(按验收边界未读)，本初审以自己第一手门禁+冒烟读数为准。

## 红线扫描

- 无。密钥：全仓 grep 无真实 key 形态命中(仅离线占位 sk-offline-test-key 与 D-6 仓外路径的文档引用)；git ls-files 无 .env/凭证类文件入库。真实数据目录未碰(测试/演练/冒烟/TTY 腿均在 %TEMP% 沙箱，证据归档在 tmp/)；fixture 未用真实文件(tests/fixtures 区间 diff 为空)；无用户文件删除(唯一删除=仓内源文件模板化替换)；提交树无 __pycache__/.pyc/OS 杂物(__pycache__ 在 .gitignore,git status 干净)，tmp/ 329 文件入库为前序里程碑延续的证据归档惯例(大纲证据链接直接引用)，非 git add -A 杂物；本初审全程只读+克隆外落盘，收尾 `git status` 零 tracked 改动。

## 返工清单

- 无
