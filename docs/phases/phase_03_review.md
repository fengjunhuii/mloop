# M2 控制面+资产 独立代码评审（phase_03_review）

评审者上下文：本评审未继承任何实现上下文，为独立第三人评审；依据仅有 git 工作区未提交 diff（src/mloop/{cli,storage}.py 修改、assets/__init__.py 修改、assets/optimize_loop.py 删除、templates/ 六 JSON、{safety,goals,approvals,doctor}.py 新增、tests 9 新 + 2 改、scripts/{g2_drill,g3_timing}.py 新增、pyproject.toml）与规格唯一事实源 docs/specs/mloop.md（§4.2/§5.1-5.4、F2.x/F4/F5、X 系、§7 AC-M2-1..10）。评审过程中以临时探针脚本 tmp/probe_review_r1.py 实跑复现（只读 src/tests，不修改、不提交）。质量门独立复跑：pytest 278 passed / 1 failed（聚焦复跑绿，见 F-18）、ruff check src tests 全绿、mypy 无问题。

---

## 一、发现清单（按严重度降序）

### F-01【高】强杀窗口：--resume 重跑迭代导致 trial 表与 ledger/evidence 永久分叉
- 位置：src/mloop/cli.py:495-515（`_resume_state` 以 ledger 尾行定 next_iter）、cli.py:688-701（settlement_id=`goal:variant:task:iter` 去重回写）、src/mloop/storage.py:479-513（`record_trial_settlement` 幂等跳过）。
- 症状：进程在「本迭代 trial 已逐任务结算、ledger 行尚未追加」窗口被强杀后，`--resume` 从 ledger 断点重跑同一迭代号：settlement_id 相同 → trial 行保留旧值（旧分数、旧 evidence_digest），而本轮 ledger 行、decision、best、`runs/<goal>/<iter>/*.json` 证据文件全部按**新打分**写入。探针 D 实测：rep=1 的 5 条 trial 仍为 scored 1.0，ledger iter1 却是 unscored，且旧 evidence_digest 与被覆盖后的证据文件全部失配。
- 影响：违反 F2.5「SQLite 权威 + 台账」的同源语义——compare 用 trial 表（旧分数）出报告，台账与证据链却是新裁决；旧 trial 的 provenance 指向已被覆盖的证据文件，X5 式完整性校验类机制若复用必报失配。AC-M2-4 只防住「重复计费」（幂等达成），未防住分叉。
- 建议：resume 预检「trial rep 存在但对应 ledger iter 缺失」的孤儿结算——先补写该迭代 ledger 行或将孤儿 trial 标 superseded 后 rep+1；或 settlement_id 掺入内容摘要使重跑产生新 id。
- 标记：**已证实**（探针 tmp/probe_review_r1.py 场景 D 实跑复现）。

### F-02【高】--resume 无条件接管未过期 lease，无持有者活性检查
- 位置：src/mloop/cli.py:530-541（acquire_lease 失败 + args.resume → 直接 `update_goal(lease_owner="resume:...")` 覆盖，非 CAS）。
- 症状：任意外部进程持有 TTL 600s 的未过期 lease 时，`run --resume` 照样接管并跑完整轮（探针 C：holder acquire 成功后 resume exit 0）。代码路径上不存在任何活性探测（无 PID/心跳），故第一个 runner 若仍活着即被并行双跑。
- 影响：X10/AC-M2-5 的 lease 互斥承诺可被 `--resume` 旁路：双进程并发写 ledger、trials、goal 行（其合法性恰是 F-01 分叉的放大器）。`goal lease`（无旗标，见 F-06）与 resume takeover 均可静默抢锁。
- 建议：接管仅允许两种形态——lease 已过期（`lease_until < now`）走 CAS（`WHERE lease_owner=旧值`），或显式 `--force` + 审计；否则拒绝并提示等待 TTL。
- 标记：**已证实**（接管行为探针实跑；「双活进程并发损害」为直接推论，未做双进程演示——待验证）。

