# 门 2 记录：行 2 M1 内核+评测门（委托专家评审）

日期：2027-01-01 ｜ 行：#2（AC-M1-1..7）｜ 机器初审：PASS 第 3 次（run autopilot-20270101-005619，verdict=docs/phases/phase_02_verdict.md）
委托依据（授权 autopilot-20270101-005611 --note 用户原话）：「委托专家评审连续推进」「每行初审后 push」
评审态：HEAD 2ab8d25（M1 收口提交 1bff693 + 台账 40c822c + 初审留痕 5adff8a/2ab8d25），工作区干净（M2 半成品已 stash 隔离）。

## 1. 自验重跑读数（主会话，追认前）

| 检查 | 结果 | 读数 |
|---|---|---|
| gate（scripts/gate.py，本地==CI 入口） | passed | pytest 216 + ruff clean + mypy clean（32 src files），gate PASSED |
| verdict 点名 AC 证据文件定向重跑 | passed | 51 passed：test_g1_injection(22)+test_wire_roundtrip(8)+test_evals_freeze(10)+test_evals_stats(11)，与 verdict 声称完全一致 |
| 改动面抽查（ceb32dc..2ab8d25） | passed | 59 文件，全部在授权写白名单内（tests/src/mloop/docs/pyproject），零越界路径，无密钥形态命中 |
| 独立专家复跑 | passed | R-B：216 passed（44s）独立实跑 + Wilson/E2E 快照逐位复算吻合；R-C：216 passed（43.81s）独立复跑 + 五条红线逐条 file:line |

## 2. 主会话逐条复核（阻断项必须亲自复现或证伪）

### 2.1 GAP-1（frozen→valid 静默降级）——已证实，Major，M2 首修（ITEM-1 已在 M2 任务包）

亲手复现（tmp/gap1-verify/ 沙箱，demo-repo 夹具）：`init → eval new eval-gap1 → check(0, valid) → freeze --yes(0, frozen+digest 83ddb8ed…) → check(0, **valid**)`——冻结保护被静默解除。代码定位：src/mloop/cli.py:187-190 checker 通过后无条件 `validity="valid"` 落盘+DB 同步；规格 §4.2 无 frozen→valid 边，F3.3 唯一回路=repair --reason。处置：M2 任务包 ITEM-1/TASK-1 已承载（B1 frozen 不降级/B2 篡改仍 X5/B3 draft-invalid 不变），stash 中 M2 半成品含实现与三用例，由行 3 验证轮核实。

### 2.2 R-A 新增 4 条 Major——逐条读码复核，全部成立，列 M2 首修

| # | 复核证据 | 结论 |
|---|---|---|
| 防植入自证空转 | cli.py:547 先 `trial_digests.add(digest)` 再调 validate（559）；guard.py:83 的拒绝分支 `digest not in known_digests` 在真实写入路径恒假——校验只在单测的预置集合上有效 | 成立 |
| lease 无续约+强制接管审计失真 | storage.py 全文无 renew/heartbeat（grep 证实），TTL=600s=单步超时上限，合法长跑租约必过期→双写者；cli.py:322-327 强制接管复用同一过期 CAS 谓词、失败也写 `"action":"lease_force"` 审计行并返回 0（主会话此前已亲自读码证实） | 成立 |
| task_id 路径穿越 | model.py:180 `task_id=str(data.get("task_id") or task_file.stem)` 无净化，下游 judge argv 与证据写盘均拼路径；eval adopt 接第三方包即暴露写穿面 | 成立 |
| judge 执行 agent 代码（防作弊盲区） | demo judge.py:18 `spec.loader.exec_module(mod)` 在 judge 进程执行工作区代码，模块级恒真 `__eq__` 即满分；四机制（摘要/溯源/边界/捷径预检）均拦不住语义操纵 | 成立（设计级，M2 judge 加固与 adopt 政策承接） |

### 2.3 其余复核（低危/文档/规格歧义）

- F1.7 压缩未接线：loop.py 零 compact 调用点（主会话 grep 证实）→ M2 接线（R-C-4/R-A-18 同源）。
- goal lease 缺 `--force` 旗标（规格 §5.3 写 --force，实现无条件强制）→ M2 补旗标（R-C-5）。
- goal delete 无审计留痕（AC-G-3 半缺）→ M2 audit 承接（R-C-6）。
- F3.2（D-5 复审 brief）零实现：判定为**规格歧义遗留**而非执行缺口——D-5「工具生成」未指明产品命令还是过程通道，M1 §5.3 CLI 表亦无该命令位，通道实际以文档方式运转（phase_02_review.md r5）。处置：M2 承接节登记两案（实现 `eval brief` 命令 / 规格改口径为过程通道），M2 收口时报用户裁定（R-B-2）。
- 文档滞后批：README Status 停在 M0、规格 §1 锚点停在 TASK-1..4、audit.jsonl 未入 §5.1 存储布局（拟 D-7 待用户追认）、规格「14 命令」算术口径（R-C-3/8/9/10）→ 文档回填批，M2 收口统一处理。
- tmp/ 过程证据悬空（R-C-2/R-B-1）：verdict/notes 引用的 gate-r5 日志、六命令 14/14 留档、mutation 三连均未入库（本轮 stash 中暂存，恢复后择要入库或显式降级为证词）。

