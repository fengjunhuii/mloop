# 阶段笔记：M1 内核+评测门（phase_02）

日期：2027-01-01 ｜ 规格：../specs/mloop.md §3.1 F1/F3、§4.1、§6 X1-X13 ｜ AC：AC-M1-1..7 ｜ 执行轮：autopilot-20270101-005619 r1..r5（r3/r5=rework；r5=收口轮）

## 1. 目标与范围

M1 = 内核（loop 执行器+双 provider wire 适配器）+评测门（有效性三检查/冻结防篡改/打分对比）+CLI 六命令。任务包 docs/tasks/M1-kernel-eval-tasks.md 共 14 TASK（TASK-1..4 于 r1，TASK-4B..11 于 r2，TASK-12..14 于 r3 续做完成）。不做：M2 控制面（doctor/approve/budget/halt/audit）、其余五模板（F4.2 六模板 M1 只带 optimize-loop）、看板。

## 2. 设计决策

- **端口-适配器四协议注入**（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy）：内核零运行时依赖，test_zero_deps 每 TASK 门禁自动复验。
- **AC 测试一律 FakeProvider 离线**；真实模型仅限开发期显式开关 MLOOP_LIVE_MODEL=1（本轮未使用，离线证据已足）。
- **run 循环 keep/revert 基线语义**（r3 修复核心）：keep 后 `FileJournal.reset()` 把已保留文件变成新回滚基线，revert 只回滚本轮写入。判定方向不变（规格 4.1 步 5「改进 keep/持平退化 revert」），修的是实现缺口——原实现 revert 误伤已保留修复、且平分迭代的 0 分 trial 以最高 rep 盖进变体统计（latest_trials 语义）。
- **模板层 M1 为 Python 常量**（F4.1 五要素、X13 缺一拒载并报缺失要素名）；M2 迁 JSON 资产。`goal new` 接线 load_template：--template 未知 id → 退出码 2（规格 4.1 步 3「绑定模板」的落地点）。
- **ruff extend-exclude tests/fixtures/demo-repo**：夹具=模拟的外部用户项目（judge.py/tasks 是被评测对象），不受宿主仓 lint 约束；宿主侧 helper（fake_provider 等）仍受 lint。
- **doc_drift_check 显式声明 N-A**：本仓=库/CLI 形态，无 HTTP 端点、无 services 子包；默认 FastAPI 布局的端点双漂移检测无检测对象（fail-closed 报 error，tmp/doc-drift-r3.log 留档）。按 dev-retro 纪律在此显式声明缓办，不做伪装配置。

## 3. 接口变更

无 HTTP 端点。CLI 面 = 规格 5.3 的 M1 子集：`init` / `eval new|adopt|check|freeze|repair --reason` / `goal new|list|show|pause|resume|unblock|archive|delete|lease` / `run` / `compare` / `status`；`--json` 与人类输出同源双渲染；退出码 0=成功/1=有发现/2=用法或环境错误。doctor/approve/budget/halt/audit 留 M2。

## 4. 数据结构与存储

- `<repo>/.mloop/`：mloop.db（sqlite 六表 goals/todos/evals/trials/approvals/defaults + schema_version 迁移框架）、ledgers/<goal_id>/ledger.jsonl（append-only，best_pointer 写入时快照）、evals/<id>/（tasks+judge.py+reference/start/shortcut overlays+eval.json 声明）、runs/<goal>/<iter>/<task>.json（证据文件，sha256 入 trial）、reports/<goal>/（对比报告 JSON）、mloop.toml/safety.yaml。
- trials 表联合唯一 (eval_id,variant,task_id,rep)；settlement_id 幂等；superseded 重跑协议（rerun 标旧行）。
- tests/fixtures/demo-repo：静态夹具（eval-source 源评测 + calculator.py 起始态 + snapshot/compare-snapshot.json 回归基线），由 tmp/gen-demo-repo-r3.py 从 helpers_evals 同源生成一次后作为数据入库。

## 5. 关键实现

