# 行 6 门 2 评审记录 — M5 收尾包（委托专家评审模式）

- 行：#6 M5 收尾包（AC-M5-1..5）；机器初审 run autopilot-20270102-131553 第 1 次 **PASS**（docs/phases/phase_06_verdict.md，提交 edea400）
- 日期：2027-01-02；模式：委托专家评审（授权原话留痕 auto-run.json `--note`，先例 rows 1-5）
- 区间：52bbef9（立项）..edea400；起始 HEAD 1a44e18 → edea400（执行轮 0 / 验证轮 1，交接件 docs/phases/autopilot-20270102-131553-handoff.md）

## 1. 主会话抽查

- verdict 全文读档：5/5 AC PASS 逐条 file:line 证据；验证轮独立复跑 gate 430 passed（681s）+ruff+mypy clean+双冒烟 17/17、24/24+judge 沙箱探针（PYTHONPATH/密钥形态键剥除实测）+浏览器截图目检（01/03 与清单读数一致）；红线扫描零命中；返工清单空。
- 交叉核对：r4 FAIL（唯一返工项=AC-M5-3 真机腿）→ 28761ca 清偿（清单「执行记录」八步全过+8 截图+读数 JSON 在库）→ 本轮 verdict 对清偿证据直接验收——返工链闭合。
- 范围漂移节读档：规格 52bbef9 后零改写；行 5 尾巴两提交（8661aa5/30a9055）verdict 已如实提请追认知悉（R-C ③ 复核：phase_05 文档零登记属实，知悉面成立）。

## 2. 追认前自验（主会话重跑）

- `gate_evidence.py verify --step gate --require`：GREEN and fresh（1.25h）。
- 双冒烟重跑：m3 17/17 exit 0 + m2 24/24 exit 0（tmp/m5-ratify-smoke-m3-r1.log + tmp/m5-ratify-smoke-m2-r1.log）；smoke 凭证原记录 19.4h 超窗（执行者 r3 时点），重跑后 record+verify GREEN fresh。
- 浏览器真机腿为本会话亲自执行（28761ca），八步读数截图自验不重复。

## 3. 独立只读专家评审（三报告，逐字附录）

### R-A 代码/数据安全（无阻断）

所有验证已完成。我的独立判断已与机器初步结论进行了比对（结论：PASS — 一致；我的 PROCESSOR_ 前缀残留面发现是它未提及的新增内容）。

**① 结论：无阻断（0 项阻断，1 项建议，其余维度已核无发现）**

**② 发现清单：**

1. **[建议] src/mloop/evals/runner.py:44** — `_SANDBOX_ENV_KEEP_PREFIX=("PROCESSOR_",)` 是白名单中唯一通配族，未收敛为已知五键枚举。已探针证实：`judge_sandbox_env({'PROCESSOR_TOKEN':'leaky'})` 会保留该键。失败场景：宿主会话若被第三方工具注入 PROCESSOR_ 前缀的敏感变量，将流入第三方 judge 子进程。现状 OS 定义的 5 个 PROCESSOR_* 均非敏感，故非阻断；建议改显式枚举。
2. **沙箱净化/快照（其余）已核，无发现** — 密钥形态/`MLOOP_*`/`PYTHONPATH` 均剥（探针 False），大小写变体方向为 fail-closed 过剥不泄漏（`Path` 混合拼写被剥但 judge 用绝对 `sys.executable` 启动，18 测试绿）；copytree 无路径穿越面，`shutil.Error`(OSError 子类)→EVALUATOR_ERROR 映射闭合（F-1 回归绿）；快照路径改用 `mkdtemp` 不再含 task_id，M2 slug 白名单 `^[a-z0-9-]{3,40}$`（model.py:185）未被行 6 触碰、仍闭合。
3. **init 注入面已核，无发现** — 自由文本仅 `artifact`，写入 `#` 注释行（cli.py:220）；wizard 仅 `stdin.isatty()` 时激活（cli.py:236），脚本输入不可达；`input()` 单行构造致换行注入不可达；budget 经 `_parse_budget` 整数化后对模板唯一字面量替换（count=1/1 探针），utf-8 落盘非 ASCII 无害；EOF/Ctrl+C 在 mkdir 前（cli.py:239-245）确零半成品。
4. **dashboard/mcp 双门已核，无发现** — dashboard.py 行区间零 diff（GET-only/POST 族三态路由未动）；mcp.py diff 仅版本元组+注释，集合只在 mcp.py:142 做成员判定回显，无行为分支，集外仍回 latest，加 2025-03-26 无语义风险。
5. **密钥/杂物已核，无发现** — 区间新增行严格 regex（KEY/TOKEN/SECRET=值形态）零命中，松散命中均为预算"token 数"中文文档；树上无 pyc/coverage/`__pycache__`/OS junk；tmp/ 追踪 493→540 为既有证据惯例，新增 8 张 PNG 为浏览器清单证据，.gitignore 已补排运行时 ws/，无 git add -A 杂物痕迹。