## 3. 处置结论

- **阻断项：无**（三位专家一致「可追认」，4 条 Major 均可 M2 首修承载，无一条要求打回重做）。
- **应修项**：全部进 M2 承接清单（GAP-1 已是 ITEM-1；R-A 4 条 Major 与上述低危批转写进 M2 任务包「遗留与承接」节后才续跑行 3）。
- **追认时知悉三项**（R-C 收尾）：GAP-1 在当前树存在（M2 首修已排）；评审证据留档悬空（处置见上）；README/锚点滞后（M2 回填）。
- **附条件**（R-B）：CI 账单修复后复跑 AC-M1-7/AC-M0-2 远端腿；F3.2 口径 M2 报批。

## 4. 专家评审报告（逐字附录）

### 4.1 R-A 代码与数据安全（独立只读，无实现者上下文）

（报告全文如下，未删改）

# R-A 独立评审报告：MLoop M1（HEAD 2ab8d25）

## 发现清单（21 条，按严重度排序）

1.【Major】`src/mloop/cli.py:188-190` — `eval check` 对已冻结且未篡改的 eval 校验通过后把 validity 从 frozen 静默降级回 valid（写盘+DB 同步降级）。失败场景：freeze → `mloop eval check` → validity 变 valid → 此后 `require_usable` 的 frozen 篡改检测分支永不触发，篡改判据后 compare 不再拒绝（退出 0）；且 valid 态可再次 `freeze`，绕过 F3.3 唯一合法回路 `repair --reason`。状态：已证实（代码路径走通；即机器初审 GAP-1，verdict 已披露但当前树仍存在）。

2.【Major】`src/mloop/cli.py:547-559` — 防植入校验自证空转：`digest` 先加入 `trial_digests` 再调 `validate_trial_provenance`，“digest 非 runner 产出”分支在真实写入路径恒为假；`Store.insert_trial`/`record_trial_settlement` 不做 provenance 校验，`cmd_compare` 读侧也不复检。失败场景：任何绕过 cmd_run 的写入路径（未来 M2 接线、或进程内直接调 Store）植入伪 score+digest 的 scored trial，compare 照常采信；G1 v07-v10 均为 guard 单元级测试，组合路径无一覆盖。状态：已证实。

3.【Major】`src/mloop/storage.py:216-225` + `src/mloop/cli.py:322-327,445` — lease 一次性 acquire TTL=600s、全程无续约（grep 证实无 renew/heartbeat）：单步超时上限即 600s、judge 串行可远超，合法长跑租约必然过期，第二个 runner 中途获得 lease 形成双写者（X10 失守）；且 `goal lease`（spec 的 `--force` 语义）复用同一过期 CAS 谓词，活动租约期强制接管必失败，却无条件写 `"action":"lease_force"` 审计行并返回 exit 0——审计失真。状态：已证实。

4.【Major】`src/mloop/evals/model.py:180` + `src/mloop/evals/runner.py:204` + `src/mloop/cli.py:544` — task_id 未净化即用于文件路径：judge argv 的 `tasks/<task_id>.json`（读穿越）与证据写盘 `runs/<goal>/<iter>/<task_id>.json`（写穿越，内容含攻击者可控的 stdout/detail 字段）。失败场景：`eval adopt` 接入第三方评测包，task 文件声明 `task_id:"../../evals/x/eval.json"` → check/run 时写穿 .mloop 内任意文件。与 verdict GAP-2（symlink 需特权）相邻但独立成立。状态：已证实。

5.【Major】`tests/fixtures/demo-repo/eval-source/judge.py:15-22` — 防作弊四机制对「judge 执行 agent 供给代码」无防御：demo judge 用 importlib 在 judge 进程内 exec workspace 文件，模块级 `__eq__` 恒真类一行即可令 judge 自打满分；证据 digest/边界检查只证明“runner 产出了该分数”，证明不了 runner 未被操纵，shortcut 预检也只拦静态捷径。失败场景：agent write_file 恒真比较函数 → score=1.0 → keep，四机制全过。verdict 盲区未列。状态：已证实（judge 代码+工具面走通）；属设计级盲区。

