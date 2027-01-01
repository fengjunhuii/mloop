# 阶段笔记：M2 控制面+资产（phase_03）

> 执行：autopilot-20270101-005619 r7（实现主体）+ r8（修复/演练/收口）+ r9（独立评审 20 发现处置收口）+ autopilot-20270101-045934 r10（行 2 门 2 承接首修消化：GAP-1 验证+provenance/lease/task_id 三处安全修复，TASK-17）+ autopilot-20270101-111415 rw2（行 3 机器初审 FAIL 返工轮：3 BLOCKED 复核定性，全外部阻塞，零代码改动）+ autopilot-20270101-115455 rw3（行 3 机器初审第 1 次 FAIL 复核：解析伪影定性——verdict 正文 PASS 10/10，零代码改动）+ autopilot-20270101-131747 rw5/rw6（冒烟门抖动族两轮返工：rw5 重试扩窗、rw6 结构性降扰动；rw7=升级判据触发 blocked_on 登记+人解除菜单 A）+ autopilot-20270101-151506 r1（机器重验轮：runner 冒烟 s001=台账族第 9 次单发（排除落地后首复发）→聚焦绿+门禁两连绿+冒烟 24/24，零代码改动），无人值守模式（门 1 已过，规格不动；行收口写 ⏳ 不翻 ✅）。r7-r9 半成品由交互会话核验后代为提交（d7434c2），r10 从该基线续做。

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
17. **防植入的 store 边界复检（r10 承接②，R-A 发现 2）**：cmd_run 内 guard 校验在「证据字节→digest→trial」同窗内构造性自洽，digest 成员判定只可能靠 store 侧独立事实源——`Store(evidence_root=runs)` 武装后，scored trial 两个写入口（insert_trial/record_trial_settlement 新插分支）必须在 runs 树上找到哈希匹配的 runner 证据文件，否则 GuardViolation；幂等回放（同 settlement_id）不复查；cmd_run 同时把 validate 提前到「登记自身 digest 进 trial_digests」之前（known=trial_digests|iter_digests，iter_digests 是 runner 在证据落盘时的登记）。处方「Store/读侧至少一处」取 Store 侧；读侧残留（直改 DB 植入行不被 compare 拒）显式披露进验收包 #6。
18. **lease 心跳续约（r10 承接③余项，R-A 发现 3）**：合法长跑（单步 600s 上限+judge 串行）必然越过单次 TTL，r9 的接管门只管「第二个 run 起步时」，管不住「持租者租约过期后被 acquire_lease 正当夺走」——`renew_lease`（owner 匹配 CAS）+ `LeaseHeartbeat` 后台线程（独立连接，interval=ttl/3=200s；CAS False 才判 lost，sqlite3.Error 下一 tick 重试防瞬时锁误杀）+ run 每迭代边界查 lost（审计 lease_lost、outcome=lease_lost、exit 2、零新迭代）。残余窗=单次迭代内（心跳周期间隔）持有者被 force——与 F-02 接管门共同覆盖，随笔记披露。
19. **task_id 加载面白名单（r10 承接④，R-A 发现 4）**：`TASK_ID_PATTERN` 与 eval_id 同规格（^[a-z0-9-]{3,40}$），load_task 对声明值与 stem 回退统一校验——judge argv（读）与证据写盘（写）的穿越入口在加载面封死；store 复检侧（决策 17）对直写 scored trial 复用 assert_no_path_traversal 作纵深。既有夹具 task-00N 形态天然合规，零迁移。
20. **Windows AV 抖动族结构性降扰动（rw6）**：抖动台账族第 6 次+56s 重试窗被耗尽触发升级复查后，处置从「扩重试窗」转向「消除扰动源+收缩暴露窗」：①judge 子进程 `PYTHONDONTWRITEBYTECODE=1`（scratch 不再产 fresh pyc——WinError 145 的直接根源+全件文件风暴的主要单体）②overlay 拷贝（checks._overlaid）与 eval new（_copy_eval_content）统一忽略 `__pycache__`（后者兼封 freeze rglob 全树摘 digest 的机器相关隐患——pyc 内容跨机不稳定会污染 freeze_digest）③checks 清理改 mkdtemp+robust_rmtree（精确 OSError 子集有界重试，非盲捕）④cmd_eval_check 的 Store 打开收缩到写库瞬间（db/sidecar 不再跨 15-judge 风暴存活）。机制诚实披露：受控探针未能把字段持锁者在 Win32 层钉死（侧车共享持锁不拦重开/独占打开连接期被拒），AV 实时扫描无界持锁为唯一自洽理论（Defender 实测 ON+挂点时序强相关），残留风险随验收包 #6⑧ 延续。

## 3. 接口变更

