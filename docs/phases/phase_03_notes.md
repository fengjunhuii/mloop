# 阶段笔记：M2 控制面+资产（phase_03）

> 执行：autopilot-20270101-005619 r7（实现主体）+ r8（修复/演练/收口）+ r9（独立评审 20 发现处置收口），无人值守模式（门 1 已过，规格不动；行收口写 ⏳ 不翻 ✅）。

## 1. 目标与范围

- 规格切片：docs/specs/mloop.md §3.1 F2（控制面）/F4（资产库）/F5（doctor/预算/guardrail）+ §4.1/4.2 + §5.1/5.2/5.3/5.4 + §7 AC-M2-1..10。
- 任务包：docs/tasks/M2-control-plane-assets-tasks.md（TASK-1..16，ITEM 18/18 全落）。
- 含 M1 移交首修 GAP-1（eval check 对冻结未篡改 eval 不得降级 validity，TASK-1）。
- 目标：确定性控制面（denylist/七态状态机/todo/quota/审批/lease/kill switch）+ 资产库（六模板 JSON/doctor）达成 AC-M2-1..10 本地证据面。

## 2. 设计决策

1. **控制面零 LLM**：`should_run` 为纯确定性门（goals.py），六查 kill→status→eval 绑定→审批队列→（quota gauge per-run 口径，见下）→返回 (bool, reason)，构造上不可能发起模型调用。
2. **quota 口径**：预算 gauge 为 per-run（M1 口径延续），持久化 budget_state 供 doctor/budget 展示；run 前拒绝不读持久化 gauge（新 run 新 gauge），耗尽在 run 循环内由 consume_round 确定性生效（goals.py should_run docstring 载明）。
3. **状态机唯一入口**：GOAL_TRANSITIONS 表 = 规格 4.2 全集（7 态 14 边），一切状态变更过 transition_goal（表驱动校验 + pause_reason 枚举守卫）；CLI lifecycle 与 run 路径均无旁路。
4. **denylist 在前、审批在后（X6a/X6b 顺序）**：enforce_write 先 denylist 后 max_files；审批回放（apply_approved allow-once）再次过 workspace guard + denylist——审批永不越过硬拒。
5. **lease CAS 保持 M1 语义**：单条 UPDATE + rowcount 判定（事务内）；--resume 对 stale lease 强制接管并 audit 留痕（lease_force_resume）。
6. **lease race 用例的「重叠证明」**：Windows 时间片（~20-60ms）可让先调度进程在其时间片内跑完整条 dry 路径，双 0 属「调度串行、未接触互斥」而非 mutex 失效——测试改为 budget run（FakeProvider 注入拉长持租至秒级）+ 子进程模型调用时间戳区间相交性判定：真重叠却双成功才判 FAIL，未重叠记 inconclusive 重试，≥1 次决定性 [0,2] 才算 mutex 被真实行使。
7. **演练缩放声明**：G2 的 8h 场景按 budget_rounds=2 + 0.05s/call think time 等价缩放（机制不变，时长缩放），缩放比写入演练脚本与日志；guardrail 语义（必停/熔断/≤5s）不缩放。
8. **report-only 执行模式缓 M3**（任务包 Plan Self-Review 裁决）：warn 降级先落 report_only 状态边与停止迭代，执行面在 M3 看板行。
9. **模板 JSON 编码按 PRD 3.4 表**：六模板五要素（signal/termination 等）全量入 JSON 包数据（pyproject package-data），X13 缺要素拒载报缺失名。
10. **resume 全新 rep（F-01 修复）**：resume/重跑迭代的 trial rep 取 `max_trial_rep+1`（superseded 计入），settlement_id 掺 rep——杀窗孤儿 trial 的 settlement_id/UNIQUE(eval,variant,task,rep) 永不与重做结算相撞；孤儿行保留为审计痕迹（其 token/round 消耗口径不变，AC-M2-4 无重复计费语义保持）；evidence 目录按 rep 键（常态 rep==iter，runs/<goal>/<rep>/ 布局不变；重做迭代不再覆盖旧证据文件，旧 trial 的 digest 不悬空）。fresh run 落在仅含 superseded 行的 cell 上同取 rep+1（规格 trials 行原文「重跑=原行标 1+rep+1 新行」）。
11. **lease 接管门（F-02 修复）**：run 的 lease owner 带 PID 标签（`run:<pid>:<ts>`）；`--resume` 仅在「TTL 已过期 或 持有者 PID 已死（活性实证）」时经 `takeover_lease` CAS 接管并 audit `lease_force_resume`（含 previous_owner）；活持有者一律拒绝 exit 2（提示等 TTL 或 `goal lease --force`）；无标签 owner（人工 force/遗留行）不过期不接管。Windows 活性检查走 OpenProcess+WaitForSingleObject(0)——`os.kill(pid, 0)` 在 Windows 是终止语义，不可用；残余风险=PID 复用致「死」误判，TTL 600s 界定窗口，随笔记披露。
12. **dry 零副作用（F-05 修复）**：`--termination dry` 在 apply_approved 与 draft→running 边之前返回——验证趟不落审批盘、不翻生命周期、不触工作区（与代码自述「goal state untouched」对齐）。
13. **safety.yaml 严格解析 fail-closed（F-09 修复）**：未知键/非法 max_files/游离列表项/flow 式 denylist/裸 junk 行一律 SafetyConfigError（exit 2），不再静默回落默认；引号内 `#` 为字面量（带 # 的路径模式可表达）；`denylist: []`（init 模板形态）保持合法。硬安全配置写错必须拒绝而非假装收紧。
14. **approve 类 todo 1:1（F-13 补全）**：request_approval 同步建 `todo-<approval_id>` todo（kind=approve），decide 落 done（approved）/skipped（denied|always_deny）——spec 5.2「approve 类与 approvals 一一对应」落地（人工裁决面不走 claim，直接状态落定）。
15. **模板 termination=声明性要素（F-10 处置）**：规格 F4.1 只要求 termination 作为加载要素存在（X13），未要求运行期消费模板值；运行期终止参数=goal 行 budget_rounds + run 旗标（patience/threshold/--termination）。M1「goal-level flags may override」注释语义修订为「termination 不驱动运行时」；是否要 goal new 烙默认/运行期接线=待人裁（验收包裁定清单）。
16. **`goal lease --force` 必选（F-06 修复）**：规格 §5.3 契约原文即 `goal lease --force`（审计留痕）；无旗标 exit 2；`force_lease` 无条件置租（人工显式强夺是清理活持有者租约的唯一手动通道，与 F-02 的 resume 自动接管互补）。

