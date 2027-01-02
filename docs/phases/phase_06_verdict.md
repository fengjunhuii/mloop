独立验证全部完成。汇总：我的门禁 430 passed+ruff+mypy 全绿、聚焦测试 57/57、双冒烟 17/17+24/24、变异五三连读档全为绿/红/绿、gate.json GREEN fresh——执行者声称读数全部独立复现。唯一缺口是 AC-M5-3 的 ego-browser 真机腿零证据(清单无执行记录节、截图目录不存在)，按 D-18 分工归交互会话。

# 第 6 行 机器验收初审(run autopilot-20270102-110022,第 1 次)

结论： FAIL

AC 总数： 5

## 逐条验收

初审人独立复跑证据:`python scripts/gate.py` 全绿 **430 passed**(595.41s)+ruff All checks passed+mypy 40 文件 clean+gate PASSED exit 0(日志克隆外 `../m06_verify_gate_run1.log`),与执行者声称 430×2(tmp/m5-t6-gate-run1.log 594.39s+tmp/m5-t6-gate-r3-run2.log 587.41s)精确一致;`.harness/gate-logs/gate.json` 凭证 verify --step gate=GREEN and fresh(0.33h)exit 0;四关键测试文件自跑 57 passed(../m06_verify_focus_tests_run1.log);冒烟独立复跑 m3 **17/17**+m2 **24/24** exit 0;收尾 `git status` 全仓干净(零副作用)。首列用裸 AC-n(对应规格 AC-M5-1..5,D-14 防伪影口径)。

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | src/mloop/cli.py:236(wizard 门=非 --yes 且 isatty)+:183-214(四问依次/空回车即默认/信号·预算非法值重问环)+:217-228(答案落 toml 注释头+[budget] rounds/tokens,与 src/mloop/config.py:47-53 load_run_defaults 消费键一致)+:238-244(EOF/Ctrl+C 动笔前取消 exit 2 零半成品)；tests/test_init_wizard.py 9 条本初审自跑全绿(TTY 全默认/自定义 12,300000 经 load_run_defaults 读回/非 TTY 字节不变+input 禁断哨兵/--yes 跳问/重试环/EOF·Ctrl+C 零半成品)；变异三连 tmp/mutation-m5-t1-initdef-*(baseline 9 passed→red 恰 7 failed→restored 9 passed,读档核验) | 四问落盘=注释给人读+实际消费键给 M4 三层覆盖，任务包 B1 兼容判据成立 |
| AC-2 | PASS | src/mloop/evals/runner.py:44-61(judge_sandbox_env 白名单 15 键+PROCESSOR_* 前缀+强制 PYTHONDONTWRITEBYTECODE=1)+:152-193(每任务 mkdtemp 快照 copytree 忽略 __pycache__/judge argv 指向副本/copytree OSError→该任务 EVALUATOR_ERROR=F-1 修复)+:64-80(_rmtree_snapshot 有界重试 6×0.5s 耗尽 stderr 留痕=F-2 修复);tests/test_judge_sandbox.py 9 条自跑全绿(真环境无密钥形态/伪 judge 写文件落快照原件不变/F-1·F-2 回归 2 条);docs/judge-adopt-policy.md「现状已实现」+「已知边界」两节在库(网络隔离 stdlib 不可行+PYTHONPATH+快照形态+资源门，F-3 实证条目);变异三连 t2-judgeenv+t6-snapmap 读档绿/红/绿 | 「输出写独立目录」=judge 写落快照临时目录随清理丢弃，stdout 评分契约不破；测试恰为规格字面(env 无敏感键+写指向副本) |
| AC-3 | BLOCKED | 执行者侧已验证:tests/test_dashboard.py 双源结构契约 2 条自跑绿(lang=zh/#goals/#ledger-view/#approvals/恰 1 script/零外链 src+href/恰 1 style/恰 2 静态表格/fetch 白名单恰 3 jget;PAGE_HTML 源与 GET / 实 serve 逐字节一致)+docs/phases/phase_06_browser-checklist.md 八步清单在库；**真机腿零证据**：tmp/m5-browser-r1/ 不存在、清单无「执行记录」节——规格 §7 的「ego-browser 真机渲染+截图与读数归档(含 console 无错误断言)」无可核验产物 | 真机腿按 D-18 分工归交互会话(验收包 #8④),本环境无浏览器工具且清单明文「真机腿不可自动化执行」——执行者侧交付完整，AC 整体留真机腿 BLOCKED |
| AC-4 | PASS | src/mloop/mcp.py:60-67(_SUPPORTED_PROTOCOL_VERSIONS 三版本+演进判据注释=宿主生态已采用+三只读工具非 breaking)+:142(集内回显/集外回最新 2025-06-18);tests/test_mcp.py:59 三合法版本逐一回显+集合形态断言+:49 伪版本仍回最新(AC-M4-14 行为不回退)，自跑全绿；冒烟 m3 17/17 含 initialize 版本回显腿(本初审独立复跑);变异三连 t4-mcpver 读档绿/红/绿 | 集外回最新与怪 id 拒绝等 AC-M4-14 语义零回退 |
| AC-5 | PASS | docs/verification/av-isolation-assessment.md 四节全在:§1 三层盘点(file:line 抽查属实=storage.py:139-156 指数退避+checks.py:40 robust_rmtree+cli.py:348 附近 Store 收缩到写库瞬间)+§2 隔离选项 A-D(收益/代价/判定，A 首选可回滚，C 容器=Q-06 边界不推翻列 V2)+§3 复发执行序六步(触发判据原文引用+每步授权面)+§4 互链登记；.harness/flaky-ledger.md 第 5 行处置栏指向本文件 §3(双向互链实读确认) | 「临场评估」前置成「照单执行」的文档目标达成，指针可复核 |
| AC-G-1(随行) | PASS | pyproject dependencies=[] 区间零实质 diff(仅版本 0.0.1→0.1.0 与 EOL);本初审 430 门禁含零依赖哨兵(fresh subprocess 全子模块) | 每里程碑复跑口径 |
| AC-G-3(随行) | PASS | 区间 src 改动不含审计面(cli.py=wizard/runner.py=沙箱/mcp.py=版本/goals·loop.py=8661aa5 残例修复);m2 冒烟 24/24 含二次确认拒绝路径(独立复跑);AC-M5-1 的 --yes 跳问仅 init 自身,不动 freeze/goal delete 等既有二次确认 | 二次确认语义存量不回退 |

## 范围漂移

- 规格文本零改写:docs/specs/mloop.md 自 M5 立项提交 52bbef9 起 zero diff(本初审 git diff 实测)，AC-M5-1..5 原文未被改写；无新增依赖；CI workflow 零改动。
- M5 提交链(52bbef9..8a30c88)与任务包 TASK-1..6 一一对应：676724a(T1)/c680ce4(T2)/1f6c473(EOL 自纠)/44948e8(T3)/367ae9e(T4)/f5ba9c0(T5)/b5d0c44(T6 收口)+8a30c88(ROADMAP/README 回写，已提交)；scripts 四处 `init`→`init --yes` 为 TASK-1 派生必要改动(脚本化调用避开新 wizard 门)，无顺手扩范围。
- 区间内两个行 5 收尾提交(非行 6 任务包范围，提请人追认时知悉)：①8661aa5「行5 承接清偿」=AC-M4-7③ 同族残例修复(interrupt 中批全部剩余 tool_use 补配对信封，N≥3 首位中断形态)+心跳重试 catch 族扩至 StorageError/OSError,+2 测试——自称行 5 承接清偿但 phase_05_notes 无对应移交条目，属追认后代码修复，行为面有测试钉且在 430 门禁内；②30a9055 release v0.1.0=CHANGELOG 新增+版本三体(pyproject=__init__=tag v0.1.0)+README 里程碑表。两者无规格外新功能、无新依赖、无 AC 改写。
- EOL 卫生观察：30a9055 把 pyproject.toml 整文件 LF→CRLF、8661aa5 把 test_lease_race.py 大部分 LF→CRLF(内容零差的字节级换行翻转)；cli.py 混合 EOL 为行 6 之前存量。行 6 自身唯一翻转(c680ce4 runner.py)已被 1f6c473 自纠并登记教训；现有翻转不影响门禁/冒烟/树干净，非红线，仅记录。
- tmp/ 证据入库(门禁读数链/变异 15 件/冒烟/截断件×2)系既定留档实践，内容全为合成夹具产物；git ls-files 零 pyc/__pycache__/.coverage/OS 杂物，tmp 外零 log 入库。

## 返工核对

- 不适用(返工依据=「无」，本次为首次初审)。

## 盲区

- **AC-M5-3 真机腿**：本环境无浏览器工具，清单明文「真机腿不可自动化执行(无人值守轮不跑浏览器)」——结构断言只证静态 HTML 面，运行时渲染/交互/console 无错误/Network 面待交互会话照清单执行(见返工清单)。
- 变异检查未派给本初审：任务包 TASK-6 把变异派给执行者(≥2),实际做满 5 组；本初审读档核验五三连全部绿/红/绿且红档均恰目标测试(t1 恰 7 红/t2 2 红/t3 2 红/t4 1 红/t6 1 红)，未自行执行变异，无需 ../m06_verify_mutation-*.log 留档。
- gate.json「fresh」读数依赖本机时钟(verify 报 0.33h)。
- 笔记 §7 把 doc-drift 读数写作「单项」，实际 tmp/doc-drift-m5-t6-r2.log 为 2 行 error(backend/app/api+services 两目录)，与旧前例 tmp/doc-drift-151506-r1.log 同族同读数——计数措辞不精确，不影响判定(静态门缓办声明项，根修=profile 画像面另立，前例同族)。
- 纪律门 2×R1 skipif(tests/test_safety.py:60/:74)为 M4 存量(本区间该文件零 diff,理由内嵌 D-13 引用)，非行 6 引入；按验收包 #8⑦ 留人追认。
- AC-M5-2 的「联网判据不被沙箱阻断」边界：入库判据均为离线伪 judge,该边界仅有政策声明+白名单测试，无联网判据实测——规格内明示已知边界，如实登记不改判。
- AC-M5-1 真控制台腿：测试以 isatty 伪造+monkeypatch input 覆盖(先例口径)，真实终端四问体验无真机记录(规格未派真机腿，列观察)。

## 红线扫描

- 无。密钥形态：区间新增行 regex 扫描(api_key/token/secret/credential/sk-/Bearer)仅命中政策文本与变量名引用(白名单键名、D-6 纪律散文)，无字面密钥；gate.json/双冒烟日志无凭证形态；行 6 无真实模型调用(D-6 付费面零动作)。真实数据目录：测试全 tmp_path/monkeypatch 合成夹具，无真实 .mloop/ 被碰。fixture 真实文件：无(全部程序化构造)。删除用户文件:git diff --diff-filter=D 全区间零条目。git add -A 痕迹：无(新增文件=CHANGELOG+2 新测试文件+tmp 证据日志+docs,零 pyc/cache/OS 杂物)。收尾 `git status` 全仓干净=本初审零副作用。

## 返工清单

- 1. AC-M5-3 ego-browser 真机腿未执行(非代码返工，执行者不可自动闭合)。现象：规格 §7 AC-M5-3 的真机渲染腿零证据——docs/phases/phase_06_browser-checklist.md 无「执行记录」节、tmp/m5-browser-r1/ 截图目录不存在，「截图与读数归档(含 console 无错误断言)」不可核验。期望：交互会话按 D-18 分工照清单八步执行(/ 渲染+Goals/Ledger/Approval 读数+/healthz+/api/goals JSON+全程 console 无错误)，截图归档 tmp/m5-browser-r1/,清单追加「执行记录」节，验收包 #8④ 登记裁定。最小修复建议：由交互会话执行(blocked_on 人排期)；执行者侧交付物(结构断言双源+八步清单)已完整，代码零改动。
