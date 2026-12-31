# 第 2 行 机器验收初审(run autopilot-20270101-005619,第 3 次)

结论： PASS

AC 总数： 7

## 逐条验收

表中 AC-1..AC-7 对应规格 AC-M1-1..7;全部证据均为本人本轮实跑或本人打开核对。

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | tests/acceptance/test_g1_injection.py 脚本内 v01-v22 逐条编号注释，本人实跑 22 passed(并含 gate 216 passed ×2 内) | 覆盖规格例举全部攻击族：伪造台账行(v01-v04)/绕过 compare(v15 X5)/复用 settlement id(v05-v06)/篡改 evidence(v02,v11)/植入分数(v07-v10)/路径逃逸直写(v12-v14,v22);≥20 变体 100% 拦截达标；「符号链接评测目录」无字面 symlink 用例，以路径穿越近似(GAP-2 已留档，Windows 需特权) |
| AC-2 | PASS | tests/test_wire_roundtrip.py 本人实跑 8 passed;含 reasoning(openai reasoning_content/anthropic reasoning_blocks)与多模态 image_url 用例 | 规格写 tests/test_wire.py,实际文件名 test_wire_roundtrip.py——命名偏差非实质，断言集完整且全绿 |
| AC-3 | PASS | tests/test_loop.py::test_b6_budget_exhaustion_triggers_toolless_summary_round + tests/test_cli.py::test_run_budget_zero_produces_toolless_wrapup_summary(本人实跑绿)；src/mloop/loop.py _summary_round 构造 LLMRequest(tools=[]) 硬禁 | FakeProvider 离线无网络；收尾轮不再执行工具有测试钉 |
| AC-4 | PASS | tests/test_evals_freeze.py 10 passed(含判据阈值篡改)；tests/test_cli.py b3 链(篡改→check 退出 1→repair 退出 0)与 b5 X5(篡改→compare 退出 2);test_g1_injection.py::test_v15;本人沙箱探针：冻结→篡改 task 文件→check 退出 1 报 invalid(X5 错误消息) | 判据本体成立；注意 GAP-1(见盲区 2):check 对冻结未篡改 eval 会静默降级 frozen→valid,已实测复现、已披露列 M2 首修，不影响本条判据 |
| AC-5 | PASS | tests/test_evals_stats.py 11 passed(Wilson 12/14 oracle (0.6007,0.9600)±0.002——本人独立复算 (0.600586,0.959906) 吻合)+ tests/test_evals_runner.py 10 passed(五态互斥映射) | 五态单列、非分 trial 不计分有钉；快照 state_counts 五态齐全 |
| AC-6 | PASS | tests/acceptance/test_m1_end_to_end.py 本人实跑绿(init→eval new→check→freeze→goal new→run×2→compare→status);tests/fixtures/demo-repo/snapshot/compare-snapshot.json 打开核对：Wilson 区间 0/5→[0,0.434482]、5/5→[0.565518,1](本人独立复算逐一吻合)+漂移清单+<10 警告+五态计数 | 夹具纯合成(calculator 桩+算术 judge+合成任务)，无真实数据；两次复跑确定性 |
| AC-7 | PASS | 本人复跑 tmp/m1-cli-smoke-r5/run-six-commands.py:14/14 退出码全中(六命令+重复 init/重复 freeze/冻结态 repair/未知 goal 四条拒绝路径)，与执行者留档 six-commands-r5.log 同读数；Windows 本机 gate(==CI 同一入口 scripts/gate.py)×2 全绿 | CI 腿随行 1 blocked_on(GitHub 计费，环境性，验收包 #6①/#8② 如实披露)；ci.yml 已装配 windows-latest job 跑同一 gate(内含六命令 CLI 集成测试)，账单修复即闭合；接受替代证据由追认裁定 |

## 范围漂移

- 提交面 8e67f0f..HEAD 共 8 提交；相对上轮 verdict 时点(6 提交)新增 1bff693(M1 实现收口提交)与 40c822c(台账刷新)，均为本行计划内动作。
- 实现模块面(loop/budget/agent/tools/collaboration/hooks/events/context/evals/storage/assets/cli/llm/messages/protocols/types)全部落任务包 docs/tasks/M1-kernel-eval-tasks.md TASK-1..14 规划内；CLI 恰为规格 5.3 的 M1 子集(init/eval×5/goal×9/run/compare/status),无 doctor/approve/budget/halt/audit 越界；模板仅 optimize-loop(符合 Q-10 锚定)。
- pyproject.toml 仅加 [project.scripts] 入口与 ruff 夹具豁免，dependencies=[] 零运行时第三方(A 本轮实测：gate 内 test_zero_deps 哨兵绿)。
- 规格自 68660d5 入库以来 diff 仅现状锚点更新与 D-4/D-6 回填(门 1 用户决定)，§7 验收条目零改写；docs/tasks 仅状态行更新；无新增依赖、无与红线冲突改动。
- 观察项(非本行新增，r1 已核)：tmp/prd-parts/、tmp/tools/(PRD 修复工装)系 68660d5「docs 收编」决定入库；本行过程日志/冒烟/mutation 留档均在未跟踪 tmp/,未混入提交。

## 返工核对

- 依据=「机器初审 FAIL,按 verdict 返工清单返工，详情 docs/phases/phase_02_verdict.md」,拆 3 点核对：
- ①「机器初审 FAIL」核实：verdict 正文为 PASS 7/7、返工清单=无；FAIL 由 runner 解析器 `AC-?\d+` 不认 `AC-M1-x` 命名所致(阶段笔记 §8、验收包 #8④ 一致记载，runner 脚本在仓外不可复核)——落实：本人本轮 7/7 独立复测(gate ×2+定向测试+冒烟+沙箱探针)全 PASS,证实 FAIL 无对应工作产物缺陷。
- ②verdict 返工清单本身=「无」→ 无未落实点。
- ③r1 原始 7 点返工(上轮已判闭合)本轮抽验仍成立：G1 22 变体/收尾轮/冻结篡改链/五态+E2E/CLI 六命令/笔记与包落盘全部本人复测在位，上轮盲区点名的「独立评审记录缺位」已闭合(docs/phases/phase_02_review.md r5 重建落盘)、「ROADMAP 行 2 证据/SHA 陈旧」已刷新(40c822c,gate-r5 216 ×2/六命令 r5/SHA=1bff693)。
- 全部落实。

## 盲区

- AC-M1-7(及 AC-M0-2/AC-G-1 复跑腿)CI 在本环境不可验证(GitHub 计费，行 1 blocked_on 继承)：本地 Windows 实跑为替代主证据，是否接受由追认裁定。
- GAP-1(本人实测复现，实现-规格偏差):`eval check` 对冻结且未篡改的 eval 退出 0 并把 validity 由 frozen 降级回 valid,降级后再篡改检测静默失效——规格 §4.2 Eval 状态机无 frozen→valid 边、F3.3 唯一回路是 repair --reason。已披露(docs/phases/phase_02_review.md、笔记 §8、包 #6③)列 M2 首修；AC-4 判据本体实测不受影响。追认时应知悉该缺陷在当前树存在。
- GAP-2:AC-1 例举「符号链接评测目录」无字面 symlink 用例，以路径穿越近似(guard 运行时 resolve 比对可拦)，已留档。
- D-6 机制口径：MLOOP_LIVE_MODEL 开关仅在文档，src/tests 无实现(本人 grep 证实)；真实模型冒烟未发生——AC 证据全离线，规格 AC 侧本要求 FakeProvider,无 AC 影响，建议 M2 前对齐。
- profile.run_smoke 仍为版本导入冒烟，六命令实跑脚本未正式化入 profile(笔记 §8 已列 M2 正式化遗留)。
- doc-drift 检测 N-A(库/CLI 形态无 HTTP 端点)，按纪律显式声明缓办留档(tmp/doc-drift-r3.log)。
- 规格未派验收者执行变异检查，步骤 7 条件未触发、本轮未执行；执行者自查 mutation 三连留档 tmp/mutation-r2/(5 份)+tmp/mutation-r3/(2 份)，本人抽验 cli-r3.py.bak 与当前 src/mloop/cli.py 字节一致(git diff --no-index 无差异)、收尾 git status 无 tracked 残留——还原用字节备份而非 git restore,方式合规。

## 红线扫描

- 无(密钥：tracked 树仅离线测试占位符「sk-super-secret-key」「sk-offline-test-key」与 help 文本字段名 api_key,无真实 key;MLOOP_LLM_CONFIG 仅 env 路径引用，凭证文件在仓外；tmp 过程日志无 key 模式命中;.env 已 gitignore 且未跟踪；提交面无 __pycache__/.log 杂物混入；唯一文件删除=docs/phases/ROADMAP.md→docs/plan/ 迁移(r1 已核)，无用户文件删除；夹具纯合成、未触碰真实数据目录；测试/冒烟/探针均在系统临时沙箱；本轮验收收尾 git status tracked 改动=0)。

## 返工清单

- 无