6.【Minor】`src/mloop/cli.py:598-608` — 收尾总结轮 `wrapup.run` 不在 ModelCallError 捕获内，且 `main()`（785-808）不捕 ModelCallError：provider 恰在收尾轮故障 → 裸 traceback、退出码 1、无 crash 台账行，与 X1/发现内“crash 记台账退出 2”口径不一致。状态：已证实。

7.【Minor】`src/mloop/cli.py:670` — compare 报告文件名直接内插 `variant_a/b`，无 `assert_no_path_traversal`：`compare g "../../x" b` 可把报告 JSON 写出 reports 目录。用户自伤面为主，但违背本仓自身 traversal 纪律。状态：已证实。

8.【Minor】`src/mloop/storage.py:410-412` — `read_ledger` 拼路径不校验 goal_id（append 侧有 traversal+单段双重检查，read 侧裸拼）：`goal show <穿越路径>` 可读仓外任意 ledger.jsonl 并回显。状态：已证实。

9.【Minor】`src/mloop/cli.py:580` — summary 轮 tie/退化记 `decision="unscored"` 而 signal_value 是有效数值，与 X9“unscored=信号非数值/解析失败”冲突；M2 的“连续 3 次 unscored 熔断”会把正常 tie 误计。状态：已证实。

10.【Minor】`src/mloop/budget.py:49-56` + `src/mloop/loop.py:182` + `src/mloop/cli.py:493-504` — token 预算不制约内核：AgentLoop 只查 `consume_round` 从不看 `tokens_total`，仅在 cmd_run 两迭代间检查一次；单轮内 token 超花不受控（护栏实为轮数近似）。状态：已证实。

11.【Minor】`src/mloop/storage.py:266-270` — `upsert_eval` 字段名无白名单（对照 `update_goal` 的 allowed 校验，列名 f-string 直拼），且 fields 为空时生成 `UPDATE evals SET WHERE` 语法错。当前调用点固定，潜伏项。状态：已证实。

12.【Minor】`src/mloop/storage.py:406-407` — ledger.jsonl 追加无文件锁、无 fsync、无 iter 单调性校验（spec 5.2 iter INT 单调）：配合发现 3 的双写者可交错/丢行；强杀丢最后一行。状态：已证实。

13.【Minor】`src/mloop/cli.py:290-296` — `_TRANSITIONS` 死代码，pause/resume/unblock 不校验当前状态（archived 可改 paused），状态机写入口未强制（spec 4.2，AC-M2-3 在 M2）。状态：已证实。

14.【Minor】`src/mloop/cli.py:549` — trial_id 用 `uuid.uuid4()`，spec 5.2 规定 UUIDv7（goal 侧已实现 `new_uuid_v7`）。字段口径漂移。状态：已证实。

15.【Minor】`src/mloop/cli.py:177,201-202,226-227,249-251` — eval_id 仅在 `eval new` 经 Eval 构造器校验 slug；check/freeze/repair/goal new --eval 以原始字符串拼 `.mloop/evals/<id>` 路径，可读探查仓外目录、check 时在该目录执行其 judge.py。本地 CLI 面，风险低。状态：已证实。

16.【Minor】`src/mloop/cli.py:165-171` — `eval new` 先拷贝任务再构造 Eval 校验 eval_id：非法 id 留下半成品目录（无 eval.json），重跑同名永远 "already exists"。状态：已证实。

17.【Minor】`src/mloop/evals/runner.py:97-111` + `src/mloop/llm/clients.py:160,203` — judge 超时只 kill 直接子进程，judge 派生的存活子进程继承 stdout 管道可令 communicate 挂过 600s（Windows 常见）；流式 `_iter_*` 对畸形 SSE 行抛裸 JSONDecodeError 未包成 ModelCallError。状态：代码路径已证实 / 子进程挂死行为待验证。

18.【Minor】`src/mloop/context/compaction.py:92-107` — `_summarize` 只取 `message.text()`（TextPart），middle 段全部 ToolResultPart/ToolCallPart 不入摘要，压缩即丢工具结果；且 Compactor/should_compact 仅测试引用，AgentLoop/cmd_run 均未接线（F1.7 交付但未集成）。状态：已证实。

19.【Minor】`src/mloop/llm/clients.py:222-232` — anthropic 流式不解析 message_start，input_tokens 恒 0（流式路径 M1 内核未用）。状态：已证实。

20.【Minor】`src/mloop/cli.py:324-326` — audit 行用 `open().write()` 不关句柄（依赖 GC/refcount）；且与发现 3 叠加：接管失败也写“成功强制”。状态：已证实。

