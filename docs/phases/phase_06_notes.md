# 阶段笔记：M5 收尾包（phase_06）

> 规格锚点：docs/specs/mloop.md §7 里程碑 M5（AC-M5-1..5）+ D-18；口径以该规格「变更记录」表为准。
> 任务包：docs/tasks/M5-final-package-tasks.md（TASK-1..6，每 TASK 一提交）。
> 自动模式（run autopilot-20270102-110022）：行收口只写 ⏳ 不翻 ✅；AC-M5-3 ego-browser 真机腿归交互会话。

## 1. 目标与范围

本阶段=五个明示不做/待人裁项转正闭环（D-18）：①init 四问引导（AC-M5-1，F-15 清偿）②judge 沙箱可行子集（AC-M5-2，adopt-policy「后续里程碑」转正）③看板 HTML 结构断言+浏览器验证清单（AC-M5-3，AC-M3 盲区收窄）④mcp 支持集补 2025-03-26+演进判据（AC-M5-4，AC-M4-14 演进）⑤AV 环境隔离评估文档（AC-M5-5，台账升级判据第 3 版点名的处置前置）。
不做：judge 网络隔离（stdlib 无进程级网络隔离，如实标注进 adopt-policy）；AC-M5-3 真机腿（归交互会话）；行翻 ✅（⏳ 收口待人追认）。

## 2. 设计决策

