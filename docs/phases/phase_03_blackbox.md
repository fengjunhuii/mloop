# Phase 03 — M2 黑盒验收复核（blackbox r1）

> 复核人：黑盒验收复核员（独立于实现方）。日期：2027-01-01。
> 判据：docs/specs/mloop.md §7 AC-M2-1..10 原文。纪律：未读 src/ 实现代码（仅经命令输出、测试结果与包公开 API 的返回值观察行为）；docs/、tests/、scripts/ 可读。
> 复核工作目录：`tmp/bb-verify-r1/`（pytest 日志、G2/G3 演练日志、手工腿脚本与工作区全在此）。本轮未修改任何 tracked 文件（git status 中 `.harness/profile.md`、`docs/phases/phase_03_notes.md` 为并发 autopilot 外部活动，非本复核所动）。

## 0. 底座读数

- 命令：`python -m pytest -q tests/acceptance tests/test_goals.py tests/test_safety.py tests/test_approvals.py tests/test_doctor.py tests/test_cli_m2.py tests/test_template_m2.py tests/test_resume.py tests/test_lease_race.py`
- 读数：**85 passed in 73.45s (0:01:13)**，0 failed / 0 error（日志 `tmp/bb-verify-r1/pytest-m2-r1.log`）。注：85>61 系 `tests/acceptance/` 全目录顺带含 g1/m1 acceptance 三文件，无害。

## 1. 逐 AC 结论表

| AC | 验证命令与关键输出摘录 | 结论 |
|---|---|---|
| **AC-M2-1** G2 演练三 PASS | `python -I scripts/g2_drill.py --out tmp/bb-verify-r1/g2` → 退出码 0；`PASS 1 budget-exhaustion-must-stop`（outcome=budget_exhausted, status=done, ledger_rows=2 留痕）、`PASS 2 termination-and-crash-breaker`（dry ledger=0 行；resume exits=[2,2,1]，status=blocked，decisions=['crash','crash','crash']）、`PASS 3 kill-switch-claims-stop-5s`（stop_delta=0.48s，late_claims=0，status=paused/pause_reason=kill_switch）。日志归档 `tmp/bb-verify-r1/g2/g2-drill-20270101-035408.log`。套件同机制载体 tests/acceptance/test_m2_drills.py 三测在全绿 85 内 | **CONFIRMED**（Windows 本机；8h 场景为脚本自声明的压缩时钟等价版，见盲区 2） |
| **AC-M2-2** G3 计时 | `python -I scripts/g3_timing.py --out tmp/bb-verify-r1/g3` → 退出码 0；单行读数 `G3 venv=5.5s install=4.2s flow=7.0s total=16.7s <=1800s: yes`（日志 `tmp/bb-verify-r1/g3/g3-timing-20270101-035543.log`）。**Ubuntu CI 腿未产出**：本机无 Ubuntu 环境，仓内记录（docs/phases/phase_03_notes.md §执行级证据）该腿随行 1 CI 计费 blocked | **部分**：Windows 腿 CONFIRMED / Ubuntu 腿无法黑盒验证（环境不可达）→ 按原文「各一次」合并判定未闭环 |
| **AC-M2-3** 状态机全量 | 套件内 tests/test_goals.py 表驱动全绿：`test_b2_all_legal_edges_reachable` 断言遍历边集合 == 流转表全集；`test_b2_seven_states_all_visited` 七态全达；`test_b2_closeout_paths_never_stuck` 三收尾组合可达（report_only→done、blocked→archived/running）；`test_b2_illegal_transitions_refused` 17 条非法边逐条拒；CLI 面 `test_lifecycle_transitions_guarded_via_cli`（draft→archive 拒、pause→archive 准）在全绿 85 内 | **CONFIRMED** |
| **AC-M2-4** 断点恢复 | 套件内 tests/test_resume.py 全绿（本轮 85 内，Windows 本机实跑）：`taskkill /F` 强杀后 `run --resume` 续跑至 budget_exhausted；`(task,rep)` 单元无重复=计费一次；settlement 重放 `created=False`；audit 含 `lease_force_resume`。**kill -9 Ubuntu 腿未产出**（平台不可达） | **部分**：Windows 腿 CONFIRMED / Ubuntu 腿无法黑盒验证 → 双平台合并判定未闭环 |
| **AC-M2-5** lease 互斥 | 套件内 tests/test_lease_race.py 全绿（本轮 85 内）：两进程就绪屏障同窗起跑、轮询至双退，`sorted(codes)==[0,2]`、败者 stderr 含 "lease"，3 轮尝试 ≥1 轮时间重叠（反「串行假竞速」自检内置） | **CONFIRMED** |
| **AC-M2-6** denylist 硬拒 | 套件 tests/test_safety.py + test_approvals.py 全绿；另亲手复核（包 API 操作面）：`enforce_write` 直写 `.env` → `DenylistViolation`，消息含 X6a；**已批准的审批行**走 `apply_approved` 仍拒：`hard denylist hit: '.env' matches '.env' (X6a; cannot be approved past)`，workspace 无 .env 落盘（脚本 `tmp/bb-verify-r1/` 内联，套件对应 `test_b4_approved_replay_still_respects_denylist`/`test_b4_denylist_hit_is_pre_approval`） | **CONFIRMED**（审批不可越过成立） |
| **AC-M2-7** approve TTY 门 | 非 TTY 腿亲手跑（最小工作区 init→eval→freeze→goal new→包 API 入队 `apr-b0842b166b3a`）：`echo \| python -m mloop.cli approve y apr-…` → 退出码 **2**，报错 `approve y/n needs an interactive TTY (non-interactive calls refuse, X12)`；前后 `approve show` 均 `decision: None`（状态不变）。套件 test_cli_m2 同断言全绿。**TTY 正路径**：docs/ 全树无任何 png/jpg 截图归档；实现方笔记自述「人工腿待验收人冒烟（验收包 #8）」；需真人在真实控制台完成三选裁决并归档截图——本复核（非 TTY 会话）不可代办 | **部分**：非 TTY 腿 CONFIRMED / TTY 正路径人工腿未完成且无归档证据 → 按原文「两者合并判定通过」**暂不成立** |
| **AC-M2-8** 六模板加载 | 套件 test_template_m2.py 全绿（5 测）；另亲手表驱动：六份 JSON 复制到 `tmp/bb-verify-r1/tpl/copies/`，原件经公开入口 `load_template` 全载通过；逐一删 `termination` 后 `validate_template(template_from_json(...))` 六份全部 `TemplateError: template '<id>' missing required elements: ['termination'] (X13)`，报文含缺失要素名与 X13（脚本 `tmp/bb-verify-r1/tpl/check_termination.py`，退出码 0） | **CONFIRMED** |
| **AC-M2-9** doctor 三档 | 套件 test_doctor.py + test_cli_m2 doctor 分层测试全绿；另亲手注入夹具（`tmp/bb-verify-r1/tty/check_doctor.py`）：空目录→退出码 2 / score 0 / action "run init…"；健康示例仓（init→eval→check→freeze→goal new）→退出码 0 / score 100 / findings 0；注入 pending approval→退出码 1 / score 90 / finding "approvals: warn deduction 10" / top action 含 approve。0≤score≤100 与 top-3 行动字段两档输出均亲见 | **CONFIRMED** |
| **AC-M2-10** kill switch ≤5s | 本轮 G2 drill3 亲测；并直接读其工作区原始台账（`%TEMP%/g2-d3-esuvpvsk/repo/.mloop/audit.jsonl`，mtime 2027-01-01 03:54:19 与本轮吻合，副本归档 `tmp/bb-verify-r1/g2/g2-drill3-audit-r1.jsonl`）：halt 行 ts=1798746858.900、kill_switch_stop 行 ts=1798746859.384，**本人复算差值 0.484s ≤5s**；iteration_claim 共 1 次（ts 先于 halt），halt+5s 后领取=0；goal paused/pause_reason=kill_switch | **CONFIRMED**（实测记录已归档） |