**③ 收尾：**
已验证: git diff/log/ls-tree 三向核对区间 52bbef9..edea400 + 只读探针（judge_sandbox_env 大小写/前缀/PYTHONPATH 行为、模板字面量唯一性）+ 针对性 pytest（test_judge_sandbox.py+test_init_wizard.py=18 passed，`-p no:cacheprovider`+PYTHONDONTWRITEBYTECODE=1 零仓库写入）。
未验证: 未复跑全量 gate.py 430 与双冒烟（采信 verdict 读数，与我方单测探针不矛盾）；未做真机浏览器腿与 OS 级 `PROCESSOR_*` 变体环境实测。

### R-B 规格/测试（无阻断）

后台四文件实跑完成：**57 passed**，与 verdict 声称一致。评审全部维度闭环，出具最终报告。

**① 结论**：verdict PASS 独立成立——AC-M5-1..5 对照规格原文无静默缩窄，测试钉规格字面，变异/证据/对账四方核验全实。

**② 发现清单**（无阻断/应修；已核无发现维度：AC 逐条符合性、测试质量、变异证据、一致性对账）

- [建议] docs/tasks/M5-final-package-tasks.md:37(B5) + tests/test_judge_sandbox.py:49-55：规格「测试断言 judge **看到的** env 无敏感键」在真实 spawn 链上仅由 PYTHONDONTWRITEBYTECODE 探针钉住（tests/test_evals_runner.py:71），敏感键剥离断言为函数级——已披露为 F-4 形态偏差非静默；调用点若回退 env=None 且宿主无该变量则漏网，补一条伪 judge 打印 environ 的断言即闭。同条 B5「mtime/内容不变」实断言仅内容（:78），语义被 junk 文件缺席+字节等值覆盖。
- [建议] tmp/：t2/t3/t4 变异脚本未归档（仅存 t1/t6 脚本 tmp/m5_t6_mutation_t1.py、tmp/m5_t6_mutation_snapmap.py），15 件日志齐全，但验收包 #8⑤ 可选复现指引恰只覆盖有脚本的两件。
- [建议] docs/plan/ROADMAP.md:14：行 6 备注仍写真机腿「归交互会话」待办形态，未反映 28761ca 已清偿（verdict 盲区已自曝，追认时随行更新）。

无发现维度证据：规格自 52bbef9 零 diff（git diff 实测空）；T1 B1-B5/T2 B1-B5/T3 B1-B3/T4 B1-B4/T5 B1-B2 逐条有测试或文档证据（B1③ 四问序列由答案队列对齐隐式钉死，少问一问自定义预算腿即红）；四文件断言钉字面（lang=zh/恰 1 内联 script/零外链/fetch 白名单恰 3/三版本元组/budget 消费键 load_run_defaults 读回），dashboard 双源（模块常量+GET / 逐字节）防漂移，无空/恒真断言；变异 15 件绿/红/绿全齐，红失败数恰 7/2/2/1/1，失败测试恰为被变异目标（t1 全落 test_init_wizard、t2 双净化断言、t3 双结构契约、t4 m5_4 回显、t6 F-1 回归）；ROADMAP 行 6/README M5 行/notes §9 数字互洽（5/5、430×2、17/17+24/24、SHA b5d0c44、⏳）；#8 引用 16 条证据路径全部存在，skipif 恰 tests/test_safety.py:60/:74，gate.json record exit 0（2027-01-02T12:31:54）。

**③**
已验证： 规格/任务包原文逐条对照、四测试文件读档+实跑 57 passed（init+sandbox 18 同步、dashboard+mcp 后台）、变异 15 件读档、16 条证据路径存在性、ROADMAP/README/notes/gate.json 对账、spec 52bbef9 零 diff、28761ca 真机腿入库
未验证： ego-browser 真机腿现场复跑（只读核读档/截图/console JSON）、gate 430 全量自跑（采信 verdict 独立复跑+当前树四文件实跑）、门禁双跑「同轮同树」执行者 attest 事后不可复核

### R-C PRD/红线/运维（不阻断）

核查完毕，出具评审结论。

**① 结论**：行 6 五项交付与 D-18/规格 AC-M5-1..5 对齐，红线五维全净，PASS verdict 可采信；仅收尾工作树有未清残留与两处状态滞后，不阻断追认。

**② 发现清单**

