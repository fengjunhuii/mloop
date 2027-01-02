全部验证完成，出具 verdict。

# 第 6 行 机器验收初审(run autopilot-20270102-131553,第 1 次)

结论： PASS

AC 总数： 5

初审人独立复跑：当前树(HEAD=1a44e18,行收口 b5d0c44+3 个收口后文档/杂项提交)自跑 `python scripts/gate.py` = **430 passed**(681.12s)+ruff All checks passed+mypy 40 文件 clean+gate PASSED exit 0(输出在克隆外任务目录，与执行者声称 430×2 tmp/m5-t6-gate-run1.log+r3-run2.log 一致)；四关键测试文件自跑 **57 passed**;探针 `judge_sandbox_env` 实证 PYTHONPATH/密钥形态键剥除；双冒烟独立复跑 m3 **17/17**+m2 **24/24** exit 0;收尾 `git status` 零条目(本轮验证零副作用)。首列用裸 AC-n(对应规格 AC-M5-1..5,D-14 防伪影口径)。

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | src/mloop/cli.py:236(wizard 门=非 --yes 且 isatty)+:166-214(四问依次/空回车即默认/信号·预算非法值重问环)+:216-228(答案落 toml 注释头+[budget] rounds/tokens 实际消费键)+:238-244(EOF/Ctrl+C 动笔前取消 exit 2 零半成品)；tests/test_init_wizard.py 9 条自跑全绿(全默认/自定义 12,300000 经 load_run_defaults 读回/非 TTY 字节不变+input 禁断哨兵/--yes 跳问/重试环/EOF·Ctrl+C 零半成品)；消费键=src/mloop/config.py:47-53 [budget] rounds/tokens=M4 三层覆盖兼容；m3 冒烟头部 wizard: asked:false 实证非 TTY 静默形态(独立复跑)；变异三连 tmp/mutation-m5-t1-initdef-*(baseline 9 passed→red 恰 7 failed→restored 9 passed,读档核验) | 四问落盘=注释给人读+实际消费键给三层覆盖；scripts 四处 init→init --yes 为必要派生(机械) |
| AC-2 | PASS | src/mloop/evals/runner.py:33-61(judge_sandbox_env 白名单 15 键+PROCESSOR_ 前缀+强制 PYTHONDONTWRITEBYTECODE=1)+:63-80(_rmtree_snapshot 有界重试 6×0.5s 耗尽 stderr 留痕=F-2)+:141-193(每任务 mkdtemp 快照 copytree 忽略 __pycache__/judge argv 指向副本/copytree OSError→该任务 EVALUATOR_ERROR=F-1/超时→RUNTIME_FAILURE 不回退)；tests/test_judge_sandbox.py 9 条自跑全绿(真环境无密钥形态/伪 judge 写落快照原件不变/F-1·F-2 回归 2 条)；本初审探针:PYTHONPATH→False、{'API_KEY','MLOOP_LIVE_MODEL'} 剥除后恰 ['PATH','PYTHONDONTWRITEBYTECODE'];docs/judge-adopt-policy.md「现状已实现」+「已知边界」(网络隔离 stdlib 不可行/PYTHONPATH/快照形态/资源门)两节在库；变异三连 t2-judgeenv(红档 2 failed)+t6-snapmap(红档 1 failed)读档核验 | 「输出写独立目录」=写落快照临时目录随清理丢弃，stdout 评分契约不破；测试恰为规格字面(env 无敏感键+写指向副本) |
| AC-3 | PASS | pytest 层：tests/test_dashboard.py:448-483 双源结构契约 2 条自跑绿(lang=zh/#goals/#ledger-view/#approvals/恰 1 内联 script/零外链 src+href/恰 1 style/恰 2 静态表格/fetch 白名单恰 3 jget/fetch() 仅存 jget;PAGE_HTML 源与 GET / served 逐字节一致)；真机腿：docs/phases/phase_06_browser-checklist.md「执行记录(r1,2027-01-02)」八步全过；tmp/m5-browser-r1/ 八截图+readings.json+network-console-r3.json 已入库(git 跟踪)；本初审目检 01-home.png(h1 MLoop Board+read-only·loopback badge+八列头+running badge+queue empty)与 03-ledger.png(tr.sel 高亮+SVG 折线恰 1+ledger 4 列 9 行)与清单读数一致；md5 模式(01=02=08、03=04、03≠01)与「无交互步像素不变/点击改变渲染/刷新复位」叙事自洽；console 无错误=readings.json step7(cdpEvents 35/collectorErrors [])+network-console-r3.json(consoleEvents []/exceptions []/请求恰 3 白名单端点)；round2.mjs 真浏览器自动化脚本入库(page.evaluate 断言+waitForSelector+click+CDP);零写路径复核 mtime 前后一致在执行记录 | 真机腿由交互会话执行(28761ca,b5d0c44 后入库)=D-18 分工的返工项清偿，证据在库可核；05/06 截图为终端形态 JSON 捕获、07 为标注读数快照——内容一致、形态偏差见盲区 |
| AC-4 | PASS | src/mloop/mcp.py:60-67(_SUPPORTED_PROTOCOL_VERSIONS 三版本 2024-11-05/2025-03-26/2025-06-18+演进判据注释=宿主生态已采用+行为增量对三只读工具非 breaking)+:146(集内回显/集外回 _PROTOCOL_VERSION_LATEST=2025-06-18);tests/test_mcp.py::test_ac_m5_4_three_supported_versions_each_echoed+AC-M4-14 伪版本/怪 id 测试自跑全绿(不回退)；m3 冒烟「mcp: initialize echoes protocol version」腿 OK(tmp/m5-t4-m3smoke-r2-run1.log:139/:158+本初审独立复跑 17/17);变异三连 t4-mcpver(红档 1 failed)读档核验 | 集外回最新与怪 id 拒绝等 AC-M4-14 语义零回退 |
| AC-5 | PASS | docs/verification/av-isolation-assessment.md 四节全在：§1 现排障层盘点三层(file:line 抽查属实=storage.py:139-146 指数退避+checks.py:40 robust_rmtree+卫生四件+排除件「根除」被证伪记录)；§2 隔离选项 A/B/C/D(A 专用 TEMP 重定向=首选可回滚，C 容器=Q-06 边界不推翻列 V2);§3 复发执行序六步(触发判据原文引用+每步授权面)；§4 互链登记；.harness/flaky-ledger.md 第 5 行处置栏指向本文件 §3(双向互链实读确认) | 「临场评估」前置成「照单执行」达成，指针可复核 |

随行全局项：AC-G-1 零依赖哨兵在 430 门禁内(pyproject dependencies=[] 零实质 diff);AC-G-2/3 由 m2 冒烟 24/24 独立复跑覆盖(--json 同源+二次确认拒绝路径)；区间 src 改动不动审计面。均 PASS。

## 范围漂移

- 规格零改写：52bbef9(M5 立项)后 docs/specs/mloop.md zero diff(实测)；立项本身 +9 行=M5 切片(AC-M5-1..5)+D-18,系用户 2027-01-02 指令授权的立项新增，非行中改写。无新增依赖；CI workflow 零改动。
- 行 6 提交链 676724a..b5d0c44 与任务包 TASK-1..6 一一对应(含 1f6c473 EOL 自纠)；收口后三提交=8a30c88(ROADMAP/README 事实回填，M3 ⏳→✅/补 M4/M5 行，均为已追认判定的搬运)、28761ca(AC-M5-3 真机腿执行记录入库)、1a44e18(.gitignore tmp/m5-browser-leg/ws/)——均为文档/证据面，无规格外功能。
- 区间起点(59a9890)到立项(52bbef9)之间有两个行 5 尾巴提交(非行 6 范围，提请追认时知悉)：①8661aa5「行5 承接清偿」=goals.py/loop.py 代码修复+2 测试(追认后代码修复，有测试钉且在 430 门禁内，phase_05_notes 无对应移交条目)；②30a9055 release v0.1.0(CHANGELOG+版本三体)。无规格外新功能、无新依赖、无 AC 改写。
- EOL 观察：30a9055 把 pyproject.toml 整文件 LF→CRLF、8661aa5 把 test_lease_race.py 大部分 LF→CRLF(内容零差翻转)；行 6 自身翻转(c680ce4 runner.py)已由 1f6c473 自纠登记。不影响门禁/树干净，非红线，记录在案。
- 文档滞后观察：ROADMAP 行 6 备注仍写「AC-M5-3 真机腿归交互会话(#8④)」待办形态，未反映 28761ca 已清偿(清单执行记录已在库)——提请追认回写时随行更新，非缺陷。
- tmp/ 证据入库系既定留档实践；git ls-files 零 pyc/__pycache__/.coverage/OS 杂物；区间 `--diff-filter=D` 零删除条目。

## 返工核对

- 不适用(返工依据=「无」，本次为首次初审)。备注：树内存有上一轮初审 verdict(docs/phases/phase_06_verdict.md,run autopilot-20270102-110022 第 1 次，FAIL 唯一返工项=AC-M5-3 真机腿)，该返工项已由 28761ca 清偿，本轮已对清偿证据直接验收(见 AC-3,证据在库且目检/读档属实)。

## 盲区

- AC-M5-3 步 5/6 截图(05/06)为终端形态 JSON 捕获而非浏览器页面渲染(内容与 readings.json 及服务器实际响应一致；浏览器侧访问由 CDP network 面+readings.json 佐证)；步 7 截图为标注读数快照而非 DevTools 面板(执行记录已如实注记，ego lite 无 DevTools)。
- AC-M5-2「联网判据不被沙箱阻断」边界：入库判据均为离线伪 judge,该边界仅有政策声明+白名单测试，无联网判据实测——规格内明示已知边界，如实登记不改判。
- AC-M5-1 真实控制台腿：测试以 isatty 伪造+monkeypatch input(先例口径)；真终端四问体验无真机记录(规格未派真机腿，非 TTY 形态已有冒烟/脚本实证)。
- 变异检查未派给本初审：未自行执行变异(无需克隆外留档)；读档核验五三连 15 件全绿/红/绿且红档恰目标(t1 恰 7 红/t2 2 红/t3 2 红/t4 1 红/t6 1 红)。
- 执行者「收口双门禁同轮同树 430×2、两跑间被跟踪文件零改动」为执行者 attest,事后无法复核；本初审以当前 HEAD 树独立单跑 430 绿佐证。
- gate.json「fresh」读数依赖本机时钟(record ts=2027-01-02T12:31:54+0800)。
- 静态门×2 均为声明缓办存量：纪律门 exit 1=2×R1 skipif(tests/test_safety.py:60/:74,M4 存量、本区间零 diff、D-13 留痕，验收包 #8⑦ 留人追认)；doc-drift exit 1=library 形态误配(前例同族缓办)。非行 6 新增，不阻断。

## 红线扫描

- 无。密钥形态：区间新增行 regex 扫描仅命中政策散文与授权记录引用(D-6 纪律文本)，无字面密钥；冒烟/门禁日志/gate.json 无凭证形态；行 6 无真实模型调用(D-6 付费面零动作)。真实数据目录：测试全 tmp_path/monkeypatch 合成夹具，浏览器造数 build_ws.py=DEMO_REPO+FakeProvider 全合成，无真实 .mloop/ 被碰。fixture 真实文件：无。删除用户文件：区间零删除条目。git add -A 痕迹：无(零杂物入库)。收尾 `git status` 零条目=本轮验证零副作用。

## 返工清单

- 无