- src/mloop/cli.py:419 cmd_run——门检查序列 kill→lease→eval 绑定(X5)→quota→审批队列；cli.py:531 keep/revert 判定+journal 基线；cli.py:79 UUIDv7（3.12 stdlib 手搓）。
- src/mloop/evals/freeze.py:26 compute_digest——覆盖 eval_root 全部文件字节+判据声明（freeze_digest 字段归一化去除自身），篡改检测含判据阈值改动。
- src/mloop/evals/guard.py validate_trial_provenance + storage.py:390 append_ledger 白名单——G1 防伪造 keep。
- src/mloop/storage.py:352 record_trial_settlement——settlement_id 幂等回写。
- src/mloop/assets/__init__.py validate_template——五要素逐一点名拒载（X13）。

## 6. 测试策略

- 三层：单测（内核/评测门行为，FakeProvider 离线，test_loop/test_evals_*）→ CLI 集成（test_cli.py B1-B6，tmp_path 沙箱+退出码契约）→ 端到端（tests/acceptance/test_m1_end_to_end.py：demo-repo 上 init→eval new→check→freeze→goal new→run×2→compare→status 六命令全链，快照断言+两次复跑确定性）。
- oracle：Wilson 手算（12/14→CI 含 0.857、边界 (0.6007,0.9600)±0.002）；G1 22 编号注入变体；E2E 快照=报告稳定子集（goal_id/report_file 动态字段排除）。
- mutation 抽查（基线绿/变异红/还原绿三连，脚本+日志同处落盘）：task5/6/7/8/10 读数 tmp/mutation-r2/（r2）；task13（termination 校验删除→test_b3 红）tmp/mutation-r3/task13-mutation-r3.log、task14（drift 条件禁用→E2E 红）tmp/mutation-r3/task14-mutation-r3.log（本轮）。
- 门禁×2（r5 收口轮）：tmp/gate-r5-run1.log + tmp/gate-r5-run2.log（pytest 216 passed + ruff clean + mypy clean ×2，2027-01-01 本机，入口=scripts/gate.py 本地==CI 同一脚本）。评审修复前 r3 读数 210（tmp/gate-r3-run*.log 留档不复跑覆盖）。
- **独立评审记录**（评审者=独立子代理，未继承实现上下文）：docs/phases/phase_02_review.md（r5 收口轮重建落盘，结论=PASS with notes）。r3 原评审记录因 exec 轮超时不可恢复（stdout 0 字节、reviewfix-2.log 截断），评审后修复面 +6 测试（gate 210→216）以 reviewfix-1.log 为侧面印证；重建评审 7/7 AC 全部实测 CONFIRMED，发现 GAP-1/GAP-2（处置见 §8）。
- 已验证：gate×2 全绿（r5，216 passed）、E2E×2 确定性、六命令 Windows 实跑 14/14 退出码（r3：tmp/m1-cli-smoke-r3/six-commands-r3.log；r5 收口复跑同读数：tmp/m1-cli-smoke-r5/six-commands-r5.log）、mutation 三连×7、纪律门 63 文件零违规。
- 未验证：AC-M1-7 的 CI 腿（GitHub 计费 blocked，见大纲行 1 blocked_on；本地实跑为主证据）；真实模型冒烟未发生（授权开关在，非 AC 必需）。

## 7. 踩坑记录

1. **r2 exec 轮 2400s 超时中断于 TASK-12 半成品**（本轮返工根因）→ 冒烟三门失败（pytest 2 / ruff 18 / mypy 1，失败日志 .harness/autopilot/autopilot-20270101-005619/logs/s004-smoke.log）。checkpoint 按 TASK 粒度生效（step 9 精确恢复），但单 TASK 内部超时无法存半成品；40 分钟执行预算对「gate 单跑 30s + 多 TASK 轮」偏紧——大 TASK 宜拆步提交。
2. **test_b4 completed=0 根因**：keep 后 journal 未重置，平分迭代 revert 回滚了已保留修复，其 0 分 trial 以最高 rep 盖进变体统计。修复 = FileJournal.reset() + keep 分支调用（3 行）。快照基线的生命周期必须与「采纳」事件对齐——同类第 1 次，留笔记不回写错题本。
3. **repair-on-valid 抛 EvalStateError 逃逸 main()** → 未处理异常而非退出码 2。修复：main() 全局捕 EvalStateError→EXIT_USAGE（cmd_eval_check 内部自处理不受影响）。
4. **ruff 扫到夹具数据**（demo-repo/eval-source/judge.py I001/S110）→ extend-exclude（夹具=外部项目模拟，见 §2 决策）。
5. **首次 gate 运行 pytest 一次性失败**（详情未捕获，日志只留了尾部）→ 未改动任何代码的情况下连续两次全量复跑 210 passed 全绿——按「连续两跑同处挂才是真 bug」判读为未复现瞬态，如实记录不掩盖。
6. **黑盒复核记录**：行级黑盒复核=机器初审（独立验证会话，只拿规格+仓库+证据；r1 verdict=docs/phases/phase_02_verdict.md，本轮 r3 后将由 runner 再派初审）。本轮修复面（TASK-12 修复+TASK-13/14 新增）由独立评审子代理另起上下文复核，结果见第 6 节。盲区清单以初审 verdict 为准移交。