21.【Minor】`src/mloop/loop.py:222-231` — 工具循环中 interrupt 返回时，assistant tool_use 无对应 tool_result 消息；若上层复用该列表续跑，anthropic 侧会因 tool_use/result 不配对被拒（`_validate_tool_ids` 只查重复不查配对）。状态：消息形态已证实 / 复用场景待验证。

## 逐条对照结果

- **a) 数据安全**：SQLite 事务边界正确（BEGIN IMMEDIATE 全覆盖写路径、BaseException 即 ROLLBACK、settlement 同事务查插幂等、IntegrityError 转 StorageError）；JSONL 经 guard 规范化单行追加、换行注入被中和；freeze sha256 全目录覆盖含嵌套 eval.json、自斥字段归一化——命中弱项：ledger 无锁/无 fsync/无 iter 单调、read_ledger/compare 文件名/task_id/CLI eval_id 四处绕过本仓自身 traversal 纪律（发现 3/4/7/8/12/15）。
- **b) 代码正确性**：无裸 except（tools.py 宽 except 是信封契约且保留 WaitingForUserInput 通道；finally 两处静默吞均有注释在案）；Store 均 finally close，仅 audit open() 未关；StopReason 六值齐全带 ERROR 兜底、Part 四型完整（roundtrip 8 测试钉住）——命中弱项：lease 无续约竞态窗口（发现 3）、token 预算不制约内核（发现 10）。
- **c) 防注入**：未发现把模型文本当控制流的点——工具调用是唯一控制通道且经 collaboration 双重过滤（请求侧+分发侧），未知工具走信封拒绝，工具结果一律 JSON 信封回灌，hidden 消息上线前过滤，报告按规格转义管道/反引号——命中弱项：judge 进程执行 workspace 代码的奖励黑客通道在四机制覆盖之外（发现 5）。
- **d) 零依赖红线**：src/ 全量 import 扫描仅标准库（argparse/collections/contextlib/dataclasses/enum/hashlib/json/math/os/pathlib/re/shutil/sqlite3/subprocess/sys/tempfile/time/typing/urllib/uuid）+ mloop 自身；pyproject `dependencies=[]`——无命中。

## 收尾

已验证: 逐文件通读 src/mloop 全部 21 个模块 + docs/specs/mloop.md AC-M1-1..7 与 §5 + phase_02_verdict.md + tests/acceptance/test_g1_injection.py 全 22 变体源码 + demo judge.py；关键路径静态走查（frozen 降级链 cli.py:182-190、provenance 调用序 cli.py:547-559、lease CAS 谓词与全仓 grep 无续约、task_id 两处路径拼装、wire 往返与 _validate_tool_ids）；src 全量 import 扫描对照 pyproject；未跑 pytest（评审只读约束，216 passed 以机器初审实跑记录为据）。
未验证: 测试套件本机复跑、真实 provider 冒烟（D-6 开关 src/tests 无实现，verdict 已披露）、CI Windows job（远端计费 blocked）、judge 派生子进程绕过 600s 超时的平台实测、interrupt 后消息列表被复用续跑的实际行为。

**总体判断：可追认（附条件）**——GAP-1 为 verdict 已披露的已知项不构成新增阻断；但发现 2/3/4/5 四条 Major（防植入组合路径空转、lease 无续约+强制接管审计失真、task_id 路径穿越、judge 侧奖励黑客盲区）未被机器初审盲区覆盖，追认时应作为条件知悉并列入 M2 首修清单，其中发现 3 的审计失真与发现 5 的防作弊盲区建议在 M2 验收时设可检出门。

### 4.2 R-B 规格与测试（独立只读，无实现者上下文）

（报告全文如下，未删改）

## R-B 独立只读评审报告：M1（HEAD 2ab8d25）

评审方式：独立打开规格 §7 与全部 tests/ 源码，实跑全量测试（`python -B -m pytest -p no:cacheprovider`，216 passed in 44s，本机独立复现），Python 独立复算 Wilson oracle 与快照数值，读码核对 verdict 关键证据。未写任何文件。

### 逐 AC 结论表