## 3. 接口变更

- CLI 新增：`halt`/`unhalt`、`approve list|show|y|n`（y/n 非 TTY 拒绝退出 2，n --always=always_deny）、`budget show|raise`（raise 无 --yes 拒绝退出 2）、`audit`（approvals+ledger JSON 导出）、`doctor`。
- CLI 行为升级：`run` 门序列（kill→lease→eval→quota→approvals→status）、`--resume`（断点续算+死持有者/TTL 过期才接管，活持有者 exit 2——F-02）、draft→running 门过即转、kill switch 每迭代前重读、双熔断（crash/unscored 连续 3 次→blocked）、warn≥80%→report_only 停迭代、修复尝试上限默认 3（第 4 次起拒）；`eval check` 冻结分支不再降级 validity（GAP-1 修复）；`goal pause/resume/unblock/archive` 全部过状态机守卫。
- r9 契约面收敛：`goal lease` 无 `--force` → exit 2（F-06）；`approve y --always` → exit 2（F-12）；draft 无 eval 的 `goal resume/unblock` → exit 2（F-03，§4.2 边条件）；safety.yaml 畸形 → 全命令面 SafetyConfigError exit 2（F-09）。
- 无 HTTP 端点变更（library 形态，步骤 5 N/A）。

## 4. 数据结构与存储