1. **[应修]** 工作树未清（git status 实测）：`docs/phases/autopilot-20270102-131553-handoff.md` 未跟踪（此前 6 个 run 交接件均已入库=既定惯例）+ `.harness/gate-logs/smoke.json` 已改（追认冒烟刷新 ts）+ `tmp/m5-ratify-smoke-{m2,m3}-r1.log` 未跟踪。内容抽读无敏感形态；push/发 v0.2.0 前须按惯例收编。
2. **[建议]** README.md:9/:32 仍写 "machine review + ratification pending"，而 edea400 已入库 PASS verdict（docs/phases/phase_06_verdict.md:3）——机器初审状态滞后；ROADMAP 行 6 备注同族滞后 verdict 已自曝，追认回写时一并更新。
3. **[知悉]** 行 5 尾巴两提交（8661aa5 goals/loop 修复+2 测试、30a9055 release v0.1.0）在 phase_05 笔记/交接**零登记**（grep docs/ 零命中），出处仅 phase_06_verdict.md:27-28 范围漂移节——verdict 披露属实，追认知悉面成立。
4. **[知悉]** verdict 单槽覆写：28761ca 先入库 FAIL 版（run 110022），edea400 覆写 PASS 版；phase_04/05 同型先例（ec990dc→0501faf、59a9890→3ed52d8），FAIL 版存 git 历史与 .harness/autopilot 归档，非缺陷。

**已核无发现**：密钥形态（区间新增行仅 fixture 假值 "sk-secret" 与政策散文）；D-6（cli.py:569 开关门零改动、test_llm_config 未触碰、judge env 剥 MLOOP_* 仅及判据子进程不弱化主门）；零依赖（pyproject 不在区间 diff，dependencies=[] 完好，AC-G-1 哨兵在 430 门禁）；删除面（--diff-filter=D 零条目）；add -A（十提交逐一对账零杂物）；PRD 符合（四问 cli.py:178-218 与 PRD:426 逐项对齐、Q-05 默认 8/200000 落地；容器措辞守 Q-06：judge-adopt-policy.md:58、av-isolation-assessment.md:41）。CHANGELOG 0.1.0 四条 Unverified 对应：看板浏览器断言=已清偿、judge 沙箱=子集清偿（网络隔离留边界）、AV 单发=评估落盘未根治、真实模型单端点=未动仍成立——供 v0.2.0 盘点。版本三体一致（pyproject=src/mloop/__init__.py:7=tag v0.1.0→30a9055）；验收包 #8 全部指针实存无悬空（任务包/笔记/清单执行记录/AV 文档/tmp 证据件均在库）。

**③**
已验证： 红线五维、PRD 四问与 Q-06 边界、CHANGELOG Unverified 清偿对应、版本三体、验收包指针互认、工作树现状、行 5 尾巴提交登记面。
未验证： 门禁 430×2/冒烟/变异读数未独立复跑（采信 verdict 与入库日志档）；追认冒烟双绿未逐行复核。

## 4. 主会话逐条复核与处置

| 来源 | 项 | 复核 | 处置 |
|---|---|---|---|
| R-C-1 | 应修：工作树未清（handoff 未跟踪+smoke.json 改+2 冒烟日志未跟踪） | `git status --short` 亲自复现，恰 4 件 | **本提交收编**（handoff+冒烟日志+smoke.json 凭证随本记录入库），push 前树净 |
| R-C-2 | 建议：README:9/:32 机器初审状态滞后 | 读文件证实 | **本提交随行更新**（Status 行与 M5 里程碑行改「machine PASS + gate-2 delegated review passed（本记录）」）；ROADMAP 行 6 备注同批 |
| R-B-3 | 建议：ROADMAP 行 6 备注真机腿待办形态 | 读文件证实 | **本提交随行更新**（改为已清偿 28761ca） |
| R-A-1 | 建议：judge 沙箱 `PROCESSOR_` 前缀通配收敛显式五键 | R-A 探针自证成立；OS 现五键均非敏感，非阻断 | 登记 docs/specs/mloop-log.md（代码改动，不改判当前树 verdict） |
| R-B-1 | 建议：B5 spawn 链 env 断言补伪 judge 打印 environ 一条 | R-B 实读证实（F-4 已披露形态） | 登记 mloop-log.md |
| R-B-2 | 建议：t2/t3/t4 变异脚本未归档 | 读 tmp/ 证实（日志 15 件齐，脚本 2/5） | 登记 mloop-log.md |
| R-C-3/4 | 知悉：行 5 尾巴零登记、verdict 单槽覆写 | 属实，均有先例/披露 | 追认知悉，不处置 |

**阻断项：0。** 三专家独立结论与 verdict PASS 一致；R-A 交叉验证新发现 1 项（PROCESSOR_ 残留面）为建议级。verdict PASS 可采信。

## 5. 结论

行 6 门 2（委托专家评审）通过：自验重跑双绿 + 三专家零阻断 + 应修项当场收编。可追认：`ratify --rows 6 --via "委托专家评审:docs/phases/phase_06_gate_review.md"`。