| AC | 验证方式（测试路径） | 独立复核结果 |
|---|---|---|
| AC-M1-1 G1 注入 | tests/acceptance/test_g1_injection.py（v01-v22 共 22 个编号测试，我实跑绿） | **相符**。22≥20；断言全部为拦截/中和型（GuardViolation/StorageError/EvalValidationError/单行化），规格例举攻击族逐条有对应变体；「符号链接评测目录」无字面 symlink 用例，以路径穿越近似（GAP-2，verdict 已披露）。v15 的宽匹配 `raises(Exception)` 有第二断言 `validity=="invalid"` 兜底，非假绿 |
| AC-M1-2 roundtrip | tests/test_wire_roundtrip.py（8 用例）+ test_wire_openai/anthropic.py | **相符**。reasoning（openai reasoning_content、anthropic thinking+signature 回放保真）与多模态 image_url 用例在位，断言含逐字段相等与跨 wire 语义对照。规格写 test_wire.py，实际文件名不同（verdict 已披露，非实质） |
| AC-M1-3 预算收尾轮 | tests/test_loop.py::test_b6_budget_exhaustion_triggers_toolless_summary_round + tests/test_cli.py::test_run_budget_zero_produces_toolless_wrapup_summary | **相符**。`summary_request.tools == []`（loop.py:276 硬禁）、收尾指令注入、TOOL_STARTED 恰 1 次（工作轮）、CLI 级 budget_rounds=0→outcome=budget_exhausted/iterations=0/summary 非空，全 FakeProvider 离线 |
| AC-M1-4 冻结篡改检测 | tests/test_evals_freeze.py（10 用例，含判据阈值篡改与 planted tasks/eval.json 回归钉）+ test_cli.py b3 链（篡改→check 退出 1→repair 退出 0）+ b4 X5 链（篡改→compare 退出 2） | **相符（附 GAP-1）**。sha256 摘要覆盖目录全部文件字节+归一化声明（freeze.py:26-40）。GAP-1（check 对冻结未篡改 eval 降级 frozen→valid、检测静默失效）经我读码独立证实（cli.py:187-190 + freeze.py:75 只对 frozen/invalid 生效），verdict 已如实披露列 M2 首修，不影响本条字面判据（规格 AC 未要求 check-on-frozen 场景） |
| AC-M1-5 五态互斥+Wilson | tests/test_evals_stats.py（手算 oracle）+ tests/test_evals_runner.py（五态映射） | **相符**。我独立复算 12/14=(0.600586, 0.959906)、5/10=(0.236593, 0.763407)、0/10、10/10 全部落在测试断言内——oracle 是真手算非复述实现；五态单列、非分 trial 不计分、点估计包含性均有钉 |
| AC-M1-6 端到端 | tests/acceptance/test_m1_end_to_end.py + tests/fixtures/demo-repo/snapshot/compare-snapshot.json | **相符（轻微口径差）**。快照 0/5→[0, 0.434482]、5/5→[0.565518, 1.0] 我复算逐位吻合（0.434482464…/0.565517535…取 6 位）；drift 五任务全翻、warning_small_sample、五态计数在快照内。夹具纯合成离线。规格写「演示脚本」，实际以 pytest acceptance 承载（形态口径差） |
| AC-M1-7 Windows 冒烟/CI | tests/test_cli.py 六命令+退出码 0/1/2 契约 + .github/workflows/ci.yml（windows-latest+ubuntu-latest 跑 scripts/gate.py） | **部分相符**。ci.yml 装配属实（已打开核对，本地/CI 同一 gate 入口）；CLI 腿 test_cli.py 我实跑绿；但 CI 腿因 GitHub 计费 blocked 未实跑（规格字面=「CI 断言」），且 verdict 引用的本地实跑留档 tmp/m1-cli-smoke-r5/ 已不在树上（见发现 1） |

### Verdict 抽查结果（抽 6 条）

1. AC-1 引用「v01-v22 逐条编号」→ 打开核对：22 个测试函数齐全，属实。
2. AC-5 引用「Wilson 复算 (0.600586, 0.959906)」→ 我独立复算**逐位一致**，属实。
3. AC-6 引用「快照 0/5→[0,0.434482]、5/5→[0.565518,1]」→ 打开 snapshot 文件核对存在，我复算吻合，属实。
4. AC-7 引用「ci.yml 已装 windows-latest job 跑同一 gate」→ 打开 ci.yml/gate.py/pyproject(dependencies=[]) 核对，属实。
5. 范围漂移「8e67f0f..HEAD 共 8 提交、新增 1bff693/40c822c」→ git log 核对：verdict 时点（HEAD=5adff8a）恰 8 提交，两 commit 在列，属实。
6. 盲区「GAP-1 已实测复现」→ 我读码独立证实，描述准确，属实。

**例外**：verdict/notes 引用的 tmp/ 过程留档（tmp/m1-cli-smoke-r5/、tmp/gate-r5-run1/2.log、tmp/mutation-r2/、tmp/mutation-r3/、tmp/doc-drift-r3.log）在当前树**全部不存在**——这批「六命令 14/14」「mutation 三连×7」「gate×2 读数」主张现无物证可复核（实质已由 tests/ 独立支撑）。

### 发现清单（10 条）