### F-03【中】goal resume/unblock 执行状态边时不携带 §4.2 注明的边条件
- 位置：src/mloop/cli.py:346-351（resume/unblock → `transition_goal(…, "running")` 纯拓扑校验）；src/mloop/goals.py:29-38。
- 症状：规格 §4.2 定义 draft→running 边带前置条件「run：eval 已绑定+quota ok」。探针 B 实测：无 eval 的 draft goal 执行 `mloop goal resume` 直接变 running（exit 0）。
- 影响：控制面语义漂移——goal 可处于 running 而从未通过 run 门；doctor/status 呈现与门控事实不一致。run 侧 should_run 仍会拒（无 eval），故非安全洞，而是状态机边条件只实现了一半。
- 建议：resume 动作在 current=="draft" 时复用 `should_run` 的 eval 绑定检查后再落边。
- 标记：**已证实**。

### F-04【中】熔断口径与规格 §5.4「Goal 生命周期累计」冲突，实现取「连续尾」
- 位置：src/mloop/goals.py:91-112（`count_trailing` + `circuit_breaker_tripped`）；tests/test_goals.py:220-227（固化连续口径）。
- 症状：§5.4 写明「crash 熔断=3（Goal 生命周期累计）」，而 X4/§4.2 写「连续 crash 3 次」——规格自身两种口径。实现取连续尾窗口：crash→keep→crash→keep→crash 不熔断。
- 影响：按 §5.4 字面口径漏熔断（无人值守场景 crash 反复穿插成功迭代时预算持续消耗）；且实现未在任何代码注释/文档声明口径取舍。
- 建议：与规格所有者确认口径后二选一：改累计（ledger 全量 COUNT decision=crash）或在规格 8.2 登记「连续」为准；两处测试随之收敛。
- 标记：**已证实**（实现口径与规格文本冲突为事实；哪一口径「正确」待规格裁决）。

### F-05【中】--termination dry 将 draft→running，与「goal state untouched」注释矛盾；dry 下 apply_approved 照常落盘
- 位置：src/mloop/cli.py:556-569（apply_approved 于 556 行先执行、transition 于 559-560 行先执行、dry 早退于 564 行）。
- 症状：探针 A 实测：draft goal 执行 `run --termination dry` 后 status=running。代码注释声称「dry is a validation pass: gates run, no iterations, goal state untouched」。另 apply_approved 在 dry 早退之前执行——带 `--approval required` 的 dry 趟会真实写盘已批准文件。
- 影响：验证性运行永久改变 goal 生命周期与工作区，违背 dry 的直观契约与代码自述；后续 should_run/doctor 语义随之变化。
- 建议：dry 分支提前到 transition 与 apply_approved 之前返回；或修正注释并在文档声明 dry 的副作用语义。
- 标记：**已证实**（transition 部分探针实跑；apply_approved 顺序为代码序直读）。

### F-06【中】§5.3 契约旗标 `goal lease --force` 缺失；无旗标的 lease 静默强夺
- 位置：src/mloop/cli.py:1089-1093（goal 子命令统一只挂 `--yes`，lease 不读它）。
- 症状：探针 E 实测：`mloop goal lease <id> --force` → argparse 退出 2「unrecognized arguments: --force」；`mloop goal lease <id>`（无旗标）exit 0 直接强制接管。审计留痕（lease_force）符合契约。
- 影响：与 §5.3「goal … lease --force」契约面不符；强夺这一破坏性动作反而零确认零旗标。
- 建议：为 lease 增加 `--force` 必选旗标（配合 F-02 的接管语义一起收口）。
- 标记：**已证实**。

### F-07【低中】should_run 不检查 quota（§4.1 门序第 4 项），为未登记规格的有意偏差
- 位置：src/mloop/goals.py:71-88（docstring 自述）；tests/test_goals.py:162-168（测试固化「exhausted 不拒新跑」）。
- 症状：§4.1 步 4 门序为 kill→lease→eval→**quota（budget_state）**→审批清空；实现以「gauge 是 per-run 的，持久化 budget_state 只供展示」为由跳过 quota 检查。
- 影响：X3 的恢复路径「提预算或新 Goal」实际不成立——exhausted goal（未 done/report_only 时）可直接重跑且轮次预算全新起算。偏差在 docstring 与测试中有声明，但未按规格 §9 惯例落 8.2 D-登记。
- 建议：在规格 8.2 补 D-条目追认，或在 should_run 对 persisted exhausted+非 running 组合给出提示性警告。
- 标记：**已证实**（偏差事实；是否「应改」待规格裁决）。