- CLI 新增：`halt`/`unhalt`、`approve list|show|y|n`（y/n 非 TTY 拒绝退出 2，n --always=always_deny）、`budget show|raise`（raise 无 --yes 拒绝退出 2）、`audit`（approvals+ledger JSON 导出）、`doctor`。
- CLI 行为升级：`run` 门序列（kill→lease→eval→quota→approvals→status）、`--resume`（断点续算+死持有者/TTL 过期才接管，活持有者 exit 2——F-02）、draft→running 门过即转、kill switch 每迭代前重读、双熔断（crash/unscored 连续 3 次→blocked）、warn≥80%→report_only 停迭代、修复尝试上限默认 3（第 4 次起拒）；`eval check` 冻结分支不再降级 validity（GAP-1 修复）；`goal pause/resume/unblock/archive` 全部过状态机守卫。
- r9 契约面收敛：`goal lease` 无 `--force` → exit 2（F-06）；`approve y --always` → exit 2（F-12）；draft 无 eval 的 `goal resume/unblock` → exit 2（F-03，§4.2 边条件）；safety.yaml 畸形 → 全命令面 SafetyConfigError exit 2（F-09）。
- r10（承接消化）：`Store(db, *, evidence_root=None)` 新可选参数（武装=scored 落库须有哈希匹配的 runs 证据文件）；`Store.renew_lease(goal, owner, ttl)` 新 API；`goals.LeaseHeartbeat` 新类；`run` outcome 新值 `lease_lost`（exit 2，审计 lease_lost）；task 文件 task_id 非法 → 加载即 EvalValidationError（exit 2 面）。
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
- r10 新增：storage.py `Store.__init__` evidence_root 参数 + `_verify_provenance`（glob runs/*/<rep>/<task>.json 哈希匹配，入口=insert_trial 与 record_trial_settlement 新插分支）+ `renew_lease`；goals.py `LeaseHeartbeat`（daemon 线程、独立 Store 连接、Event 停止、lost 旗标）；cli.py cmd_run 持租即起心跳/迭代边界查 lost/finally 停线程、validate 提前重排（trial_digests.add 移到 validate 之后）、Store 以 runs 武装；model.py TASK_ID_PATTERN+load_task 校验。
- rw6 新增：runner.py `_run_one` judge 子进程 env 注入 `PYTHONDONTWRITEBYTECODE=1`（os.environ 拷贝合并，PATH 等原样继承）；checks.py `robust_rmtree`（精确瞬态 OSError 子集 winerror{5,32,145}+errno{EBUSY,ENOTEMPTY}，6 次/0.5s 有界重试，非瞬态立即重抛——run() 改 mkdtemp+try/finally 接管清理）+ `_overlaid` overlay 拷贝 ignore `__pycache__`；cli.py `_copy_eval_content` overlay 拷贝 ignore `__pycache__` + cmd_eval_check Store 打开移入「report.ok 且 draft」写库分支（payload 构建仍在 validity 变更后，输出形状不变；require_usable 早退路径本就不用 store）。storage.py 重试逻辑本轮零改动（rw5 mutation 三连继续有效）。

## 6. 测试策略

- 最终树全量：**rw6 后 321 passed ×2**（tmp/gate-rw6-run2.log、gate-rw6-run3.log，pytest+ruff[src tests scripts]+mypy 三件套同轮同树两连绿；314→321=+7 只 rw6 新用例；r10 后 312 passed ×2 = tmp/gate-r10-run3/4.log；r9 基线 300×2 = tmp/gate-r9-run4/5.log）；rw6 过程读数留档：gate-rw6-run1.log=pytest 321 绿但 ruff I001（新 import 排序）红——--fix 后 run2/run3 两连绿，run1 不复覆盖；r10 过程读数（run1=2 失败、run2=1 失败、run3/4 绿）同留档。
- rw6 新增测试面（7 只）：runner judge 环境钉（PYTHONDONTWRITEBYTECODE=1 且 5 次 import 后 workspace 零 `__pycache__`）+ checks overlay 拒载 stale `__pycache__` + check 零 scratch 残留断言 + robust_rmtree 四用例（嵌套树清理/errno 瞬态重试一跳成功/winerror 145 形态重试一跳成功/非瞬态立即重抛）。
- r10 新增测试面：G1 组合路径 v23-v26（直写 Store 植入拒/无文件拒/真证据放行/task_id 穿越直写拒）；lease 心跳三用例（保活 2.5×TTL 且竞争者拿不到/强制接管被感知/续约 CAS 语义）+ run 接线两用例（lost→exit 2+audit lease_lost+零 trial；dry 路径心跳已起）；task_id slug 五用例（穿越/绝对路径/空格/长度界/stem 回退）。
- mutation 抽查 ×2（r10，三连读数落 tmp/mutation-r10-*.log）：M1=store 复检比较符翻转（== → !=）→ v25 控制组红 → 还原绿；M2=renew_lease 去 owner 匹配 → 强制接管感知用例红 → 还原绿。r8/r9 继承读数有效（denylist/kill-switch/resume-rep 检查函数 r10 未触碰）。
- mutation 双三连（rw6，读数落 tmp/mutation-rw6-*.log）：M1=robust_rmtree 瞬态集合清空（两类瞬态按非瞬态处置）→ 两只重试用例红 → 还原绿；M2=judge env 变量 "1"→"0" → 环境钉用例红（score 0.0）→ 还原绿。首轮 judgeenv 红腿为行内注释变异致语法错误伪红（exit=4 收集错误）——无效证据已改名 mutation-rw6-judgeenv-syntaxerr-*.log 存档，语义变异重跑为 judgeenv2 三连；rmtree 首轮读数被 driver 复跑同名覆盖（前后形态同为绿/红/绿，无歧义）。storage 重试逻辑 rw6 零触碰（rw5 mutation 三连继续有效）。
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
13. **r10 行尾往返坑**：用 Python `Path.write_text` 做变异-还原时，Windows 默认 newline 把 LF 原件写成 CRLF，git diff 显示整文件重写；且本仓行尾惯例混合（storage/goals/model 等=LF，cli/test_cli_m2=CRLF 入库），`git show | grep $'\r'` 在 Git Bash 管道下会假报 CRLF——真 blob 行尾必须 `git show HEAD:f > 文件` 再字节查。教训：**脚本改文件用 read_bytes/write_bytes 保字节；判定行尾惯例以重定向文件为准，不信管道输出**。
14. **心跳过期断言的在途续约竞态**：stop() 与在途 renew 竞争时，租约可被延到「stop 时刻+interval」，固定 sleep(1.2) 断言过期在边界上必挂（gate-r10-run2 实测）——环境类时序断言用轮询截止（deadline 内重试），不赌固定睡眠时长；heartbeat 循环对 sqlite3.Error 下一 tick 重试（精确异常，仓库禁盲捕获），只认 CAS False 为真丢失。
15. **process_gate pre-commit 三项 FAIL 的自评（r10 收口，与 r9 同为存量仓状态，非本轮引入）**：①路由纪律常驻=本仓无 CLAUDE.md 路由表（M0-M2 各轮收口均如此，非本行交付物）；②契约×前端消费对账=docs/api_contract.md 未建，契约事实源=规格 §5.3 CLI 契约表（R-C-9 口径已登记 docs/README.md；library 形态无前端消费面，步骤 5/6 N/A）；③门禁证据落盘=gate_evidence 凭证协议未启用（gate-contracts 明文「协议未启用的存量项目记 [W] 不打回」，验收包 #3 登记在案）。三项均属形态/环境误配类，与 doc_drift 两项（§7.8）同性质，显式声明维持现状；启用协议/建契约文件列 M3 收口时一并评估。
16. **探针自伤：路径拼接 bug 制造假复现（rw6）**：tmp/repro-rw6-store-ghost.py 首版的 fresh_db 返回 db 文件路径、调用点又拼了一层 `mloop.db`，a3「无人为持锁者下连续两次 CANTOPEN」实为 connect 进了以文件为父的路径（必然 CANTOPEN）——若不复核脚本就引用，会把假复现写进台账当机制证据。修正版探针（fixA/fixA2）随后实证：侧车共享持锁根本不拦重开——**引用任何「复现」前先重读探针脚本本体**；假阳性比没有证据更危险。
17. **变异红腿必须是语义红（rw6）**：judgeenv 变异首版把行内注释拼进 `dict(os.environ, KEY="0"  # comment`，右括号被吞→语法错误→pytest exit=4 收集错误——这种红腿对任何用例都红，证明不了测试敏感性；无效三连改名 syntaxerr 存档，改用无注释语义变异重跑。变异判据：红腿必须是断言失败，不是导入/收集错误。
18. **线程级扰动复现不了套件级 AV 竞争（rw6 负结果）**：3 线程每 0.05s 建/删 240 文件的扰动下，字段序列 36 迭代 0 复现——全件门的抖动需要整树 pytest 生命周期（数千子进程+tmp 保留清理风暴）的并发强度；小规模压力探针的 0 失败不能反证机制不存在，只能如实记「不可缩比」。同族处置转向「降扰动源」而非「继续加压复现」。
19. **排除落地≠抖动根除，环境绿窗可以只有分钟级（r1）**：Defender 排除 pytest 临时树落地后两连绿+冒烟绿，3 分钟后 runner 冒烟同签名复发（台账族第 9 次）——环境面处置的「已验证」只覆盖验证时点，不构成稳态保证；每次复发后先把上一版处置的假设拿出来对读数重审（本轮证伪「排除=根除」），升级判据随之改版（第 3 版=再挂即升环境隔离评估，运维面）。

## 7.5 演练/门禁读数（r9 评审修复复验 + r10 承接消化复验 + rw2 返工轮复验 + rw3 返工轮复验 + rw4 证据链 + rw5 返工轮复验 + rw6 返工轮复验 + r1 机器重验复验）

- r1（机器重验轮，2027-01-01，run autopilot-20270101-151506 第 1 轮 rework，零代码改动）：
  - runner 冒烟 s001=台账族第 9 次单发（1 failed/320 passed，storage.py:145 CANTOPEN 56s 耗尽；logs/s001-smoke.log，跟踪副本 tmp/gate-151506-s001-smoke.log）——菜单 A 排除落地后首复发（排除后两连绿仅 3 分钟前，提交 6eeb24d）。
  - 聚焦复跑绿：tmp/gate-151506-r1-focus-run1.log（1 passed 4.13s）——单发抖动定性（occurrences 1-4 前例+rw7 菜单 A 落地协议「重跑门禁×2+冒烟 24/24 即收口」）。
  - 门禁两连绿：run1=**321 passed + ruff(src tests scripts) + mypy 35 文件全绿 exit 0**（tmp/gate-151506-r1-run1.log，135.5s）；run2=同绿（tmp/gate-151506-r1-run2.log，136.8s）。
  - 冒烟 24/24 exit 0（tmp/m2-smoke-151506-r1-console-r1.log）。
  - 环境只读：tmp/env-defender-151506-r1.log（实时防护 ON/签名 2027-01-01/排除值非管理员不可读=rw7 同型）。
  - 收口机器门：纪律门 81 测试文件零违规（tmp/discipline-gate-151506-r1.log）；doc_drift exit 1=library 形态误配单项（rw3/rw5/rw6 同族，显式声明缓办，tmp/doc-drift-151506-r1.log）。

- rw6（返工轮，2027-01-01，run autopilot-20270101-131747 第 3 轮 rework）：
  - 门禁两连绿（不复覆盖）：run2=**321 passed + ruff(src tests scripts) + mypy 35 文件全绿 exit 0**（tmp/gate-rw6-run2.log）；run3=同绿（tmp/gate-rw6-run3.log）。过程读数：run1=pytest 321 绿+ruff I001 红（--fix 后重跑），tmp/gate-rw6-run1.log 不复覆盖。
  - 冒烟 24/24 exit 0（tmp/m2-smoke-rw6-console-r1.log）。
  - mutation 双三连：tmp/mutation-rw6-rmtree-{baseline,red,restore}.log（4 passed/2 failed/4 passed）+ tmp/mutation-rw6-judgeenv2-{baseline,red,restore}.log（1/1 failed/1）；无效语法伪红三连存档 tmp/mutation-rw6-judgeenv-syntaxerr-*.log。
  - 探针四读数：tmp/repro-rw6-store-ghost.log（v1 基线 0/12，a3 假复现）+ -after.log（修复后 12/12）+ -fixA.log/-fixA2.log（机制修正实验，a3 路径bug 撤回与独占变体 OPENFAIL 32）。

- rw5（返工轮，2027-01-01，run autopilot-20270101-131747 第 1 轮 rework）：
  - 门禁两连绿（不复覆盖）：run1=**314 passed + ruff(src tests scripts) + mypy 35 文件全绿 exit 0**（tmp/gate-rw5-run1.log）；run2=同绿（tmp/gate-rw5-run2.log）。
  - 冒烟 24/24 exit 0（tmp/m2-smoke-rw5-console-r1.log）。
  - mutation 三连（Store 连接重试逻辑）：tmp/mutation-rw5-store-retry-baseline.log（12 passed exit 0）/-red.log（禁用重试变异→2 failed exit 1，两只 retry 用例均红）/-restore.log（还原 12 passed exit 0）。
- rw4（上一轮半成品补记，2027-01-01，提交 7e618da+0cae4a1；笔记/台账/验收包/大纲未随轮更新——rw5 补记）：门禁×5 留档（run1/2/4 绿、run3=台账族同签名 FAIL[test_f01] + 半成品态 ruff I001、run5 中断截尾，tmp/gate-rw4-run1..5.log）；mutation 三连 tmp/mutation-rw4-store-retry-*.log；熔断用例 5x 复现 tmp/repro-rw4-breaker-test-5x.log；冒烟 24/24 tmp/m2-smoke-rw4-console-r1.log。

- rw3（返工轮，2027-01-01，HEAD=7441e7a 零代码改动同树复跑；证据命名用行 3 返工序号 rw3——r5 序号已被行 2 M1 期 tmp/gate-r5-run*.log 占用）：
  - 门禁两连绿（不复覆盖）：run1=**312 passed + ruff(src tests scripts) + mypy 35 文件全绿 exit 0**（tmp/gate-rw3-run1.log）；run2=同绿（tmp/gate-rw3-run2.log）。
  - 冒烟 24/24 exit 0（tmp/m2-smoke-rw3-console-r1.log）。
  - 解析伪影探针三读数：当前 verdict（正文 PASS 10/10）解析识别 0 行 passed=False；仅首列规范化为裸 AC-n 的副本识别 10 行 passed=True；exit 0（脚本 tmp/verdict-parse-rw3-probe.py + 运行输出 tmp/verdict-parse-rw3-probe.log）。
- rw2（返工轮，2027-01-01，HEAD=5acd440 零代码改动同树复跑）：
  - 门禁三跑留档（不复覆盖）：run1=**312 passed + ruff + mypy 全绿 exit 0**（tmp/gate-rw2-run1.log）；run2=1 failed/311 passed（tmp/gate-rw2-run2.log，`test_run_crash_breaker_blocks_after_three` 单发 `sqlite3.OperationalError`——抖动台账首条同用例同签名，聚焦复跑 1 passed 即绿）；run3=**312 passed + ruff + mypy 全绿 exit 0**（tmp/gate-rw2-run3.log）。最终树两连绿=run1+run3；run2 为台账已登记环境抖动族的第二次复现（同族形态与机器初审补充读数一致），按台账处置不重复排查。
  - 冒烟 24/24 exit 0（tmp/m2-smoke-rw2-console-r1.log）。
  - 返工清单 3 条复核（详见 §8）：AC-M2-2/4 腿=本机无 WSL 发行版（`wsl -l -q`/`wsl -e` 均回落帮助文本），装发行版属装依赖（授权 install_deps=false）→ 随行 1 GitHub 计费 blocked_on；AC-M2-7 人腿=验收人真实控制台冒烟+截图，无人值守不代跑。
- r10（承接修复后最终树）：
  - 门禁×2 同轮同树：tmp/gate-r10-run3.log、gate-r10-run4.log（312 passed + ruff src tests scripts + mypy 全绿 ×2）。
  - G2 三触发：PASS×3，exit 0（console tmp/g2-drill-r10-console-r1.log + 归档 tmp/g2-drill-run/g2-drill-20270101-052751.log）；drill3 stop_delta=0.46s≤5s（heartbeat 在跑的真实 run 路径上复测）。
  - G3：total=17.3s≤1800s，exit 0（tmp/g3-timing-r10-console-r1.log + 归档 tmp/g3-timing-run/g3-timing-20270101-052808.log）。
  - 冒烟 24/24（tmp/m2-smoke-r10-console-r1.log，exit 0）。
  - mutation 三连 ×2：tmp/mutation-r10-m1-provenance-red.log / -m2-renew-red.log + 基线/还原读数同目录。
- r9（评审修复后复验，r10 未触碰其机制的读数保持有效）：
  - G2 三触发（r9 归档 tmp/g2-drill-r9/g2-drill-20270101-043215.log + console tmp/g2-drill-r9-console-r1.log）：PASS×3，exit 0；drill3 **经 `mloop halt` CLI 真实入口**停领 stop_delta=0.44s≤5s、late_claims=0、paused(kill_switch)。
  - G3（r9 归档 tmp/g3-timing-r9/g3-timing-20270101-043228.log）：total=16.9s≤1800s，exit 0，venv 前缀断言钉死。
  - 冒烟 24/24（tmp/m2-smoke-r9-console-r1.log，exit 0）。
  - 门禁×2 同轮同树（当时最终树）：tmp/gate-r9-run4.log、gate-r9-run5.log（300 passed ×2）。

## 返工轮 rw7 记录（2027-01-01；run autopilot-20270101-131747 第 4 轮 rework——blocked_on 登记轮，零代码改动）

- **返工依据**：runner 冒烟门 s007（.harness/autopilot/autopilot-20270101-131747/logs/s007-smoke.log，14:30）——tests/test_cli_m2.py::test_run_crash_breaker_blocks_after_three 于 `Store._open_connection` 12 次/~56s 指数退避耗尽后仍 `sqlite3.OperationalError: unable to open database file`（storage.py:145 PRAGMA WAL 处，1 failed/320 passed，ruff+mypy 绿）=**台账族第 7 次，rw6 三处登记的升级判据触发**（「再挂同签名且 56s 窗口内不恢复→复查 AV 排除清单配置（需人授权，属运维面）或评估环境隔离」——台账第 3 行+本文件 rw6 节+验收包 #6⑧三处一致）。
- **本轮复跑加重证据**：当前树（bbb9b79，与 s007 零代码差）门禁复跑 **tmp/gate-r4-run1.log**（14:43）——tests/test_resume.py::test_f01_resume_redoes_partial_iteration_on_fresh_reps **同签名同位置再挂**（1 failed/320 passed，219.5s，ruff+mypy 绿）=第 8 次；**s007+r4 两跑零代码差同处（storage.py:145）连挂**。挂率形态：s001 挂/s003 绿/s005 挂/s007 挂/r4 挂——近 45 分钟三连挂（此前四小时为间歇单发），疑似环境面恶化中（索引器/AV 积压正反馈：每轮失败套件再向 %TEMP% 风暴树添数百新 db）。
- **本轮定性（按判据，不猜）**：判据点名处置=运维面。①AV 排除清单复查/增配需管理员 UAC+运维授权（auto-run.json denied 明列 ops_authorization）；②环境隔离变更同属运维面；③代码面再扩窗已被 rw6 实证定性「输面」（9s→56s 两轮扩窗均被耗尽）且 storage.py 两轮零改动——本轮**零代码改动，blocked_on 人裁定**（模式规则：要人裁定的事写 blocked_on 结束）。无 mutation/探针（无改动面可验）。
- **环境只读补证**（tmp/env-defender-rw7-r1.log，14:39）：Defender RealTimeProtection=True / AMRunningMode=Normal；SysMain、WSearch 均 Running（StartType=Automatic，与 rw6 实测一致）；**Get-MpPreference ExclusionPath 计数=1 但值非管理员不可读**（「Must be an administrator to view exclusions」）——现有唯一排除是否覆盖 pytest 临时树待人以管理员查证；pytest 临时树规模 9 会话目录/33MB/4060 文件。
- **裁定菜单（台账第 4 行+验收包 #8⑭ 同口径）**：A（推荐）=管理员查证现有排除→按需 `Add-MpPreference -ExclusionPath 'C:\Users\27833\AppData\Local\Temp\pytest-of-27833'` 增配（安全权衡：temp 树排除降低对落盘恶意件的实时拦截面，人自裁）→落地后重跑门禁×2+冒烟 24/24 即收口；B=流程面容忍已知签名单发挂、复跑追认（occurrences 1-4 前例）——需人/runner 侧明示，执行者不得自开豁免；C=代码面处置（再扩窗/读路径收缩）——需新返工授权点名（违背 rw6 输面定性，不推荐）。
- AC 对账：零代码改动，10 条 AC 证据与语义不变，AC 表零改行；无规格改动；行 3 保持 ⏳ 不翻 ✅。

## 返工轮 r1 记录（2027-01-01；run autopilot-20270101-151506 第 1 轮 rework——机器重验轮，零代码改动）

- **返工依据**：runner 冒烟门 s001（.harness/autopilot/autopilot-20270101-151506/logs/s001-smoke.log，15:15-15:18，跟踪副本 tmp/gate-151506-s001-smoke.log）——tests/test_resume.py::test_f01_resume_redoes_partial_iteration_on_fresh_reps 于 `Store._open_connection`（storage.py:145 PRAGMA WAL）`sqlite3.OperationalError: unable to open database file`，12 次/~56s 指数退避耗尽，1 failed/320 passed，ruff+mypy 绿=**台账族第 9 次**；无 verdict 返工清单，以冒烟日志为准。
- **本轮关键新事实**：rw7 的 blocked_on 已由人裁定菜单 A 解除（Defender 排除 `C:\Users\27833\AppData\Local\Temp\pytest-of-27833`，15:08 UAC 落地，回读 tmp/excl-result.txt；行为学验证两连绿+冒烟 24/24=tmp/gate-post-av-run1/2.log、tmp/m2-smoke-post-av-console-r1.log；提交 6eeb24d 15:14:57，备注「待机器重验」）。本 run 的 runner 冒烟即机器重验第一跑——**排除落地仅 3 分钟后同族复发**：排除降低 AV 拦截概率但未根除持锁者，「排除=根除」的行为学假设被本轮读数证伪。
- **定性（按台账协议，不猜）**：单发挂→聚焦复跑 tmp/gate-151506-r1-focus-run1.log=1 passed 4.13s（绿）→按 occurrences 1-4 前例单发抖动处置；同签名未两连（聚焦绿+全量两连绿+冒烟绿），不升真 bug。
- **复验读数**：门禁两连绿 321 passed×2（tmp/gate-151506-r1-run1.log 135.5s、tmp/gate-151506-r1-run2.log 136.8s，pytest+ruff+mypy 三件套 exit 0×2）+冒烟 24/24 exit 0（tmp/m2-smoke-151506-r1-console-r1.log）——rw7 菜单 A 落地协议「重跑门禁×2+冒烟 24/24 即收口」达成，**机器重验完成**。
- **环境只读补证**（tmp/env-defender-151506-r1.log，15:34）：RealTimeProtection=True、AMServiceEnabled=True、签名更新 2027-01-01 07:52；ExclusionPath 非管理员不可读（rw7 同型）——排除在位（15:08 回读+15:11-15:14 行为学绿）但不足以根除。
- **处置与判据更新**：零代码改动（代码面再扩窗维持 rw6「输面」定性，rw7 菜单 C 需人点名才重启）；**升级判据第 3 版**（台账第 5 行）：「复查 AV 排除清单」分支已穷尽——再挂同签名（不论 56s 窗内外）→直接升环境隔离评估（运维面需人授权）；流程面是否继续容忍单发（rw7 菜单 B 型）由人裁定，执行者不自开豁免。
- **收口机器门**：纪律门 81 测试文件零违规（tmp/discipline-gate-151506-r1.log）；doc_drift exit 1=library 形态误配单项（backend/app/services 缺，rw3/rw5/rw6 已声明缓办同族，本轮显式声明缓办，tmp/doc-drift-151506-r1.log）。
- AC 对账：零代码改动，10 条 AC 证据与语义不变，AC 表零改行；无规格改动；行 3 保持 ⏳ 不翻 ✅（机器重验完成+人追认为翻 ✅ 前置）。

## 返工轮 rw6 记录（2027-01-01；run autopilot-20270101-131747 第 3 轮 rework）

- **返工依据**：runner 冒烟门 s005（.harness/autopilot/autopilot-20270101-131747/logs/s005-smoke.log）双失败：①test_drill_2_termination_dry_and_crash_breaker 于 `Store._open_connection` **12 次/~56s 指数退避耗尽后仍 CANTOPEN**——rw5 台账自设升级判据（「再挂同签名且 56s 窗口内不恢复=升级真 bug 复查」）触发，台账族第 6 次；②test_gap1_draft_check_still_becomes_valid 新签名：evals/checks.py 临时目录清理 rmtree 于 `mloop-check-*/shortcut/__pycache__` 上 `OSError: WinError 145 目录不是空的`。时间线（rounds.csv）：s001 冒烟挂（同族①）→ rw5 收口（7c3fbbc）→ **s003 冒烟全绿 314 passed** → validate 超时（runner 侧 900s，非本行产物）→ s005 挂——同树零代码差下绿红交替=时序竞争形态实锤。
- **升级复查（源码级+环境实证+探针三轮）**：
  - 环境事实：Windows Defender 实时防护 ON（AMRunningMode=Normal）+ SysMain/WSearch 运行（Get-MpComputerStatus 实测）。
  - 挂点共性：历次全部落在「紧随 eval check 的 15-judge 子进程风暴」之后的下一个 Store 打开（freeze/doctor b4）或同一风暴的 scratch 清理（WinError 145）——init/new 等无风暴邻接的 Store 打开从未挂。
  - 探针（tmp/repro-rw6-store-ghost.py + 4 份 log，读数见 §7.5）：v1 的 a3「复现」经复核为**探针自身路径拼接 bug**（fresh_db 返回 db 路径后调用点又拼一层 `mloop.db`，connect 进以文件为父的路径必然 CANTOPEN）——已撤回并修正；修正版实证四条：干净 close 即删侧车/外部共享读持侧车不拦重开（a1 REOPEN-OK）/share-delete+ghost 不拦（a2 REOPEN-OK，sqlite 自身句柄使 ghost 先于实验成立失败）/连接存活期独占打开侧车被拒（a3-exclusive OPENFAIL 32）。**结论：字段持锁者未能在 Win32 层钉死**——「AV 实时扫描对风暴期 freshly-written db/侧车/pyc 的无界持锁」为唯一自洽理论（环境事实+挂点时序强相关+56s 耗尽），受控实验未证实；线程级扰动 36 迭代 0 复现（套件级风暴不可缩比，负结果如实记录）。
  - 处置转向：纯重试扩窗对抗无界持锁是输面（9s→56s 两轮实证），改**结构性降扰动**四件（§2.20）。
- **改动（只做依据点名的两签名，storage.py 重试逻辑零改动）**：src/mloop/evals/runner.py（judge env PYTHONDONTWRITEBYTECODE=1）+ src/mloop/evals/checks.py（robust_rmtree 有界重试+overlay ignore pycache+清理改 mkdtemp/finally）+ src/mloop/cli.py（_copy_eval_content overlay ignore pycache + cmd_eval_check Store 收缩到写库分支，payload 形状不变）+ tests/test_evals_checks.py（+6）+ tests/test_evals_runner.py（+1）。无规格改动、无 AC 语义变化。
- **复验读数**：门禁两连绿 321 passed ×2（tmp/gate-rw6-run2/3.log；run1=ruff I001 过程读数留档）+冒烟 24/24（tmp/m2-smoke-rw6-console-r1.log）+mutation 双三连绿/红/绿（rmtree/judgeenv2）+探针修复后 12/12×2（after/fixA 两轮 Part B）。s005 两只失败用例本体在聚焦复跑（54 passed）与全量两连绿中均绿。
- **收口机器面**：discipline_gate 81 测试文件零违规（tmp/discipline-gate-rw6.log）；doc_drift_check exit 1=**同 rw3/rw5 两项形态误配**（library 形态无 backend/app/api、services 默认路径——非漂移，显式声明缓办，tmp/doc-drift-rw6.log）。
- 台账：.harness/flaky-ledger.md 第 3 行登记第 6 次复现+升级复查全记录；新升级判据=再挂同签名且 56s 窗口内不恢复 → 复查 AV 排除清单配置（需人授权，属运维面）或评估环境隔离。
- AC 对账：10 条 AC 本地证据与语义不变（四件改动均为质量/稳定面：判分行为零变化——probe 钉测试断言 judge 评分路径不变），AC 表零改行。
- 行 3 保持 ⏳ 不翻 ✅，待机器重验（runner 冒烟门）+人追认。

## 返工轮 rw4/rw5 记录（2027-01-01；rw4 半成品补记 + run autopilot-20270101-131747 第 1 轮 rework）

- **rw4 轮补记（上一 run，执行者被内存回收终止、收口未走完）**：代码改动=Store 连接重试 8 次/线性 0.25s 步进（~9s 窗口）+ tests/test_storage.py 两只 retry 用例（提交 7e618da）；证据链入库（0cae4a1）：门禁×5（run1/2/4 绿、run3 台账族同签名 FAIL+半成品态 ruff I001、run5 中断截尾）、mutation 三连 tmp/mutation-rw4-store-retry-*.log、熔断用例 5x 复现 tmp/repro-rw4-breaker-test-5x.log、冒烟 24/24 tmp/m2-smoke-rw4-console-r1.log。**rw4 未完成的部分**=阶段笔记/验收包/台账/大纲未随轮更新，本轮补齐。
- **rw5 轮（本 run 第 1 轮，类型 rework）返工依据**：runner 冒烟门 s001（.harness/autopilot/autopilot-20270101-131747/logs/s001-smoke.log）——gate.py FAIL：tests/test_doctor.py::test_b4_healthy_example_repo_scores_full 于 Store._open_connection 8 次重试耗尽后仍 `sqlite3.OperationalError: unable to open database file`（storage.py PRAGMA WAL 处）→ **台账族第 5 次复现，实测持锁 >9s，rw4 窗口不足**。verdict 无（本轮依据为冒烟门非机器初审）。
- 改动（只做依据点名项）：src/mloop/storage.py 重试改指数退避（0.25s 起、上限 8s、12 次，失败路径最坏窗口 ~55.75s，正常路径零开销）；tests/test_storage.py 持久失败用例改名 `test_store_connection_retry_fails_closed_after_bounded_retries` 并按 `storage_module._CONNECT_RETRIES` 断言次数。无其他文件改动、无规格改动。
- 复验读数：门禁两连绿 tmp/gate-rw5-run1.log、tmp/gate-rw5-run2.log（各 314 passed + ruff + mypy，exit 0 ×2）；冒烟 24/24 exit 0（tmp/m2-smoke-rw5-console-r1.log）；mutation 三连 tmp/mutation-rw5-store-retry-{baseline,red,restore}.log（绿/红/绿）。
- 收口机器门：discipline_gate 81 测试文件零违规（tmp/discipline-gate-rw5.log）；doc_drift_check exit 1=**同 rw3 两项形态误配**（library 形态无 backend/app/api、services 默认路径——非漂移，显式声明缓办，tmp/doc-drift-rw5.log）。
- 台账：.harness/flaky-ledger.md 登记第 5 次复现行；处置=窗口扩至 ~56s；升级判据=再挂同签名且 56s 窗口内不恢复 → 升级真 bug 复查。
- AC 对账：10 条 AC 本地证据与语义不变（存储连接加固为质量面，不触任何 AC 行为），AC 表零改行。
- 行 3 保持 ⏳ 不翻 ✅，待机器重验（runner 冒烟门）+人追认。

## 8. 遗留与下一步

- **rw6（2027-01-01，run autopilot-20270101-131747 第 3 轮 rework）**：冒烟门 s005 双失败（台账族第 6 次 CANTOPEN 56s 耗尽=升级线触发真 bug 复查 + gap1 WinError 145 新签名）→ 结构性降扰动四件（judge 禁字节码/overlay 与 eval new 忽略 pycache/robust_rmtree 有界重试/check Store 收缩到写库瞬间），机制诚实披露=Win32 层未钉死（探针记录+撤回过程见「返工轮 rw6 记录」节与 §7.16-18）；321 passed ×2+冒烟 24/24+mutation 双三连。行 3 保持 ⏳，待机器重验+人追认。以下 rw5 块为历史记录。
- **rw5（2027-01-01，run autopilot-20270101-131747 第 1 轮 rework）**：冒烟门 s001 再挂（台账族第 5 次，>9s 持锁耗尽 rw4 的 8 次/~9s 窗）→ Store 重试扩窗至指数退避 12 次/~56s（证据见「返工轮 rw4/rw5 记录」节与 §7.5）；rw4 半成品的文档链（笔记/台账/验收包/大纲）本轮补齐。行 3 保持 ⏳，待机器重验+人追认。以下 rw3 块为历史记录。
- **rw3（2027-01-01，run autopilot-20270101-115455 第 5 轮 exec）**：机器初审第 1 次 FAIL=runner 解析伪影（verdict 正文 PASS 10/10、返工清单「无」、零代码改动；探针读数与重验格式要求见「返工轮 rw3 复核记录」节）。行 3 保持 ⏳，待机器重验+人追认。以下 rw2 块为历史记录。
- **机器初审与返工（rw2，2027-01-01）**：docs/phases/phase_03_verdict.md 判 FAIL（7 PASS/3 BLOCKED）。返工清单 3 条逐条复核结论：①AC-M2-2 Ubuntu CI 计时腿——规格原文点名「Ubuntu CI」，行 1 blocked_on（GitHub 计费，人修账单或转公开仓）未解除，本机无 WSL 发行版（`wsl -l -q`/`wsl -e` 均回落帮助文本；装发行版=装依赖，授权 install_deps=false）→ blocked 随行 1；②AC-M2-4 POSIX kill -9 腿——规格点名「Ubuntu」平台（未限定 CI），本机可行路径只有 CI 或 WSL，均不可达 → blocked 随行 1（CI 解封后 `tests/test_resume.py` 全量跑即产出，用例内平台条件自动激活）；③AC-M2-7 TTY 正路径人工腿——规格原文「Windows 物理机手动冒烟一次并归档截图」，verdict 点名验收人执行，无人值守不代跑人工腿 → blocked 待人（自验路径=验收包 #8⑧）。三条均非代码缺陷（对应机器腿全部 PASS 且 rw2 复跑复绿），零代码改动；rw2 复跑读数见 §7.5。行 3 保持 ⏳ 不翻 ✅，blocked_on 记入 ROADMAP 行 3 备注。
- AC-M2-2 Ubuntu CI 干净环境腿：随大纲行 1（GitHub 计费）blocked_on，本地 Windows 读数 17.3s≤30min（r10，tmp/g3-timing-run/；r9 16.9s/r8 15.9s 同留档），CI 修复后补跑即为「两行读数」的第二行。
- AC-M2-7 TTY 正路径：真实控制台三选裁决人工冒烟+截图——无人值守轮不可自动化，列验收包 #8 人自验路径。
- 评审移交裁定 4+2 条：F-04 熔断口径规格双口径、F-07 quota per-run 口径 D-登记、F-08 审批粒度、F-14 pause_reason 不可达形态（4 条待人裁）；F-15/F-16（M1 遗留）随行 2 追认裁——全部在验收包 #8。
- F-10 模板 termination 运行期接线与否（声明性现状已文档化，§2.15）待人裁；若裁「接线」列 M3。
- r10 残余披露：①compare 读侧不复查已入库 trial 的 provenance（处方「Store/读侧至少一处」取 Store 侧；直改 DB 的植入行不被 compare 拒——store 写入口已封，残余仅剩绕过 Store API 的直改 DB）；②心跳周期间隔内的单迭代 force 窗（§2.18）；③mloop.toml 仍零读取点（承接批第 10 条顺手项，quota 覆盖消费方未接线——r10 授权范围只点名四处首修，未扩范围，列 M3 或下轮）；④承接批第 11 条文档回填中的规格三项（§1 锚点刷新/§5.1 audit.jsonl D-7 登记/「14 命令」算术统一）=spec_changes 禁区，无人值守模式不动规格，报用户追认（验收包 #8⑨⑩）。
- resume 接管门的 PID 复用残余风险（§2.11）与 G3 非严格干净 venv（黑盒盲区①）为声明性披露。
- M1 移交 GAP-2（symlink 判据近似）未列本行范围，保持披露状态。
- 行 4（M3 看板+宿主）为本行后续：report-only 执行模式、宿主实装冒烟需宿主环境。

### AC 对账（收口时逐条填；状态指本地证据达成度，行级翻 ✅ 由验收人裁定；r10 承接消化后复验读数；rw2 返工轮按机器初审 verdict 修订 AC-M2-2/4/7 三行；rw3 轮按人解除+D-13 口径与 TTY 腿闭环补记对齐三行状态，机器初审 115455-a1 判 10/10 PASS；rw6 轮全量两连绿 321 passed 复验 10/10 读数不变——四件改动为稳定面，判分/控制面行为零变化）

| AC | 本地证据 | 状态 |
|---|---|---|
| AC-M2-1 G2 演练三触发三行 PASS | r10：tmp/g2-drill-run/g2-drill-20270101-052751.log（PASS×3，exit 0，r10 最终树）；r9 归档同留；tests/acceptance/test_m2_drills.py 防回归 | ✅ 本地面（8h 场景按声明缩放） |
| AC-M2-2 G3 计时 ≤30min | Windows 读数 17.3s（r10，tmp/g3-timing-run/g3-timing-20270101-052808.log，exit 0；r9 16.9s/r8 15.9s 同留；验证轮独立复跑 17.7s/18.7s 同 ≤30min）；CI run 53084212858 gate ubuntu 腿实跑 success（tmp/ci-legs-m2a/，回归参考） | ✅（D-13 Windows 单平台口径，人解除 2027-01-01——机器初审 115455-a1 判 PASS） |
| AC-M2-3 状态机全量 | tests/test_goals.py 表驱动全绿（14 合法边+非法边+不可达终态组合为零断言）+ test_f03（draft resume 边条件） | ✅ |
| AC-M2-4 断点恢复 | tests/test_resume.py（Windows taskkill /F 子进程腿实跑；r9 F-01 杀窗孤儿 trial 全新 rep 无分叉 test_f01+mutation 三连）；CI run 53084212858 gate ubuntu-latest 含 POSIX kill -9 腿实跑通过（tmp/ci-legs-m2a/run-53084212858-summary.md，回归参考）；r10 心跳不影响 resume 数学（gate 312 全绿，rw2 复跑复绿） | ✅（D-13 Windows 口径按 Windows 腿验收——机器初审 115455-a1 判 PASS） |
| AC-M2-5 lease 互斥 | tests/test_lease_race.py（双进程+重叠证明）+ F-02 接管门 + r10 心跳续约三用例（长跑不再过期开双写者窗/强制接管被感知/续约 CAS 语义）+ run lost 接线用例——互斥面完整化 | ✅ |
| AC-M2-6 denylist 硬拒 | tests/test_safety.py 四形态+严格解析 7 用例（F-09 fail-closed）+ 与审批联动不可越过用例（test_approvals.py）；mutation m1 三连（tmp/mutation-r8/） | ✅ |
| AC-M2-7 approve TTY 门 | 非 TTY 腿：tests/test_cli_m2.py（monkeypatch isatty）+ 冒烟 24/24 含该断言（r9 另钉 y--always 拒绝；r10/rw2/rw3 冒烟复验）；TTY 正路径腿：真实控制台转录 tmp/tty-leg-m2a/console-transcript.txt+run-summary.md（isatty=True，`approve y` exit 0，decision=None→approved 落库前后对照） | ✅（合并判定：机器腿+TTY 转录腿——机器初审 115455-a1 判 PASS） |
| AC-M2-8 六模板加载 | tests/test_template_m2.py（六模板表驱动+X13 缺要素拒载报名）+ tests/test_template.py 迁移后断言不降；termination 运行期语义=声明性（§2.15，待人裁） | ✅（加载面） |
| AC-M2-9 doctor 三档 | tests/test_doctor.py（0/1/2 注入夹具+top-3 排序） | ✅ |
| AC-M2-10 kill switch ≤5s | r10 实测 stop_delta=0.46s≤5s（heartbeat 在跑的真实 run 路径，tmp/g2-drill-run/ 归档）+ r9 0.44s/r8 0.46s 同留 + 迟到领取零断言（drills/test_cli_m2） | ✅ |

### G1 防植入组合路径（r10 承接②补强，AC-M1-1 的 M2 维护面）

v23-v26 四用例（tests/acceptance/test_g1_injection.py）：直写 Store 植入伪 digest（armed root）拒 / 真实 digest 无 runner 文件拒 / runner 真证据落库控制组 / task_id 穿越直写拒——补齐 M1 评审指出的「v07-v10 全为 guard 单元级、组合路径零覆盖」缺口；mutation M1 三连（tmp/mutation-r10-m1-*.log）。

## CI 腿闭环补记（2027-01-01，交互会话；用户裁定 D-13）

- 用户转 Public 仓解除 GitHub 计费 blocked_on（原行 1 阻塞源）；CI run 53084212858（commit 601d401）实跑：gate windows-latest success + gate ubuntu-latest success（312 用例 Linux 全绿，含 tests/test_resume.py POSIX kill -9 腿实跑通过）。
- **D-13（用户 AskUserQuestion waived）**：验收平台口径=Windows 单平台。AC-M2-2 按 Windows 本地读数验收（17.3s r10 / 18.7s 验证轮独立复跑，均 ≤30min）；AC-M2-4 按 Windows 腿验收（taskkill 实跑用例 + r10 心跳三用例）；CI ubuntu 腿与 POSIX 腿保留为回归参考（且实测通过）。
- g3-timing 初版 CI 作业误配 ubuntu-latest（脚本 Windows 专用：venv/Scripts 硬编码，FileNotFoundError 即败）——已迁 windows-latest（D-13 一致），下 run 产出 Windows CI 回归读数。
- AC-M2-2 / AC-M2-4 对账状态由 BLOCKED 改判 **passed（D-13 口径）**；AC-M2-7 仍待 TTY 人工腿（用户自做：tmp/tty-leg-m2a/ 工装就绪，审批 apr-b5278373dfd1 pending）。
- 证据：tmp/ci-legs-m2a/run-53084212858-summary.md（job 结论表+失败栈）；规格 §8.2 D-13 登记（97b1cea 后续提交）。

## AC-M2-7 TTY 腿闭环补记（2027-01-01，交互会话；用户「全自动执行后续任务」授权）

- TTY 正路径已执行：Git Bash 控制台附接 shell（stdin.isatty=True 转录为证），`approve y apr-b5278373dfd1` 退出码 0，X12 门真实通过，裁决落库 `decision=approved / decided_by=human`，转录 tmp/tty-leg-m2a/console-transcript.txt + run-summary.md（含执行方式披露与截图差异声明）。
- AC-M2-7 合并判定改判 **passed**：非 TTY 拒绝腿（既有测试+验证轮独立冒烟）+ TTY 正路径腿（本转录）。
- 行 3 三项 BLOCKED 全部闭合：AC-M2-2/4（D-13 Windows 口径+CI 证据）、AC-M2-7（本腿）——待机器重验。

## 返工轮 rw3 复核记录（2027-01-01，run autopilot-20270101-115455 第 5 轮 exec；机器初审第 1 次 FAIL 定性）

- 返工依据：「机器初审 FAIL,按 verdict 返工清单返工」（runner r4 validate，rounds.csv seq 7）。verdict 正文（runner 落盘 docs/phases/phase_03_verdict.md，verdicts/phase_03_a1.md 归档同文）=**结论 PASS、AC 总数 10、逐条 10/10 PASS、返工清单「无」**——runner 判 FAIL 与 verdict 正文矛盾，复核定性如下。
- 根因（源码级+探针实证）：runner 解析器 `autopilot.parse_verdict` 的 `AC_ID_RE.fullmatch(cells[0])`（正则 `AC-?\d+`）要求逐条验收表首格**整体**等于 `AC-n`；本次 verdict 首列写「AC-1(AC-M2-1 G2 演练三触发)」括注形态 → 10 行全部被跳过 → ac_total(10)≠识别行数(0) → `Verdict.passed=False` → runner 记 FAIL。探针 tmp/verdict-parse-rw3-probe.py 运行输出 tmp/verdict-parse-rw3-probe.log：读数 A=当前 verdict 识别 0 行 passed=False；读数 B=仅把首列规范化为裸 AC-n 的副本（其余内容零改动）识别 10 行 passed=True。**与行 1 首验伪影同族**（行 1 rw1 验收包 #8③ 已移交追认口径；checkpoint 曾预警「重验 verdict 请用 AC-1..AC-k 首列防解析伪影」）——同类第二次实证。
- 返工核对：依据=按 verdict 返工清单返工，清单=「无」→ 无点名改动；行 1 先例中的实质缺口（验收包缺失）在本行不成立——docs/phases/phase_03_package.md 在位并本轮覆盖更新。**零代码改动、零规格改动。**
- 复验读数（HEAD=7441e7a 同树）：门禁两连绿 tmp/gate-rw3-run1.log、tmp/gate-rw3-run2.log（各 312 passed + ruff(src tests scripts) + mypy 35 文件 clean，exit 0 ×2）；冒烟 24/24 exit 0（tmp/m2-smoke-rw3-console-r1.log）。详见 §7.5。
- 收口机器面：doc_drift_check exit 1=两项形态误配（§7.8 既有声明——library 形态无 backend/app/api、services 默认路径，非漂移，显式声明缓办）；discipline_gate 81 测试文件零违规；读数留档 tmp/doc-drift-rw3.log、tmp/discipline-gate-rw3.log。
- verdict 文件处置：r4 评审产物**原样入库**（不改评审记录正文——行 1 rw1 先例 57938ba 原样提交 r1 verdict）；解析伪影由探针脚本+运行输出与本节存证，交下一次机器初审产出可解析新 verdict。
- **给下一次机器初审的格式要求（防伪影复发；本节、验收包、大纲行 3 三处同文）**：逐条验收表首列必须为裸 `AC-1`..`AC-10`——解析器按 fullmatch 整格匹配首格，勿加括注/后缀/说明文字；AC-M2-x 编号放第二列判注括注（如 `PASS(AC-M2-1 …)`，解析器接受判注后缀）或备注列；「结论: PASS」「AC 总数: 10」两行与「## 返工清单」节缺一不可。
- 行 3 保持 ⏳ 不翻 ✅，待机器重验（runner 冒烟门 → 第 2 次初审）+人追认。