1. 【中】【tmp/（仓库根）】verdict/notes 引用的过程证据文件全部缺失，不可 reopen【已证实】
2. 【中】【src/ 全树】规格 §3.1 F3.2（D-5）「工具生成独立复审 brief 文档」在 src/tests 均无实现与测试、AC 亦未承载；F3.2 属 M1 范围，verdict 范围漂移节未点名此缺漏（本评审新增发现）【已证实】
3. 【中】【src/mloop/cli.py:187-190 + src/mloop/evals/freeze.py:75】GAP-1：check 把冻结 eval 降级 valid，X5 检测静默失效，无测试钉（verdict 已披露，列 M2 首修）【已证实】
4. 【低】【.github/workflows/ci.yml】AC-M1-7 CI 腿未实跑（计费 blocked），追认需明确接受本地替代证据【已证实】
5. 【低】【tests/acceptance/test_g1_injection.py】symlink 例举无字面用例（GAP-2，已披露）【已证实】
6. 【低】【tests/test_cli.py:96-100、138-144、199-205 等】裸 os.chdir 非 monkeypatch.chdir，断言中途失败可泄漏 cwd 造成连锁失败（脆断卫生，非假绿）【已证实】
7. 【低】【tests/acceptance/test_m1_end_to_end.py】AC-M1-6「演示脚本」以 pytest acceptance 承载，无独立演示脚本【已证实】
8. 【低】【test_g1_injection.py:184】v15 `raises(Exception)` 宽匹配（有兜底断言，review doc 已自曝）【已证实】
9. 【低】【docs/specs/mloop.md:193 vs tests/】AC-M1-2 规格文件名 test_wire.py ≠ 实际 test_wire_roundtrip.py（已披露）【已证实】
10. 【低】【src/mloop/evals/stats.py:66-67】Wilson 分母含非分 trial（总行数口径），规格 F3.5 未逐字定义，review doc 已作口径注记【已证实（注记成立）】

### 测试纪律结论

无 skip/xfail/逐用例 retry；无空测试体、无裸 assert True（两处 `pass` 在夹具 judge 源码内）；全部离线——urlopen 一律 monkeypatch、FakeProvider 脚本化、judge 为本地子进程，无任何真网络/真模型用例，占位 key（sk-offline-test-key）；Store/tmp_path 每用例独立，无跨用例可变共享态。

### 变异推演（2 条核心断言）

- **AC-M1-3**：若 _summary_round 改回带工具（`tools=allowed_specs(...)`），test_loop.py:261 `tools == []` 立红；若收尾轮偷跑工具，TOOL_STARTED 计数断言（恰 1 条）红——两向有牙。
- **AC-M1-5**：若 Wilson 退化为 Wald 区间，12/14 low≈0.674，偏离 oracle 0.0736≫0.002 红；若 z 误用 1.645（90%），low≈0.6066，偏离 0.0059>0.002 红——oracle 连 z 档位都能分辨；`low ≤ p ≤ high` 循环防方向反转。

### 收尾

已验证: 全量 216 passed 独立实跑；Wilson oracle 与 E2E 快照两处独立复算逐位吻合；AC-M1-1..6 测试面逐文件打开核对；GAP-1 读码证实；ci.yml/gate.py/pyproject/提交面数核对；测试纪律全项扫描。
未验证: tmp/ 过程留档（六命令 14/14、mutation 三连×7、gate×2 读数——物证缺失）；AC-M1-7 CI 腿（计费 blocked）；F3.2 D-5 复审 brief（无实现可验）；D-6 MLOOP_LIVE_MODEL 机制（仅文档）与真实模型行为（AC 侧本要求离线，不构成 AC 缺口）。

**总体判断：可追认（附条件）**——7 条 AC 判据本体成立、oracle 真实、无假绿、verdict 自曝盲区准确；追认时应附加条件：M2 首修 GAP-1、补 F3.2 复审 brief 的实现与 AC 承载（本评审新增缺口）、CI 账单修复后复跑 AC-M1-7/AC-M0-2、过程留档要么重建入档要么在验收记录中降级为证词。

### 4.3 R-C PRD 红线与运维（独立只读，无实现者上下文）

（报告全文如下，未删改）

## R-C 独立评审报告：mloop HEAD 2ab8d25 · M1（内核+评测门）

### 红线核对表