### F-08【低】审批队列门为全局粒度：任一 goal 的 pending 审批阻塞所有 goal 的 run
- 位置：src/mloop/goals.py:85-87（`pending_approval_count()` 无 goal_id 实参）。
- 症状：探针 F 实测：pending 审批属于 goal B 时，goal A 的 run 以 exit 2 拒绝。
- 影响：§4.1「审批队列清空」未指明粒度；多 goal 并行工作流中一个 goal 的积压卡死全部运行面，比规格字面更严。
- 建议：确认粒度意图；若 per-goal 传入 goal_id（Storage API 已支持该参数）。
- 标记：**已证实**。

### F-09【低】safety.yaml 解析静默降级：未知键/非法值回落默认且无任何告警通道
- 位置：src/mloop/safety.py:56-67。
- 症状：实测 `parse_safety_yaml("denylist: []\nmaxfiles: 5\nmax_files: notanumber\n")` → `SafetyPolicy(denylist=(), max_files=200)`：拼写错键与非整数均静默回落 200；`#` 截断使带 # 的路径模式不可表达。
- 影响：硬安全配置（F2.7/X6a 的载体）写错时不 fail-closed 也不提醒——用户以为收紧了 max_files/加了 denylist 键，实际全默认。doctor 只查文件存在性（doctor.py:68-71），不查内容畸形。
- 建议：未知键/非法值解析即拒绝（或至少 doctor 检查 + 解析告警）。
- 标记：**已证实**。

### F-10【低】六模板 termination 仅作加载门，运行时不消费
- 位置：src/mloop/cli.py:593-599（run 用 goal.budget_rounds + args.patience/threshold，从不读模板 termination）；src/mloop/assets/__init__.py:39-48。
- 症状：data-analysis patience=2、daily-triage budget_rounds=1、auto-experiment 的 threshold 语义等模板级终止差异不驱动运行；actual 值来自 goal 行默认 8 轮 + CLI patience 默认 3。M1 docstring「goal-level flags may override（默认值语义）」在迁移后变成「完全不接线」。
- 影响：F4.2「信号与终止见 PRD 3.4 表」的模板差异化实际只在 signals 的 `_metric_direction` 上生效一半；N4 门（拒 NEVER STOP）仍有效。
- 建议：goal new 时把模板 termination 烙进 goal 行作为默认（goal 级旗标可覆盖，回到 M1 声明的语义），或明确文档化「termination 仅声明性」。
- 标记：**已证实**。