## 2. 盲区清单（复核中观察到、AC 未写的行为/事实）

1. **G3「干净环境」不严格**：venv 以 `--system-site-packages` 创建，且本机 user site-packages 已有旧装 mloop 0.0.1（pip 日志 `Not uninstalling mloop … outside environment`）。脚本以「import 必须来自 venv site-packages」断言兜底（通过），读数有效，但字面「干净环境」纯净性弱于 AC 措辞。
2. **G2 的 8h 为压缩时钟等价版**：budget_rounds=2、0.05s/调用，由脚本自行声明；「机制不缩放」是声明而非我独立证明的命题。AC 字面的 8h 未逐字发生。
3. **drill3 的 kill switch 由测试注入**（write_audit(halt)+set_kill_flag），等价 `mloop halt` 语义；`mloop halt` 命令路径本身在套件内绿（阻断 run/新 goal 继承），但 ≤5s 延迟只在注入路径实测。
4. **load_safety 入参约定易踩坑**：传工作区根不生效，须传含 safety.yaml 的 `.mloop` 目录（以返回值观察证实：两种传法一次 denylist=() 一次=('.env',)）。我首轮手工腿即中招——非产品缺陷（CLI/测试约定一致），但属文档/易用面盲点。
5. **doctor tier1 单 finding 时 finding 文本与 top action 文本相同**；「top-3 封顶」行为仅多 finding 时可观察（套件 test_b4_top3_capped_at_three 已钉）。AC 字面「top-3 行动」在健康仓输出为 0 条（满分行无行动）——与「评分输出与 top-3 行动」措辞并存读需注意。
6. **演练临时工作区在系统 %TEMP% 未入仓**（tempfile.mkdtemp）：留痕的「台账」本体是临时目录里的 audit.jsonl/ledger；归档物=演练日志读数 + 我复制的原始审计行。仓库内无 drill 工作区原件。
7. pytest 指定命令实跑 85 测>指定 9 文件之和 61：`tests/acceptance/` 目录顺带含 g1/m1 acceptance——无害，但精确「指定文件读数」应为其中子集。
8. G3 脚本单跑只打印一行读数；AC 的「两行读数」=双平台各跑一行，本轮仅产出 Windows 行。

## 3. 收尾

已验证： AC-M2-1、AC-M2-3、AC-M2-5、AC-M2-6、AC-M2-8、AC-M2-9、AC-M2-10 七条整体 CONFIRMED（85 测全绿 + G2/G3 演练退出码 0 + 手工腿第一手证据）；AC-M2-2 Windows 腿、AC-M2-4 Windows 腿、AC-M2-7 非 TTY 腿三条局部 CONFIRMED。
未验证： AC-M2-2 Ubuntu CI 腿、AC-M2-4 Ubuntu kill -9 腿（平台不可达，无法黑盒验证）；AC-M2-7 TTY 正路径人工冒烟+归档截图（仓内无证据，需真人在真实控制台执行）；上述两半腿致 AC-M2-2/4/7 的合并判定均未闭环（无一条 FAILED）。