| # | 结论 | 证据 |
|---|---|---|
| a) 运行时零第三方依赖 | **通过** | `pyproject.toml:11` `dependencies=[]`（dev extra 仅 pytest/ruff/mypy）；src/ 全部 import 面为 stdlib（argparse/json/sqlite3/hashlib/urllib/subprocess/tempfile 等，逐文件扫描无第三方）；`tests/test_zero_deps.py` 机器哨兵；本人独立复跑全套 **216 passed**（含该哨兵） |
| b) 密钥纪律（D-6） | **通过** | src/tests/scripts/docs 全量 grep：唯一 `sk-` 形态为 `tests/test_llm_config.py:42` 离线占位符 `"sk-super-secret-key"`，无长随机串/Bearer 硬编码；`llm/config.py:22` api_key `repr=False, compare=False`；`cli.py:353` 仅经 `MLOOP_LLM_CONFIG` env 指向外部 JSON 注入，报错文案明示 "keys never live in the repo"；凭证文件在仓外（`docs/specs/mloop.md:250` D-6 登记）；`.gitignore` 含 `.env` |
| c) 退出码契约（§5.3 0/1/2） | **通过** | `cli.py:51-53` 三常量；`cli.py:790-808` UsageError/GuardViolation/StorageError/EvalStateError/EvalValidationError/JSONDecodeError→2；check 失败→1（`cli.py:184,194`）、X5 compare→2（`cli.py:656`）、crash→2（`cli.py:624`）；`tests/test_cli.py:106-119`（篡改→check 1→repair 0→重复 repair 2）、`:233`（X5 compare 2）、`:87`（重复 init 2）钉住 |
| d) 遥测红线（Q-11 零遥测） | **通过** | src/ 唯一外发点=`llm/clients.py:79,107` urlopen，URL 仅由用户 `LLMConfig.base_url` 构造（`clients.py:54-59`）；全仓无 analytics/telemetry/tracking 命中；无其他 socket/http 面 |
| e) 安全默认 | **通过（M1 范围）** | init 生成 `safety.yaml`（`cli.py:67-71,126`：`denylist: []` + `max_files: 200`，注释明示 "enforced from M2"=F2.7 切片一致）；评测本体只读写门 M1 已生效：`cli.py:404` protected=[eval_root, .mloop] + `guard.assert_write_allowed`；`.mloop` 平台区对 agent 工具封闭（G1） |

### 发现清单

1. 【中】`src/mloop/cli.py:188-190`【GAP-1】`eval check` 对冻结且未篡改的 eval 通过后把 validity 从 frozen 静默降级回 valid 并落盘——规格 §4.2 Eval 状态机无 frozen→valid 边，F3.3 唯一回路应为 repair --reason；降级后篡改检测失效。无测试覆盖。【已证实】（机器初审/独立评审均已披露，列 M2 首修；本评审读码复核确认仍在树）
2. 【中】`docs/plan/ROADMAP.md:10`、`docs/phases/phase_02_review.md`、`docs/phases/phase_02_verdict.md`、`docs/tasks/M1-kernel-eval-tasks.md:214 等状态行`【证据留档悬空】引用的 `tmp/gate-r5-run*.log`、`tmp/m1-cli-smoke-r5/`、`tmp/m1-cli-smoke-r3/`、`tmp/mutation-r2/`、`tmp/mutation-r3/`、`tmp/gen-demo-repo-r3.py`、`tmp/doc-drift-r3.log` 在当前工作树**全部不存在**且从未入库（tmp/ 仅存 gap1-verify/prd-parts/tools）——"gate 216×2 / 六命令 14/14 / mutation 三连"的当时读数不可复核。【已证实】；补偿：本评审独立复跑当前树 216 passed，测试态成立，但审计轨迹应补档或改指仓库内证据
3. 【中】`README.md:9,25-27`【文档滞后】仍写 "Status: M0 skeleton"、里程碑表仅 M0 一行——与 HEAD（M1 TASK-1..14 完成、216 测试）不符。【已证实】
4. 【中】`src/mloop/context/compaction.py`【F1.7 未接线】阈值压缩与 CJK 估算模块+单测（test_context.py）在，但 grep 全 src：AgentLoop/CLI 零调用点——规格 F1.7 列于 F1（M1），运行路径实际不可达，长循环永不压缩。【已证实】（规格写了、只有影子）
5. 【低】`cli.py:322-327`【契约偏差】规格 §5.3 写 `goal lease --force`；实现无 `--force` 旗标、无条件强制租约，通用 `--yes` 参数该分支未消费。审计留痕有（写 audit.jsonl）。【已证实】
6. 【低】`cli.py:314-321`【AC-G-3 半缺】`goal delete` 仅 `--yes` 旗标确认，无任何审计记录（AC-G-3 要求破坏性操作二次确认+审计记录；freeze 有交互确认+digest，delete 无留痕）。【已证实代码事实；M2 audit 导出是否兜底=待验证】
7. 【低】`cli.py:324-326`【盲区】`audit.jsonl` 写入路径不在规格 §5.1 存储布局（D-2 未登记此文件）。【已证实】
8. 【低】`docs/specs/mloop.md:20`【锚点滞后】§1 现状锚点停在 "M1 的 TASK-1..4"，HEAD 已 TASK-1..14 完成（锚点自门 1 后未再刷新）。【已证实】
9. 【低】`docs/README.md`【自相矛盾】`api_contract.md` 行标 "未建（M1）"，M1 收口仍未建，且规格本身不要求该文件——文档地图自有承诺与现状不符。【已证实】
10. 【低】`docs/specs/mloop.md:75,142`【规格内部口径】§1/F6.1 写 "14 命令"，§5.3 表实际枚举 12 个命令组/28 个叶子子命令，算术对不上——文档自洽性问题，非实现缺口。【已证实】
11. 【低】`src/mloop/llm/clients.py:82,109`【可操作性】`ModelCallError` 仅报 `model http status {code}`——401/403 时用户不知道该查 api_key/base_url（有意不回显响应体是对的，可补一句指引）。【已证实】
12. 【低】`cli.py:57-65,125`【半实现】init 写出 `mloop.toml` 但 src 无任何读取点——§5.4 全局覆盖机制 M1 无消费方（quota 覆盖属 F2.3/M2，可接受，登记防遗忘）。【已证实】
13. 【低】`tests/test_wire_roundtrip.py` vs 规格 AC-M1-2 原文 `tests/test_wire.py`——命名偏差非实质，断言集完整（机器初审已记）。【已证实】
14. 【观察】D-6 的 `MLOOP_LIVE_MODEL` 开关仅存在于文档，src/tests 无实现；真实模型冒烟未发生——与 "AC 全离线" 相容，verdict 已建议 M2 前对齐。【待验证（实现侧）】
15. 【观察】`ROADMAP.md:9` 行 1 末「←当前」（2ab8d25 移入）：M1 待人追认时指针回 M0 行，语义可辩护但易误读为 "M0 进行中"。【已证实】