### F-11【低】resume 恢复 best_score 硬编码 up 方向，与运行期 `_metric_direction` 口径不一致
- 位置：src/mloop/cli.py:505-513（`score > best_score` 固定）vs cli.py:483-492（运行期按模板 metric direction）。
- 症状：模板机制支持 direction=down（tests/test_template_m2.py::test_b3 构造了 down 信号），但 down 模板的 goal 中断续跑时 best 会取「最大值」而非「最小值」，后续 keep/revert 比较方向错乱。
- 影响：当前六个内置模板 metric 全为 up（templates/*.json 逐一核对），故为潜伏缺陷；一旦包数据新增 down 模板即触发。
- 建议：`_resume_state` 注入 direction，与 keep 判定共用同一比较函数。
- 标记：**已证实**（代码级不一致；运行时损害潜伏）。

### F-12【低】`approve y <id> --always` 静默忽略 --always
- 位置：src/mloop/cli.py:933-934（y 分支不读 args.always）。
- 症状：`--always` 仅在 n 分支消费；y+--always 组合按「允许一次」处理，无提示。
- 影响：矛盾旗标组合静默取其一，用户以为表达的是另一语义。
- 建议：argparse 层拒绝 y+--always 组合。
- 标记：**已证实**。

### F-13【低】todos.kind="approve" 与 approvals「一一对应」未落地
- 位置：src/mloop/storage.py:267-277（insert_todo 校验 kind 但无调用方产 approve 类）；src/mloop/approvals.py:71-93（request_approval 不同步建 todo）。
- 症状：§5.2 todos 字段注记「approve 类与 approvals 一一对应」；全仓检索 run/approvals 路径只产 "iterate" todo。五态中 approve 类永不出现。
- 影响：审批无 todo 追踪面（审计只能靠 audit.jsonl/approvals 表）；五态机 schema 完整但覆盖不全。
- 建议：request_approval 时同步建 approve todo，或规格 8.2 登记为 M3 承接。
- 标记：**已证实**。

### F-14【低】pause_reason=provider_error / eval_invalid 两条 §4.2 合法边实际不可达
- 位置：src/mloop/cli.py:346-347（CLI pause 固定 manual）；cli.py:647-669（provider 失败走 crash 行而非 paused）。
- 症状：§4.2 列 running→paused（provider_error/kill_switch/manual）与 eval_invalid 语义，实现仅 kill_switch/manual 有触发路径；X1 的 provider 失败按 crash+熔断处理（与 X1 文本一致），paused(provider_error) 恒空。
- 影响：行为偏安全侧，危害小；但「合法边全集」存在永不可达的参数化形态。
- 建议：规格口径收敛（删枚举或注明预留），或 runner 失败时提供降级 pause 选项。
- 标记：**已证实**。

### F-15【低】`mloop init` 无 §5.3「交互四问」
- 位置：src/mloop/cli.py:142-157（无任何交互，全部默认值）。
- 症状：契约行「交互四问+生成 .mloop/ 骨架」仅实现骨架+默认值（artifact 绑定/信号类型/执行位置/预算上限四问缺失）。M1 遗留，M2 未补。
- 影响：契约偏差（低危——默认值齐备且 goal/eval 均可后补）。
- 建议：登记 M3 或补四问（全部带默认值可直接回车）。
- 标记：**已证实**（M1 遗留，随本批契约表一并核对）。

### F-16【低】compare `--last` 死旗标
- 位置：src/mloop/cli.py:1110（定义）、cli.py:823-855（cmd_compare 从不读取）。
- 症状：§5.3「--last 看最近一轮」旗标被解析但无实现。M1 遗留。
- 影响：用户传 --last 无效果无提示。
- 建议：实现或移除并在契约表注明未提供。
- 标记：**已证实**（M1 遗留，随本批契约表一并核对）。

### F-17【低】scripts/ 目录 18 条 ruff 违例处于质量门外
- 位置：scripts/g2_drill.py:41-47、scripts/g3_timing.py（I001 导入序、RUF100 无效 noqa 等，共 18 条）。
- 症状：`scripts/gate.py` 只跑 `ruff check src tests`；`ruff check scripts` 报 18 errors。两个演练脚本为 AC-M2-1/2/10 的证据载体，lint 债会随时间腐烂。
- 影响：低——不影响运行时与门禁结果，但证据脚本可维护性受损。
- 建议：gate 纳入 scripts 或一次性 --fix（14 条可自动修）。
- 标记：**已证实**。

### F-18【信息】独立复跑质量门未全绿：flaky 台账预言的失败形态复现 1 次
- 位置：tests/test_cli_m2.py::test_run_unscored_breaker_blocks；.harness/flaky-ledger.md 2027-01-01 行。
- 症状：本评审独立全量 `pytest -q`：278 passed / 1 failed，失败签名 sqlite3.OperationalError（Store 连接阶段，Windows %TEMP% 新建 DB 瞬时锁形态）；聚焦复跑与整文件复跑均绿。与 flaky 台账登记的同用例同形态完全吻合（台账判读「冷启动抖动非真 bug，处置=复跑绿」自洽）。
- 影响：「279 passed 全绿」的声称在本机本轮不成立（278+复跑绿）；门存在非确定性风险，台账处置合理但水位应继续观察。
- 标记：**已证实**（本评审实测）。

### F-19【信息】演练/计时证据保真度备注（三处口径折扣）
- 位置：scripts/g2_drill.py:192-197（drill3 的 halt 由测试进程直写 defaults+goals，未经 `mloop halt` CLI 入口）；scripts/g3_timing.py:141-145（venv 用 --system-site-packages + pip --no-build-isolation，「干净环境」口径打折，脚本 docstring 已自声明 offline 取舍）；tests/acceptance/test_m2_drills.py（三触发与 g2_drill 逻辑一致，log 落 tmp/g2-drill-r8/）。
- 症状/影响：证据真实（logs 与脚本输出对得上，三行 PASS/计时 15.9s 均在），但①drill3 未走 CLI 的 halt 入口、②G3 非严格干净 venv、③AC-M2-2 Ubuntu 腿按脚本自述 blocked、④AC-M2-7 的 TTY 正路径物理机冒烟截图未在仓内归档。
- 标记：①②③**已证实**（脚本直读）；④**待验证**（仓内无归档物，无法判定是否已线下执行）。

### F-20【信息】M2 任务台账 16 个 TASK 状态行全部仍为【待做】
- 位置：docs/tasks/M2-control-plane-assets-tasks.md:52-217。
- 症状：任务包要求「状态行当场回写」，本批全部实现落码后台账零回写。
- 影响：纯记账问题；下游以台账取态的工具（如 drive/autopilot）会误判阶段未执行。
- 标记：**已证实**。

---

## 二、对照结果

### 2.1 代码反模式清单逐条对照

| 反模式 | 结果 | 依据 |
|---|---|---|
| 吞错（裸 except） | 基本零命中 | 全部 except 均窄化或带 noqa 理由；cli.py:807-810 release_lease 的 `except Exception: pass` 有注释声明「不得掩盖 run 结果」且发生于 finally（可接受）；read_ledger/read_audit 逐行 json.loads 不吞（坏行即 exit 2）。残余即 F-09 的静默回落（非 except 形态）。 |
| 静默降级 | 3 处命中 → F-09（safety.yaml 键/值回落）、F-11 相关（`_metric_direction` TemplateError→"up"，cli.py:484-488）、parse 未知键忽略。 | 已逐一列举。 |
| 时区/时间戳混用 | 零命中 | 全仓统一 `time.time()` epoch 秒；无 datetime naive/aware 混用。仅 audit.jsonl ts 为浮点、goals 为整秒（外观差异，drill 时间差比较两侧同为浮点，无实害）。 |
| SQL 注入 | 零命中 | 全部查询参数化（storage.py:334-351 list_approvals/pending_approval_count 动态拼 WHERE 但值全走 params）；`update_goal`/`upsert_eval` 的 f-string 列名来自硬编码白名单（storage.py:196-209）。 |
| 路径穿越 | 零命中（含探针核验） | `assert_no_path_traversal` 拒 NUL/`..` 段/盘符（guard.py:33-40）+ `_resolve_in_workspace` 工作区边界 + protected roots（.mloop/、eval 树）。重点核查 apply_approved 回放路径：preview 的 rel 在请求时已经 `_resolve_in_workspace`+`enforce_write` 双门，存储于 DB 后不可被 agent 篡改；探针 G 证 `.env`/`./x/./y` 归一化不失真。 |
| 竞态（多进程 SQLite） | 2 处命中 | WAL+BEGIN IMMEDIATE+lease CAS+claim_todo CAS+decide_approval CAS（decision IS NULL 单次裁决）均正确；命中即 F-02（resume 无 CAS 接管）与 F-06（无旗标强夺）。audit.jsonl 多进程 append 理论可交错（每条单行短写，风险极低，不单列）。 |
| 退出码语义 | 符合 | 0=成功/1=发现/2=用法环境 全命令统一；run：crash=2、熔断=1、kill/dry/patience=0（受控停机=0 可辩护）；拒绝类（should_run/TransitionError/ApprovalError/TemplateError/unknown id）一律 2。 |
| 密钥泄漏 | 零命中 | 模型 key 仅经 MLOOP_LLM_CONFIG env 路径进内存（cli.py:386-397），不打印不入库不入 audit；approval preview 存的是 agent 生成内容而非用户凭据。 |
| 零依赖约束破坏 | 零命中 | 新增模块 import 面：json/pathlib/fnmatch/sqlite3/dataclasses/uuid/argparse/time/typing.Protocol 全 stdlib；pyproject dependencies 未动（仅 package-data 加 templates/*.json）；tests/test_zero_deps.py 在独立复跑套件内绿。 |

### 2.2 测试纪律对照

- **期望值手算依据**：warn 降级用例注释给出 4/5=80% 边界（test_cli_m2.py:304-316，断言 ledger==4 可由 80% 阈值手算复核）；judge fixture 分数 0.0/1.0 由 5 任务用例数决定（helpers_evals.py TASKS 表），oracle 成立；drill 3 的 5s 界由 audit 两行时间戳差实测（探针口径与 AC-M2-10 原文一致）。
- **失败分支覆盖**：crash×3、unscored×3、denylist 命中、traversal、TTY 拒、unknown approval、重复裁决、always_deny 拒后续请求、lease 冲突 exit 2、repair 上限 exit 2、freeze 非 TTY 需 --yes——各有一例，覆盖良好。
- **状态机每条边**：test_b2_all_legal_edges_reachable 以「表推导期望集合 == 实际遍历集合」断言，全部合法边强制可达 + 17 组非法边拒绝（test_goals.py:32-109）——强度高。缺口：边条件（F-03）与 provider_error/eval_invalid 形态（F-14）不在表驱动范围内。
- **变异敏感性抽查**：翻转 should_run 的 eval 检查→test_b4_should_run_gate_chain 红；熔断阈值 3→4→test_b5/drill 红；去掉 pending 检查→doctor+should_run 红。**两处变异死区**：①tests/test_goals.py:231-254 `test_b5_goal_lifecycle_crash_count_via_ledger` 名字声称「breaker 读 goal 自身 ledger、resume 后存活」，实际只写了 2 行 crash ledger 然后断言 `"crash" in LEDGER_DECISIONS`——从未把该 ledger 喂给 circuit_breaker_tripped，删掉全部写账代码测试照样绿；②resume 的 best_score 正确性（F-11）无任何测试断言（down 模板场景不存在）。另 F-01 的 kill 窗口分叉形态无测试覆盖（test_resume 的轮询杀点落在「settlement 前/ledger 后」的概率窗口之外）。

### 2.3 规格 §5.3 CLI 契约表逐条核对

| 契约行 | 实现 | 判定 |
|---|---|---|
| `mloop init`：交互四问+骨架；已存在拒绝 | 骨架✓、存在即拒✓；四问✗（全默认值） | 部分符合（F-15，M1 遗留） |
| `mloop doctor`：0/1/2 三档 | score+top-3+三档注入夹具测试全过 | 符合 |
| `eval new/adopt/check/freeze --交互确认/repair --reason` | 全部在位；freeze TTY 询问或 --yes；repair reason required | 符合 |
| `goal new/list/show/pause/resume/unblock/archive/delete --二次确认/lease --force 审计` | delete --yes✓ 审计✓；`--force` 旗标✗（F-06）；resume/unblock 边条件✗（F-03） | 部分符合 |
| `run [--goal] [--resume]`：断点续 | 在位；分叉缺陷见 F-01/F-02 | 符合（带缺陷） |
| `compare goal: 前缀/--last/invalid 拒绝 exit 2` | goal:✓ invalid 拒✓；--last 死旗标（F-16，M1 遗留） | 部分符合 |
| `status` | 在位 | 符合 |
| `approve list/show/y/n`：y/n 仅 TTY，非 TTY exit 2 且状态不变 | 全部在位；monkeypatch isatty=False 用例断言 decision 仍 NULL | 符合 |
| `budget show/raise`：raise 二次确认 | --yes✓、必须超当前值✓、report_only→running 边✓（表驱动用例覆盖） | 符合 |
| `halt/unhalt`：halt 后 run 拒绝领取 | 全局 defaults+全 goal 旗标+审计+新建 goal 继承，测试覆盖 | 符合 |
| `audit`：从 approvals+ledger 导出 JSON | 在位，另含 audit.jsonl 全量（超集，无害） | 符合 |
| `--json` 全覆盖 | 全命令同一 payload 双渲染 | 符合（--json 须置于子命令前，规格未约定位置，不判偏离） |

---

## 三、收尾

已验证：独立复跑 pytest 全量（278/279，1 个 flaky 与台账吻合、聚焦复跑绿）、ruff check src tests 全绿、mypy 无问题；以探针脚本 tmp/probe_review_r1.py 实跑 8 个场景（dry 状态迁移、draft resume 边条件、lease 接管、kill 窗口 trial/ledger 分叉、lease --force 契约、跨 goal 审批阻塞、路径归一化、审批队列→apply 闭环正控）；规格 §4.2/§5.3/§5.4 与 F2.x/F4/F5/X 系逐条对照代码与测试；六模板 JSON、drill 脚本与 tmp/ 归档日志逐一核对；反模式九类逐条排查。
未验证：双活进程下 `--resume` 并发双写的实际损害（探针只证接管）；AC-M2-7 TTY 正路径物理机冒烟截图（仓内无归档物）；AC-M2-2 Ubuntu 腿（脚本自述 blocked）；PRD 3.4 模板信号/终止表的逐项数值对照（规格指定上游文档，不在本次评审源内）；test_lease_race 在慢调度器下的稳定性（仅本机一轮）。