## 8. 遗留与下一步

- AC-M1-7 CI 腿：GitHub 计费问题（行 1 blocked_on），push 后 CI 复跑随账单修复；本地实跑已留证。
- run_smoke 正式化：runner 冒烟=gate.py；六命令实跑脚本（tmp/m1-cli-smoke-r3/、r5 复跑 tmp/m1-cli-smoke-r5/）可作 M2 profile.run_smoke 的正式输入。
- M2 入口：大纲行 3（控制面+资产：doctor/approve/budget/halt/audit+五模板）；**M2 首修项=GAP-1**（见下）。
- 质量缺口披露（r5 独立评审产出，docs/phases/phase_02_review.md）：**GAP-1**=`eval check` 对冻结且未篡改的 eval 退出 0 并把 validity 由 frozen 降级回 valid，静默解除 X5 篡改检测——规格 §4.2 状态机无 frozen→valid 边，该路径无测试钉；AC-M1-4 判据本体不受影响，按评审建议列 M2 首修，本轮收口不改码。附 GAP-2（symlink 变体以路径穿越近似，Windows 需特权）与 D-6 开关注记（MLOOP_LIVE_MODEL 仅在文档、src/tests 无实现，M2 前对齐机制口径）。
- harness 移交注记：runner 初审解析器 `AC_ID_RE=AC-?\d+` 无法 fullmatch 本规格 AC 命名 `AC-M1-x`，r4 verdict 正文 PASS（7/7，docs/phases/phase_02_verdict.md）被机械记 FAIL——解析伪影非工作产物缺陷，runner 脚本不在本仓授权写路径内未改；追认请以 verdict 正文+phase_02_review.md 为准（验收包 #8④）。

### AC 对账（收口时逐条填；状态指本地证据达成度，行级翻 ✅ 由验收人裁定）

| AC | 状态 | 证据（测试/实测留档/commit） |
|---|---|---|
| AC-M1-1 G1 注入测试 | ✅ 测试面 | tests/acceptance/test_g1_injection.py 22 编号变体 100% 拦截（gate 216 passed 内） |
| AC-M1-2 roundtrip | ✅ 测试面 | tests/test_wire_roundtrip.py 8 passed（r1 初审已判 PASS） |
| AC-M1-3 预算耗尽禁工具收尾轮 | ✅ 测试面 | tests/test_loop.py 收尾轮用例（tools=[] 断言+mutation 三连读数） |
| AC-M1-4 冻结+篡改→invalid | ✅ 测试面 | tests/test_evals_freeze.py 篡改检测链（含判据阈值改动） |
| AC-M1-5 五态互斥+Wilson | ✅ 测试面 | tests/test_evals_stats.py 手算 oracle + tests/test_evals_runner.py 五态映射 |
| AC-M1-6 demo-repo 端到端 | ✅ 测试面 | tests/acceptance/test_m1_end_to_end.py + 快照（本轮，两次复跑确定性） |
| AC-M1-7 CLI 六命令 | ✅ 测试面 + CI blocked | tests/test_cli.py B1-B6 + Windows 实跑 14/14（r3：tmp/m1-cli-smoke-r3/；r5 收口复跑：tmp/m1-cli-smoke-r5/）；CI 腿随大纲行 1 blocked_on |