- todos 表：todo_id/goal_id/kind(iterate|verify|report|approve)/title/status 五态(open|claimed|done|blocked|skipped)/claimed_by/settlement_id；claim CAS（两连接争抢恰一胜出）。
- approvals 表：decision 三值(approved|denied|always_deny) + typed preview JSON（action+goal_id+payload）；always_deny 命中在 request_approval 即机械拒绝不排队。
- defaults 表：全局 kill_flag（halt 置全局+全 goal 双写，unhalt 反向）。
- audit.jsonl 行动类型：iteration_claim / kill_switch_stop / halt / run_finished / approval_requested|decided|applied / lease_force_resume / lease_force / goal_pause|resume|unblock|archive / eval_repair（修复尝试台账计数载体）。
- 资产：src/mloop/assets/templates/*.json（6 文件）改包数据分发，optimize_loop.py 删除无残留引用。

## 5. 关键实现

- src/mloop/safety.py：YAML 子集解析器（denylist 列表+max_files 标量，零第三方）；denylist_hit 三级匹配（目录前缀/fnmatch/裸后缀 basename 回退）+ 路径穿越前置拒绝；WriteBudget.enforce（max_files 200 默认）。
- src/mloop/goals.py：状态机表+守卫；count_trailing 尾扫描（熔断共用）；CRASH_CIRCUIT=UNSCORED_CIRCUIT=3（规格 5.4）。
- src/mloop/approvals.py：typed preview JSON；decide 三选（approved=allow-once 由下次 run 门阶段 apply_approved 消费并 audit approval_applied）；审计读写助手（drill 3 读两行时间戳差的数据源）。
- src/mloop/doctor.py：检查集（.mloop 骨架/DB 可开/evals 有效性/goals 卡死态/审批积压/safety.yaml/kill 开关态）加权评分 0-100+top-3 行动+退出码 0/1/2 三档。
- src/mloop/cli.py：cmd_run 门序列与中段 kill 重读（AC-M2-10 的 ≤5s 机制=每迭代前查全局+goal flag，audit 双时间戳）；cmd_halt_unhalt；approve/budget/audit/doctor 命令组；_resume_state 断点数学（done_iterations=非 superseded max rep+1、tokens=既有 trial 消耗和、no_improvement 尾延续）。
- scripts/g2_drill.py（三触发演练独立证据跑者；r9 起 drill3 的 halt 走 `mloop halt` CLI 真实入口——F-19①）+ tests/acceptance/test_m2_drills.py（同机制 pytest 防回归载体，双载体同源）；scripts/g3_timing.py（干净 venv→离线 pip install --no-index --no-build-isolation --no-deps→demo 全流程→compare 计时，断言 import 自 venv site-packages 而非源树/roaming 旧装）；scripts/m2_smoke.py（M2 命令面 24 断言冒烟，r9 增 lease --force 契约与 y--always 拒绝，入画像 run_smoke）。
- r9 新增：goals.py lease 活性助手四件（lease_owner_tag/lease_owner_pid/pid_alive/lease_takeover_allowed）；storage.py takeover_lease（CAS）/force_lease/max_trial_rep；cli.py cmd_run 重排（dry 前置、rep 变量与迭代解耦、接管门、_resume_state direction 参数）；safety.py 严格解析+SafetyConfigError；approvals.py approval_todo_id 同步。gate.py ruff 面扩为 `src tests scripts`（CI 同一入口自动继承）。

## 6. 测试策略

- 最终树全量：**300 passed ×2**（tmp/gate-r9-run4.log、gate-r9-run5.log，pytest+ruff[src tests scripts]+mypy 三件套同轮同树两连绿）；r9 过程读数全留档：run1=1 失败（tests/test_cli.py::test_b4_goal_lifecycle 钉住裸 `goal lease` 旧行为，按规格 §5.3 对齐改 --force 后绿——见 §7.10）、run2/run3=299 passed 两连绿（F-11 用例补入前的树）；r8 读数 279（tmp/gate-r8-run*.log）为评审前基线。
- 三层分工：单测守计算（状态机表驱动/解析器/断点数学/评分/lease 活性真值表）、acceptance 守机制（drills 三触发/lease 双进程/resume 强杀/杀窗孤儿重做）、冒烟守装配（m2_smoke 24 断言命令面+exit 码，r9：tmp/m2-smoke-r9-console-r1.log）。
- 关键断言钉：r9 新增 F-1 变异三连——resume 复用 rep 变异（回退到 ledger iter 当 rep）→ test_f01_resume_redoes 红；还原绿（基线绿/变异红/还原绿三读数同目录：tmp/mutation-r9/ 三文件）；r8 两组继承有效（denylist_hit/kill-switch 检查函数 r9 未触碰，tmp/mutation-r8/ 四文件）。
- 测试纪律门：`discipline_gate.py --paths tests` 81 文件零违规（r9 复验）。
- **独立评审记录**：docs/phases/phase_03_review.md（独立子代理，未继承实现上下文；20 发现三态清单+反模式对照+测试纪律对照+§5.3 契约逐条核对+收尾两行）。r9 处置：**9 条修复**（F-01/02/03/05/06/09/11/12/13/17/20 中计 9 条代码或流程修复）、**4 条待人裁**（F-04 熔断口径规格内冲突、F-07 quota 口径 D-登记、F-08 审批粒度、F-14 pause_reason 不可达形态——本模式禁规格变更，逐条入验收包裁定清单）、**2 条 M1 遗留移交**（F-15/F-16，随行 2 ⏳ 追认裁）、**5 条披露/已处置**（F-10 声明性文档化、F-18 flaky 台账自洽+本轮两连绿、F-19①已修②③④披露）。逐条对照见下表。
- 评审 20 发现逐条处置：

| # | 严重度 | 三态 | r9 处置 | 证据 |
|---|---|---|---|---|
| F-01 | 高 | 已证实 | **修复**：resume/重跑全新 rep+max_trial_rep，孤儿 trial 不再被幂等跳过冒充重做 | test_f01 两用例 + mutation 三连 tmp/mutation-r9/ |
| F-02 | 高 | 已证实 | **修复**：PID 活性接管门（死持有者/TTL 过期才 CAS 接管；活持有者 exit 2） | test_f02 两用例（活持有者拒/死持有者与过期接管） |
| F-03 | 中 | 已证实 | **修复**：draft 无 eval 的 resume/unblock 拒绝（§4.2 边条件） | test_f03 |
| F-04 | 中 | 已证实 | **待人裁**：实现取「连续尾」（与 X4/§4.2 一致），§5.4「生命周期累计」为规格内双口径冲突，禁规格变更 | 验收包 #8 裁定项 |
| F-05 | 中 | 已证实 | **修复**：dry 在 apply_approved/transition 之前返回，零副作用 | test_f05 + drills 2a 断言 + g2 drill2 状态断言 |
| F-06 | 中 | 已证实 | **修复**：`goal lease --force` 必选（§5.3 契约原文） | test_f06 + test_cli.py 对齐 + 冒烟 2 断言 |
| F-07 | 低 | 已证实 | **待人裁**：quota per-run 口径系 M1 既定声明（§2.2），§9 D-登记属规格变更 | 验收包 #8 裁定项 |
| F-08 | 低 | 已证实 | **待人裁**：审批门取全局粒度（比规格字面更严，宁严勿松）；Storage API 已支持 per-goal | 验收包 #8 裁定项 |
| F-09 | 低 | 已证实 | **修复**：safety.yaml 严格解析 fail-closed + 引号 # 字面量 | test_safety.py 7 新用例 |
| F-10 | 低 | 已证实 | **披露**：termination 声明性文档化（§2.15）；运行期接线与否待人裁 | 验收包 #8 裁定项 |
| F-11 | 低 | 已证实 | **修复**：_resume_state 注入 direction，与 keep 判定共用比较 | test_f11_resume_best_respects_metric_direction |
| F-12 | 低 | 已证实 | **修复**：y+--always 拒绝 exit 2 | test_f12 + 冒烟断言 |
| F-13 | 低 | 已证实 | **修复**：approve 类 todo 与 approvals 1:1（spec 5.2） | test_f13 两用例 |
| F-14 | 低 | 已证实 | **披露**：paused(provider_error/eval_invalid) 不可达=行为偏安全侧，枚举收敛属规格变更 | 验收包 #8 披露 |
| F-15 | 低 | 已证实 | **移交行 2**：init 交互四问=M1 遗留（行 2 已 ⏳） | 随行 2 追认裁 |
| F-16 | 低 | 已证实 | **移交行 2**：compare --last 死旗标=M1 遗留 | 随行 2 追认裁 |
| F-17 | 低 | 已证实 | **修复**：gate.py ruff 纳入 scripts + 18 条清零（14 自动+4 手工） | `ruff check src tests scripts` 全绿（gate 日志内嵌） |
| F-18 | 信息 | 已证实 | **台账自洽**：flaky 台账预言的失败签名在评审复跑复现 1 次、聚焦复跑绿；r9 gate×2 两连全绿未再触发 | .harness/flaky-ledger.md + gate-r9-run4/5 |
| F-19 | 信息 | ①②③已证实/④待验证 | **①修复**（drill3 双载体走 `mloop halt` CLI，r9 归档）；②G3 非严格干净 venv=声明性取舍（验收包披露）；③Ubuntu 腿随行 1；④TTY 人工腿=验收包 #8 | tmp/g2-drill-r9/、tmp/g3-timing-r9/ |
| F-20 | 低 | 已证实 | **修复**：16 TASK 状态行回写（2027-01-01 r9） | docs/tasks/M2-control-plane-assets-tasks.md |

- 执行级证据五态：passed=上述各项；skipped=无；blocked=AC-M2-2 Ubuntu 腿（随行 1 计费）、AC-M2-7 TTY 正路径人工腿（物理机冒烟，验收包 #8）；failed=gate-r9-run1（F-06 契约对齐后绿，见 §7.10）；not run=无。

## 7. 踩坑记录

1. **r7 执行轮 2400s 超时中断于测试写作中段**（checkpoint mtime 03:02 早于测试文件 mtime 03:14-03:24，备注已过期）→ r8 按「文件事实优先于断点备注」还原真实进度再续做——断点备注会过期，恢复时以 mtime+实测（pytest 全量）为准。
2. **lease race 双 0 假绿→真 flake 三阶段**：首版（r7）双进程 Python 启动抖动 ~100ms ≫ dry 持租 ~10ms，胜者先退败者白过 [0,0]；加就绪栅栏后 Windows 时间片仍让先调度者整路径单时间片跑完（4/5 双 0）；最终方案=budget run（FakeProvider 注入，持租秒级）+ 重叠证明（§2.6）。教训：**并发用例必须证明「竞争真的发生了」，否则绿是调度给的，不是互斥给的**。
3. **launcher 字符串内 NameError 吞结果**：tests 内嵌 launcher 用 json.dumps 未 import，finally 抛 NameError 使两子进程都 exit 1，真实裁决被掩盖一轮（10/10 假红）——内嵌脚本也是脚本，import 自查。
4. **done goal 无 pause 边**：M2 冒烟首版对已 done 的 goal 调 pause 得退出 2 判 MISMATCH——实为状态机正确行为（done→paused 非法边）；冒烟脚本改用独立 draft goal，并补一条「pause done goal 被拒」正断言。
5. **sqlite "unable to open database file" 单发**（gate-r8-run1，Store 连接阶段）：Windows %TEMP% 新建 DB 瞬时锁形态；聚焦复跑 10/10 过+全量复跑过→定性冷启动抖动非真 bug，登记 .harness/flaky-ledger.md（首条）。
6. **ruff 9 处 r7 遗留**（F401×3/F841×2/I001×3/B017×1）：B017 盲断言 Exception 改为精确 StorageError（update_todo_status 的真实异常类型）——盲断言会把任何意外异常当通过。
7. **g3 pip install 撞上 roaming 旧装**：`--system-site-packages` venv 下 sys.path 里 venv 与 roaming site-packages 都含 "site-packages" 子串，弱断言分不清装的是哪份——断言收紧为 venv 路径前缀。教训：**环境类断言要钉到唯一路径，不能钉到公共子串**。
8. **doc_drift_check 两项 error 为形态误配**：该门按 Web 形态默认路径（backend/app/api、services）检测，本仓为 library 形态（画像 shape=library，无 HTTP 端点无 services 目录）→ 显式声明缓办（非漂移）：端点双漂移检测 N/A，子包漂移检测 N/A；契约事实源=规格 §5.3 CLI 契约表（已在独立评审中逐条核对；r9 评审后契约面三处收敛见 §3）。
9. **r9 门禁 run1 失败=旧用例钉住偏离行为**：F-06 修复（`goal lease --force` 必选）揭出 M1 用例 test_cli.py::test_b4_goal_lifecycle 对裸 `goal lease` 期待 exit 0——而规格 §5.3 原文即 `lease --force`。按规格对齐改用例（补无旗标 exit 2 断言），首读数留档 tmp/gate-r9-run1.log 不复覆盖。教训：**旧用例绿≠契约对；规格原文优先于历史断言**。
10. **重构比较逻辑时 None 卫兵必须短路在前**：F-11 修复首版写成 `score > best_score if direction=="up" else score < best_score`——条件表达式先选分支再取值，`best_score` 为 None 时直接 TypeError（M1 原写法 `best_score is None or score > best_score` 的短路被无意拆掉）。聚焦测试当轮抓住；教训：**把 `or` 短路改写成分支表达式时，None 卫兵要提出来单独判**。
11. **lease race 文件对跑出现单发 OSError**（test_resume+test_lease_race 同轮首遍，b4 用例；连续两轮复跑全绿）——未入台账（同形不复现）；若全量再遇 OSError 先查本轮读数。
12. **黑盒复核记录**（r8 已登记）：docs/phases/phase_03_blackbox.md（独立子代理，只拿 AC 原文与命令面，不读实现）——7 条 CONFIRMED（AC-1/3/5/6/8/9/10，底座 85 passed；drill3 台账复算 0.484s≤5s）、0 条 FAILED、3 条部分确认（AC-2/4 Ubuntu 腿平台不可达、AC-7 TTY 正路径人工腿——与验收包 #6/#8 登记一致）；盲区 8 条见该文件，收口处置：①G3「非严格干净环境」（venv 带 system-site-packages 供 setuptools 离线构建+本机 roaming 有旧装 mloop 0.0.1）——已用 venv 路径前缀断言钉死 import 来源，残余风险为构建后端来自外层环境，属离线安装的声明性取舍，记入验收包 #6②G2 为压缩时钟等价版（§2.7 缩放声明）③`load_safety` 传 `.mloop` 目录的约定易踩坑——独立评审同步核对 API 一致性，其余盲区逐条见 blackbox 文件移交验收人。**r9 附注**：独立评审（同一码基上的第二独立视角）以探针实跑证实 F-01/F-02 两处黑盒未覆盖的缺陷形态（resume 幂等跳过分叉 / resume 无条件接管活租约），r9 修复后全套复绿——黑盒 CONFIRMED 结论按「其验证过的形态」保持有效，其盲区由评审位补齐（两记录互补，均在验收包）。

## 7.5 r9 新增演练/门禁读数（评审修复后复验）

- G2 三触发（r9 归档 tmp/g2-drill-r9/g2-drill-20270101-043215.log + console tmp/g2-drill-r9-console-r1.log）：PASS×3，exit 0；drill1 budget_exhausted→done（ledger 2 行）；drill2 dry=0 行且 status 保持 draft（F-05 断言）+ crash 熔断 exits=[2,2,1]→blocked；drill3 **经 `mloop halt` CLI 真实入口**停领 stop_delta=0.44s≤5s、late_claims=0、paused(kill_switch)。
- G3（r9 归档 tmp/g3-timing-r9/g3-timing-20270101-043228.log）：total=16.9s≤1800s，exit 0，venv 前缀断言钉死。
- 冒烟 24/24（tmp/m2-smoke-r9-console-r1.log，exit 0）。
- 门禁×2 同轮同树（最终树）：tmp/gate-r9-run4.log、gate-r9-run5.log（300 passed + ruff src tests scripts + mypy 全绿 ×2）。

## 8. 遗留与下一步

- AC-M2-2 Ubuntu CI 干净环境腿：随大纲行 1（GitHub 计费）blocked_on，本地 Windows 读数 16.9s≤30min（r9，tmp/g3-timing-r9/；r8 首测 15.9s 同留档），CI 修复后补跑即为「两行读数」的第二行。
- AC-M2-7 TTY 正路径：真实控制台三选裁决人工冒烟+截图——无人值守轮不可自动化，列验收包 #8 人自验路径。
- 评审移交裁定 4+2 条：F-04 熔断口径规格双口径、F-07 quota per-run 口径 D-登记、F-08 审批粒度、F-14 pause_reason 不可达形态（4 条待人裁）；F-15/F-16（M1 遗留）随行 2 追认裁——全部在验收包 #8。
- F-10 模板 termination 运行期接线与否（声明性现状已文档化，§2.15）待人裁；若裁「接线」列 M3。
- resume 接管门的 PID 复用残余风险（§2.11）与 G3 非严格干净 venv（黑盒盲区①）为声明性披露。
- M1 移交 GAP-2（symlink 判据近似）未列本行范围，保持披露状态。
- 行 4（M3 看板+宿主）为本行后续：report-only 执行模式、宿主实装冒烟需宿主环境。

### AC 对账（收口时逐条填；状态指本地证据达成度，行级翻 ✅ 由验收人裁定；r9 评审修复后复验读数）

| AC | 本地证据 | 状态 |
|---|---|---|
| AC-M2-1 G2 演练三触发三行 PASS | r9：tmp/g2-drill-r9/g2-drill-20270101-043215.log（PASS×3，exit 0，drill3 走 `mloop halt` CLI）；r8 首测 tmp/g2-drill-r8/ 同留；tests/acceptance/test_m2_drills.py 防回归 | ✅ 本地面（8h 场景按声明缩放） |
| AC-M2-2 G3 计时 ≤30min | Windows 读数 16.9s（r9，tmp/g3-timing-r9/g3-timing-20270101-043228.log，exit 0，venv 断言钉死；r8 首测 15.9s 同留）；Ubuntu 腿随行 1 blocked | 部分（Windows 腿 ✅，CI 腿 blocked） |
| AC-M2-3 状态机全量 | tests/test_goals.py 表驱动全绿（14 合法边+非法边+不可达终态组合为零断言）+ test_f03（draft resume 边条件） | ✅ |
| AC-M2-4 断点恢复 | tests/test_resume.py（Windows taskkill /F 子进程腿实跑；r9 F-01 杀窗孤儿 trial 全新 rep 无分叉 test_f01+mutation 三连；POSIX 腿按平台跳过标记；CI 腿随行 1 blocked） | ✅ 本地面 |
| AC-M2-5 lease 互斥 | tests/test_lease_race.py（双进程+重叠证明，r8 修复后 10/10 连过，tmp/lease-race-r8/）+ r9 F-02 接管门（活持有者拒/死持有者与过期接管，test_f02 两用例）——resume 不再是互斥旁路 | ✅ |
| AC-M2-6 denylist 硬拒 | tests/test_safety.py 四形态+严格解析 7 用例（F-09 fail-closed）+ 与审批联动不可越过用例（test_approvals.py）；mutation m1 三连（tmp/mutation-r8/） | ✅ |
| AC-M2-7 approve TTY 门 | 非 TTY 腿：tests/test_cli_m2.py（monkeypatch isatty）+ 冒烟 24/24 含该断言（r9 另钉 y--always 拒绝）；TTY 正路径人工腿待验收人冒烟（验收包 #8） | 部分（机器腿 ✅，人工腿待做） |
| AC-M2-8 六模板加载 | tests/test_template_m2.py（六模板表驱动+X13 缺要素拒载报名）+ tests/test_template.py 迁移后断言不降；termination 运行期语义=声明性（§2.15，待人裁） | ✅（加载面） |
| AC-M2-9 doctor 三档 | tests/test_doctor.py（0/1/2 注入夹具+top-3 排序） | ✅ |
| AC-M2-10 kill switch ≤5s | r9 实测 stop_delta=0.44s≤5s 且 halt 经 CLI 入口（tmp/g2-drill-r9/ 演练记录归档）+ r8 首测 0.46s（直写路径）同留 + 迟到领取零断言（drills/test_cli_m2） | ✅ |