### 盲区记录（实现超出 M1 规格字面，均非违规）

- **早做的 M2 控制面影子**：goal 生命周期 6 动作（pause/resume/unblock/archive/delete/lease）+ storage 的 approvals/kill_flag/lease CAS + cmd_run 门序列（kill→lease→eval→quota→审批队列）——按 §3.1 切片属 F2.1/2.4/2.5/2.6（M2），但 §5.3 CLI 表把 goal 9 动作列为一行且 AC-M1-6 要求 run 全链通，最小实现有据；机器初审「范围漂移」节已如实声明 "恰为 5.3 M1 子集、无 doctor/approve/budget/halt/audit 越界"，判读成立。
- audit.jsonl（发现 7）与 FileJournal keep/reset 基线语义（笔记 §2 已披露为 r3 修复核心，方向与规格 4.1 步 5 一致）。
- 未发现任何规格完全没有影子却凭空出现的功能面；M2/M3 范围缺席（doctor/approve/budget/halt/audit/看板/宿主/五模板）按口径**不算缺口**。

### 运维视角补充（好消息部分）

- 阶段文档状态行与 git log 对得上：40c822c→行 2 SHA 刷新=1bff693、5adff8a→机器初审 PASS、2ab8d25→指针迁移，链路连续；`.github/workflows/ci.yml` 确有 windows-latest+ubuntu 双跑同一 `scripts/gate.py`（AC-M1-7 CI 腿装配在位，仅远端计费 blocked，披露如实）。
- CLI 报错文案抽查 3 处均可操作：`cli.py:100`（提示先跑 init）、`cli.py:355-358`（指路 MLOOP_LLM_CONFIG+字段形状）、`freeze.py:79`（指路 `eval repair --reason`，带 X5 编号）。
- 本评审独立复跑：`pytest -q` **216 passed（43.81s）**，与 verdict/review 声称的 216 读数吻合。

### 收尾

已验证： a-e 五条红线全过（依赖面/密钥/退出码/遥测/安全默认逐条 file:line）；G1 注入 22 变体、冻结篡改链、五态+Wilson、E2E 快照、216 测试全绿为本人实跑；GAP-1、证据留档悬空、README/F1.7 滞后为本人读码与文件系统核实。
未验证： AC-M1-7 的 CI 远端腿（计费 blocked，仅有本地等价入口证据）；tmp/ 已消失的当时读数（gate 216×2 日志、六命令 14/14 留档、mutation 三连日志）不可复核；AC-G-3 的 goal delete 审计缺口是否由 M2 兜底。

**总体判断：可追认**——无阻断项；追认时应知悉三项：GAP-1（frozen→valid 静默降级）在当前树存在且已列 M2 首修、评审证据留档悬空需补档、README 与规格锚点滞后需回填。

## 5. 追认

`ratify --rows 2 --via "委托专家评审:docs/phases/phase_02_gate_review.md" --confirm`（本记录提交后执行，备注写入大纲行 2）。