1. **init 四问落盘形态**（TASK-1）：答案写入 .mloop/mloop.toml 注释头（改进什么=artifact 绑定/怎么算变好=信号类型/跑在哪=本地命令声明行）+ [budget] rounds/tokens 实际消费键——注释给人读、键给 load_run_defaults 读，与 M4 三层覆盖（CLI>toml>默认）兼容不破。
2. **wizard 门与取消语义**（TASK-1）：门=`not --yes and sys.stdin.isatty()`（cli.py:236）——非 TTY/脚本/CI 零变化（字节不变模板）；EOF/Ctrl+C 在**动笔前**取消（mkdir 之前）→UsageError exit 2 零半成品骨架（B4 选型写明：不做「用默认完成」）。
3. **judge 沙箱可行子集**（TASK-2）：env 白名单净化（系统必需键+PROCESSOR_* 前缀放行；密钥形态 *KEY*/*TOKEN*/*SECRET*/*CREDENTIALS* 与 MLOOP_* 全剥）+每任务工作区快照（copytree 忽略 __pycache__，judge argv 指向副本，写不落原工作区）+PYTHONDONTWRITEBYTECODE=1（rw6 降扰动件并入）；清理有界重试（6 次/0.5s）耗尽遗留临时目录不炸已算评分；**网络隔离 stdlib 不可行**（无进程级网络命名空间，需宿主防火墙或容器）→adopt-policy「已知边界」节如实登记，列后续里程碑。
4. **看板结构契约双源钉死**（TASK-3）：断言源=PAGE_HTML 静态常量+GET / 实serve 逐字节一致两条腿——防「改模板忘改断言」的服务漂移；JS 模板串里的第 3 个 `<table>` 如实豁免静态计数（零外部依赖纪律=零外链 src/href 照断）。
5. **mcp 版本集演进判据注释化**（TASK-4）：入库两条件（宿主生态已采用+行为增量对本仓三只读工具非 breaking）写进 mcp.py 常量注释——下个版本到来时判据在场，不再临场评估；集外版本仍回最新支持版（AC-M4-14 行为不回退）。
6. **AV 隔离评估=照单执行文档**（TASK-5）：把台账升级判据第 3 版点名的「临场评估」前置成静态文档——现排障层盘点（§1 三层）+隔离选项 A/B/C/D 评估（§2，A 专用 TEMP 重定向+排除前移=首选，C 容器=Q-06 边界不推翻）+复发执行序（§3 六步，触发判据原文引用）；复发时按单走不再每轮重新论证。

## 3. 接口变更

- **mcp initialize**：协议版本协商集 ("2024-11-05","2025-06-18") → ("2024-11-05","2025-03-26","2025-06-18")（mcp.py `_SUPPORTED_PROTOCOL_VERSIONS`）；集外行为不变（回 2025-06-18）。api_contract.md 无表变更（协商语义既有行）。
- **init 命令**：TTY 形态新增四问交互面；非 TTY/`--yes` 形态字节不变（既有 init 测试零回退）。无新增端点；看板 GET-only 面与 /api/ 白名单不变。

## 4. 数据结构与存储

无新落盘格式。init 产出 .mloop/mloop.toml（既有模板+四问答案：注释头+[budget] 键）；judge 快照=每任务临时目录（%TEMP% 流转，任务级有界清理，不落仓）。docs/verification/ 新目录（AV 评估文档单文件）。

## 5. 关键实现

- src/mloop/cli.py:236（wizard 门）、`_ask_four_questions`（四问+重试环：信号类型/预算非法值重问）、`_render_init_toml`（答案→模板字面量替换，budget 值对模板精确行替换）
- src/mloop/evals/runner.py：`judge_sandbox_env()`（白名单净化+PYTHONDONTWRITEBYTECODE=1）、每任务快照 copytree+argv 重指、`_rmtree_snapshot` 有界清理
- src/mloop/mcp.py:60-66：`_SUPPORTED_PROTOCOL_VERSIONS` 三版本+演进判据注释
- tests/test_dashboard.py：`_assert_page_structure_contract` 双源结构契约（lang=zh/#goals/#ledger-view/#approvals/恰 1 内联 script/零外链/恰 1 内联 style/恰 2 静态表格/fetch 白名单恰 3 jget）
- docs/phases/phase_06_browser-checklist.md：ego-browser 八步真机清单（URL 序/每步预期读数/console 断言/截图归档位）

## 6. 测试策略

**分层**：结构断言（dashboard 双源契约）+行为单测（wizard 两形态/沙箱净化·快照·超时/mcp 协商）+协议冒烟（m3_smoke 17 断言真打 7737+stdio 握手，m2_smoke 24 断言命令面）。oracle=手算（预算重试环三失败形态 abc/"12,"/"0"；env 白名单逐键；版本回显逐值）+结构枚举（零外链/内联计数恰值）。

**门禁读数链**（每 TASK 一读数）：T1 418 passed（tmp/m5-t1-gate-run1.log）→T2 425（tmp/m5-t2-gate-run1.log）→T3 427（tmp/m5-t3-gate-run1.log）→T4 428（tmp/m5-t4-gate-r2-run1.log，611s 慢环境；r1 截断日志如实留档 tmp/m5-t4-gate-run1.log）→**T6 收口双门禁同轮同树 GATE-X2 达成：430 passed ×2**（run1 tmp/m5-t6-gate-run1.log=594s、run2 tmp/m5-t6-gate-r3-run2.log=587s，均+【ruff】【mypy】全绿+exit 0；两跑之间被跟踪文件零改动=同树）——评审修复后的树上重跑；过程截断件如实留档×2：修复前旧树首轮 gate run1 被叫停（tmp/m5-t6-gate-run1-killed-partial.log，M4 先例）、修复后树 run2 首跑被 r2 会话超时杀于 pytest ~66%（tmp/m5-t6-gate-run2.log），截断不覆盖、换名复跑。凭证协议：每轮跑完 `gate_evidence.py record --step gate`（gate.py 不自写 gate.json，r1 各 TASK 均手动落；T6 收口轮 record 后 verify --require GREEN fresh exit 0）。

**冒烟**：m3_smoke 17/17 exit 0（T4 腿 tmp/m5-t4-m3smoke-r2-run1.log 含 initialize 版本回显+三只读工具真数据；T6 收口腿 SMOKE-M3=tmp/m5-t6-smoke-m3-r3-run1.log）+m2_smoke 24/24 exit 0（T6 收口腿 SMOKE-M2=tmp/m5-t6-smoke-m2-r3-run1.log）。

**mutation 三连 ×5**（全部绿/红/绿、字节级读写=1f6c473 教训执行）：
| 变异 | 对象 | 读数 |
|---|---|---|
| t1-initdef | cli.py:236 wizard 门恒假→TTY 形态恰 7 红（含 EOF/Ctrl+C 取消腿） | tmp/mutation-m5-t1-initdef-* |
| t2-judgeenv | env 净化恒真→净化断言红 | tmp/mutation-m5-t2-judgeenv-*（c680ce4） |
| t3-pagestruct | 外链 script 注入→结构断言红 | tmp/mutation-m5-t3-pagestruct-*（44948e8） |
| t4-mcpver | 版本集回退→三版本回显红 | tmp/mutation-m5-t4-mcpver-*（367ae9e） |
| t6-snapmap | 快照失败映射 EVALUATOR_ERROR→RUNTIME_FAILURE→F-1 回归测试红 | tmp/mutation-m5-t6-snapmap-* |

**独立评审记录**（评审者=全新上下文子代理，未参与实现；2027-01-02）：
- 逐 TASK 判定：TASK-1..4 全部达标（B1..B5 逐条对）。
- 发现与处置：**F-1 已证实**（runner.py 快照 copytree 失败 OSError 无映射直达 main 崩溃——旧直读形态无此面）→**已修**：OSError→该任务 EVALUATOR_ERROR（与 judge 失败映射同语义）+回归测试 test_snapshot_copytree_failure_maps_to_evaluator_error+变异三连 t6-snapmap；**F-2 已证实**（_rmtree_snapshot 耗尽静默弃置=反模式#1 轻命中）→**已修**：stderr 一行留痕+回归测试 test_snapshot_cleanup_exhaustion_warns_on_stderr；**F-3 已证实**（执行者实证 PYTHONPATH 剥离：judge_sandbox_env({'PYTHONPATH':…}) 不含该键）→**已文档化**：adopt-policy「已知边界」补 PYTHONPATH 条目；**F-4 已证实（形态偏差非缺陷）**：B5「伪 judge 打印 os.environ」实形为函数级断言（test_env_from_real_environ…），spawn 点 runner.py:150 原样传 env 语义等价——如实记录不返工；**F-5 观察**（本笔记 §5 函数名笔误）→已修正。
- 反模式清单对照：8 条逐条——#2/#3/#4/#5/#6/#8 零命中；#1 轻命中（F-2，已修）；#7 弱观察（cli.py 续承载 wizard 系=任务包 D 节明许）。
- 测试纪律抽查：3 处关键断言手算复核全有效；失败形态覆盖在；评审者实跑 32 passed。
- `已验证:` diff 52bbef9..评审时点 全量对照 B1..B5；三测试文件亲跑 32 passed；F-1 崩溃路径逐层走通（copytree→checks.py:117→cli.py:336→main 异常表无 OSError）；flaky-ledger 互链与 tmp/m5-t4-* 回读。
- `未验证:` ego-browser 真机腿（归交互会话）；m3_smoke 17/17 全跑（评审者单文件腿只跑三测试文件）；锁场景真复现（仅路径级证实）。
- F-1/F-2 修复后处置：修复+测试+变异完成→全量双门禁在修复树上重跑（读数链末段），评审位闭环。

## 7. 踩坑记录

1. **Python text 模式 write_text 在 autocrlf=false+LF 仓文件上翻转整文件 EOL**（r1 轮 T2 变异脚本踩中，runner.py 随 c680ce4 入库 CRLF 内容零差，1f6c473 还原 LF）：根因=Windows 默认 newline 翻译；解法=临时变异一律 open 'rb'/'wb' 字节级读写（本轮 4 个变异脚本全部照做，还原 sha256 哈希核等价）。**回写判定：跨项目工具链坑，进 dev-known-pitfalls toolchain（收口时落地）**。
2. **会话边界杀长门禁进程**（r1 轮 T4 gate 被截断在 pytest ~24%）：截断日志如实留档不覆盖；续做轮以新文件名复跑（tmp/m5-t4-gate-r2-run1.log）；本轮长门禁直接后台跑规避。过程教训留笔记（autopilot 会话形态一次性，不回写 skill）。
3. **gate.py 不自写 gate.json 凭证**：凭证=dev-loop 协议 `gate_evidence.py record --step gate` 手动落（r1 各 TASK 与本轮均照做；忘落=验收包 #3 凭证 verify 缺口）。
4. **沙箱快照的隐藏崩溃面**（评审 F-1 实证）：给受保护对象引入副本步骤时，「复制失败」成为新的顶层失败面——失败语义必须映射回被保护流程的既有错误通道（EVALUATOR_ERROR），不能沿调用栈裸抛。
5. T3 首跑 2 失败=静态表格计数把 JS 模板串第 3 个 `<table>` 计入——如实修正断言口径再绿（r1 轮，44948e8 留档）。

**静态收口门两读数（T6）**：
- **纪律门** exit 1=2× R1 skipif（tests/test_safety.py:60/:74）——**存量披露非 M5 引入**：M4 TASK-3 落地（1193715，skip 理由内嵌 D-13 决策引用=D-13 人已裁定 2027-01-01「Windows 单平台为验收基准」，跨平台回归设计需要 ubuntu CI 腿跳过 Windows 专属语义断言）；符合纪律门「带工单号留痕后由人裁定」的留痕形态，M5 零新增违规（tmp/discipline-gate-m5-t6-r2.log）；处置=显式声明缓办+验收包 #8⑦ 留人追认。
- **架构文档漂移门** exit 1=1 项「backend/app/services 不存在」（library 形态误配，与 rw3/rw5/rw6/phase_04 r1/r2 同族同读数，tmp/doc-drift-m5-t6-r2.log）；端点双漂移零命中、AI 面/册子 skipped（非 AI 化仓）；处置=延续前例显式声明缓办（根修=profile 配 drift.svc_dir，属画像面改动另行立项，不在本行范围）。

**黑盒复核记录**：执行者侧按 AC 可见行为逐条核（§9 对账表=载体；三版本回显/init 两形态字节面/快照写落点/17+24 冒烟断言均实测绿）。自动模式下机器初审（独立验证会话黑盒）在收口后承接，verdict 落 docs/phases/phase_06_verdict.md；盲区移交（§8 前两条）留追认时人裁。

## 8. 遗留与下一步

1. **AC-M5-3 ego-browser 真机腿归交互会话**：清单已备（docs/phases/phase_06_browser-checklist.md 八步序）——交互会话 run 后照单执行+截图归档，非本行执行者范围（任务包 B3 明文分工）。
2. **judge 网络隔离 stdlib 不可行**：adopt-policy「已知边界」如实登记（需宿主防火墙/Job Object/容器），列后续里程碑设计输入；接入评审「网络面」仍为硬门。
3. **AV 隔离选项 A（专用 TEMP 重定向+排除前移）**：运维面需人授权——台账升级判据第 3 版再触发时按 docs/verification/av-isolation-assessment.md §3 执行序走（照单不临场）。
4. **README 里程碑表回填**：M3 行状态停在「⏳ machine review」、M4 缺行——本轮收口随 ROADMAP 回写一并修正（事实回填，非口径变更）。
5. M0-M5 全部 16 个里程碑行实现完毕；行 6 ⏳ 待人追认翻 ✅；MLOOP 后续按 ROADMAP/规格变更记录推进。

## 9. AC-M5 对账表

| AC | 状态（执行者侧） | 证据（测试/实测留档/commit） |
|---|---|---|
| AC-M5-1 init 四问引导 | ✅ | tests/test_init_wizard.py 9 条（TTY 全默认/自定义落盘消费读回/非 TTY 字节不变/--yes 跳问/信号·预算重试环/EOF·Ctrl+C 零半成品）；676724a；变异 t1-initdef 三连；门禁 418 链 |
| AC-M5-2 judge 沙箱可行子集 | ✅ | tests/test_judge_sandbox.py 9 条（净化/前缀/真环境无密钥形态/写落快照原件不变/临时目录清理/超时不回退/契约不破+**F-1/F-2 修复回归 2 条**）；c680ce4+评审修复（本提交）；变异 t2-judgeenv+t6-snapmap 三连；adopt-policy 两节+PYTHONPATH 边界 |
| AC-M5-3 看板结构断言+浏览器清单 | ✅（执行者侧；真机腿⏳归交互会话） | tests/test_dashboard.py 双源契约 2 条（模块源+served 逐字节）；44948e8；phase_06_browser-checklist.md 八步序；变异 t3-pagestruct 三连；真机腿=交互会话 run 后照清单执行（§8.1） |
| AC-M5-4 mcp 版本集演进 | ✅ | tests/test_mcp.py 三版本逐一回显+集外回最新不回退；367ae9e；mcp.py:60-66 演进判据注释；变异 t4-mcpver 三连；m3_smoke 17/17 含握手腿 |
| AC-M5-5 AV 隔离评估文档 | ✅ | docs/verification/av-isolation-assessment.md（盘点/选项 A-D/执行序/互链四节）；f5ba9c0；台账第 5 行双向互链 |
