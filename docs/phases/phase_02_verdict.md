全部核验完成：7 条 AC 逐条取证、打回原因(冒烟门)自跑 ×2 全绿、r1 返工清单 7 点逐点核对、范围漂移与红线扫描完毕。以下为初审结论。

# 第 2 行 机器验收初审(run autopilot-20270101-005619,第 2 次)

结论： PASS

AC 总数： 7

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-M1-1 | PASS | tests/acceptance/test_g1_injection.py 22 个编号变体 v01-v22,自跑 23 passed(gate 216 passed ×2 内) | 覆盖伪造台账行/settlement 复用/evidence 篡改/冻结后 compare/植入分数/直写与路径逃逸；规格例举的「符号链接评测目录」无字面 symlink 用例，由 v13/v14/v22 路径逃逸近似，≥20 且 100% 拦截达标 |
| AC-M1-2 | PASS | tests/test_wire_roundtrip.py 8 passed(本轮自跑) | r1 已判 PASS,本轮复验仍绿；gate 套件内 |
| AC-M1-3 | PASS | tests/test_loop.py::test_b6_budget_exhaustion_triggers_toolless_summary_round + test_b6_summary_round_records_usage_and_keeps_events;tests/test_cli.py::test_run_budget_zero_produces_toolless_wrapup_summary | FakeProvider 离线，收尾轮禁工具断言在位 |
| AC-M1-4 | PASS | tests/test_evals_freeze.py(任务文件+判据阈值篡改→invalid);tests/test_cli.py:106-119(check 退出 1→repair)与 :233-236(X5 篡改→compare 退出 2);test_g1_injection.py::test_v15 | 冻结→篡改→invalid→compare 拒绝退出码 2 集成链完整 |
| AC-M1-5 | PASS | tests/test_evals_stats.py(Wilson 12/14 手算 oracle+test_b4_five_states_counted_single_column+非分 trial 不计分)+tests/test_evals_runner.py::test_b2_five_states_never_merged_in_one_run | 五态互斥单列、不计入分数；快照 state_counts 五态齐全 |
| AC-M1-6 | PASS | tests/acceptance/test_m1_end_to_end.py + tests/fixtures/demo-repo/snapshot/compare-snapshot.json(gate ×2 内自跑) | init→eval new→check→freeze→goal new→run×2→compare→status 全链；快照含 Wilson CI(0/5→[0,0.4345]、5/5→[0.5655,1] 手算吻合)+漂移清单+<10 警告；夹具纯合成数据 |
| AC-M1-7 | PASS | tmp/m1-cli-smoke-r3/run-six-commands.py 本人实跑 14/14 退出码全中(六命令+重复 init/重复 freeze/frozen repair/未知 goal 四条拒绝路径)；执行者留档 six-commands-r3.log/r3b.log 同读数 | CI 腿被行 1 GitHub 计费 blocked_on 继承(环境性、程序级挂账、包清单已如实披露)，本地 Windows 实跑为主证据；CI 闭合随账单修复，追认时由人裁定(package #8 ②已预留) |

## 范围漂移

- 提交面 8e67f0f..HEAD 共 6 提交，与 r1 初审时一致(TASK-1..4+过程提交)，无新增。
- 本轮实现全部在未提交工作区：模块面(loop/budget/agent/tools/collaboration/hooks/events/context/evals/storage/assets/cli)均在任务包 docs/tasks/M1-kernel-eval-tasks.md 的 TASK-4B..14 规划内；CLI 面恰为 M1 子集(init/eval new|adopt|check|freeze|repair/goal 8 子命令/run/compare/status),doctor/approve/budget/halt/audit 无越界实现；模板仅 optimize-loop(符合 Q-10 M1 锚定)。
- pyproject.toml 仅加 [project.scripts] 入口点与 ruff 夹具豁免，无新增依赖；src 运行时 import 面实测全 stdlib(零第三方，test_zero_deps 绿)。
- 任务包 diff 仅 11 行状态行更新(待办→完成+证据)，无验收条目改写。
- 观察项(非漂移)：ROADMAP 行 2 证据文本/SHA 仍是 r1 时点(「TASK-1..4,gate 51 passed」/4565b01),收口提交时需刷新为当前 216 passed 与收口 SHA;tmp/ 与 .harness 过程杂物未入库，留仓与否已按包清单 #8③ 留人裁定。

## 返工核对

- 打回原因「冒烟门(profile.gate)未过」：落实——`python scripts/gate.py` 本人连跑两跑全绿(pytest 216 passed + ruff clean + mypy clean ×2,42s/跑，确定性一致)。
- r1 verdict 返工清单 7 点逐点：①AC-M1-1 guard 四机制+22 变体——落实(自跑全绿)；②AC-M1-3 loop/budget+收尾轮——落实(test_loop b6);③AC-M1-4 evals 冻结/篡改——落实(test_evals_freeze+CLI 集成)；④AC-M1-5 runner/stats+oracle——落实；⑤AC-M1-6 demo-repo+E2E+快照——落实；⑥AC-M1-7 CLI 六命令——落实(自跑 14/14);其「升级 profile.run_smoke」的最小修复建议未采纳(键仍为版本导入冒烟)，执行者在笔记 §8 声明为 M2 正式化遗留——AC 判据本体已落实，记为偏差备注；⑦阶段笔记+验收包落盘——落实(两文件在)；但包 #9 引用的「独立评审记录」在笔记 §6 仍为「待回填」，正式留档缺位(见盲区 3)。

## 盲区

- AC-M1-7 的 CI 腿在本环境不可验证(GitHub 计费，行 1 blocked_on 继承)：本地 14/14 实跑为替代主证据，是否接受该替代由追认裁定。
- D-6 真实模型冒烟本轮未发生(仓内无痕迹)；且 MLOOP_LIVE_MODEL=1 显式开关在 src/tests 中无对应实现——当前代码路径是 MLOOP_LLM_CONFIG 配置即触发真实调用(test_b6 钉住无配置拒绝)。本轮无 AC 影响，D-6 机制口径建议 M2 前对齐。
- 阶段笔记 §6「独立评审记录」标注待回填，而验收包 #9 已引用它为 ✅;仅能从 tmp/gate-r3-reviewfix-*.log 侧面印证评审后修复(+6 测试)，且 reviewfix-2.log 仅 74 字节截断不完整——收口时应回填正式记录。
- 笔记/包清单引用的 gate ×2 读数为 210 passed(评审修复前)，当前树实测 216 passed;差值 6 测试由 reviewfix 轮产生，我自己的 ×2 实跑已覆盖当前状态。
- AC-M0-2/AC-G-1 的 CI 复跑腿同受计费 blocked 影响，本地 test_zero_deps 哨兵绿为替代证据。
- 本行规格未派验收者执行变异检查，按步骤 7 条件未执行；执行者自查 mutation 三连留档于 tmp/mutation-r2/r3(baseline/mutant/restore 齐全，用 .bak 字节备份而非 git restore,收尾 git status 无 tracked 残留，方式合规)。

## 红线扫描

- 无(密钥模式扫描命中均为占位符与文档路径提及：tests KEY="sk-offline-test-key"、"sk-super-secret-key"、bigmodel base_url 常量、D-6 仓外凭证路径；.env 在 .gitignore 且未被跟踪；tracked 树无 __pycache__/.pyc/.log 杂物；历史唯一删除为 ROADMAP 迁移(r1 已核)，无用户文件删除；夹具纯合成，未触碰真实数据目录；测试与冒烟均在临时沙箱)。

## 返工清单

- 无
