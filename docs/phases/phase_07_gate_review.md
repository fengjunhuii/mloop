# 行 7 门 2 评审记录 — M6 信任补强包（委托专家评审模式）

- 行：#7 M6 信任补强包（AC-M6-1..5）；机器初审 run autopilot-20270102-174544 第 1 次 **PASS**（docs/phases/phase_07_verdict.md，提交 14280be）
- 日期：2027-01-02；模式：委托专家评审（授权原话留痕 auto-run.json `--note`，先例 rows 1-6）
- 区间：64e6042（立项）..54da078；执行链：r1 三连 40min 超时（T1-T5 完成，交接件已收编 63b1319）→ r2 续跑（executor-timeout 75min）T6 收口 a6c87d6+独立评审 F-1..F-11 修复；验证轮 1 次 780.9s 独立复跑 gate 469+冒烟双绿

## 1. 主会话抽查

- verdict 全文读档：5/5 AC PASS（黑盒探针+50 专项用例+全量门禁 469 独立复跑 594s+双冒烟）；红线扫描零命中；范围漂移零（区间 docs/specs/ 零 diff=禁改纪律守住）；返工清单空。
- F-1..F-11（执行者收口前独立评审修复）与盲区五条如实读档：F-10（spec pause_reason 枚举未同步）留 #8③、运行期模板损坏回退留 #8⑦ 人裁、469×1 未凑 ×2 留 #8④、symlink monkeypatch 口径、notes 计数微瑕。

## 2. 追认前自验（主会话重跑）

- `gate_evidence.py verify --step gate --require`：GREEN and fresh（0.48h，验证轮独立复跑档）。
- 双冒烟重跑：m3 17/17 + m2 24/24 exit 0（tmp/m6-ratify-smoke-m3-r1.log + tmp/m6-ratify-smoke-m2-r1.log）；smoke 凭证 record+verify GREEN fresh。

## 3. 独立只读专家评审（三报告，逐字附录）

### R-A 代码/数据安全（无阻断；1 应修 3 建议）

**① 结论：无阻断（0 阻断 / 1 应修 / 3 建议），同意 PASS，与 verdict 无冲突**

**② 发现清单**

1. **[应修]** 运行期模板重载失败静默降级 direction/termination — `src/mloop/cli.py:795-810`（`except TemplateError: template=None`）、`cli.py:678-691`、`projection.py:97-105`。M6 工作区模板使这条 M3 既有 catch 首次可达：goal new 已校验、运行中模板被删/打坏 → resume `_resume_state` 以默认 `direction="up"` 比对 down 指标，best 指针与 keep 判定反向，projection 同源翻转，零警告，违背「非法失败关闭不静默回退」。verdict 盲区（:32）已自曝但留 #8⑦ 人裁——我判应收紧为硬拒或把 direction/patience 落库（budget_rounds 已有先例 cli.py:464）。失败场景：direction=down 目标暂停期间用户编辑模板打坏 JSON，resume 后选错 best。
2. **[建议]** 深嵌套 JSON 无深度护栏，RecursionError 逃逸 main() 类型化兜底（cli.py:1457-1493）— `loop.py:110-122,316`（探针实测 deep_equal ~500 层即炸，而 provider `clients.py:143` 的 json.loads 2000 层仍可过）：同 id 重复+~500 层参数 → 裸栈 exit 1、todo 悬挂至租约 TTL；`assets/__init__.py:341-344` load_template 同类（仅捕 JSONDecodeError）。
3. **[建议]** 熔断闩锁被批内 waiting/interrupt 短路 — `loop.py:352-358,416-424` 在 raise（:427-432）前返回，已闩 FuseTrigger 丢失：三连同错后接 WaitingForUserInput 走 waiting 收尾，无 crash ledger/calibration 行。人为盯防仍在，安全面无损，属规格未定义交叉。
4. **[建议/口径]** Windows symlink 逃逸仅 monkeypatch 模拟（verdict:30 自曝）— `assets/__init__.py:259-268` 判定 `resolve().parent != base` 平台中立、含断链→not_file 失败关闭，逻辑正确，模拟口径可接受，留真机低风险观察。

**已核无发现**：AC-M6-1 深等值键序/嵌套不可绕过（keys 视图序无关、bool≠int、NaN 保守判冲突）；wire 1:1 在复用/冲突/中断三分支均成立；AC-M6-2 交替双错重置为规格明文（mloop.md:247）且有 X4/预算兜底，raise 前 envelope-all 完整、cli.py:959-999 记账/回滚/pause/exit2 齐备；AC-M6-3 NaN/inf/bool/尾行/闭集复核全部失败关闭，RUNTIME_FAILURE/UNSCORED 未放宽；AC-M6-5 单层 glob+stem 防穿越+零代码执行，且 G1（cli.py:636-638）已挡 agent 写 .mloop，无法自种模板；行区间 5144 行独立 grep 零密钥命中，tmp/ 证据为既定惯例，无 add -A 夹带。

**③**
`已验证: 五测试文件 50 passed 独立复跑(-p no:cacheprovider)；深等值/递归/NaN 实测探针；wire 与 fuse 收尾逐行核对；密钥扫描独立复核`
`未验证: 真机 Windows symlink 与付费远端 LLM（verdict 同盲区）；模板损坏处置人裁（#8⑦）；AC-M6-4 stats 细节（非本分工）；工作树 4 项未入库件（14280be 后 ratify 收尾物，非区间问题）`

### R-B 规格/测试（PASS 可维持；3 低危文档瑕疵）

核验完毕。门禁链 436→443→449→452→459→469 与文档完全吻合，区间内 docs/specs/ 零改动（禁改纪律守住）。产出评审结论如下。

**①结论：行 7（M6）规格符合性与测试质量整体过硬，PASS 可维持——AC-M6-1..5 无静默缩窄、测试断言钉规格字面，仅 3 处低危文档/留档瑕疵。**

**②发现清单：**

- **低**｜`tmp/m6-t1-mutation-dedup-red.log` 有 baseline+red 无 restored、`reuse-*` 有 red+restored 无 baseline（git 96ef8f2 仅入库 4 件）｜任务包 TASK-1 状态行「变异**双三连**绿/红/绿」与留档不符；缓解因素：红档失败（3/2 failed）恰为被变异机制测试，且 T6 `wire-dedup` 变异在同面补齐完整三连。
- **低**｜`phase_07_notes.md:75,159` 记 test_loop_fuse.py=8 用例（实 9，verdict AC-2 自证 9/9）；`:77,161` 记 stats=16（实 14）｜verdict 盲区仅点名 stats 一处，fuse 计数错误漏披露。
- **低**｜`phase_07_notes.md:129` 纪律门缓办指针写「留验收包 #8⑦」｜`phase_07_package.md` #8⑥ 才是静态门追认件（#8⑦=运行期模板损坏裁定），指针错号。

**已核无发现维度**：AC-M6-1..5 B1-B6 逐条对照规格原文与 verdict 无缩窄——AC-M6-2 全链（exit 2/outcome=crash/ledger decision=crash+change 注明文本/paused+pause_reason=tool_error_fuse/calibration realized=crash+hit=None）在 `test_loop_fuse.py` CLI 两例真实断言（含 F-5 token 记账+真实文件回滚）；AC-M6-4 unclear 派生布尔（`is expected_unclear`）+退出码族+四级文案互异全钉死；AC-M6-5 报错含文件路径（`str(path) in msg` 多处）+同名覆盖失败关闭+rubric 三节齐（§2/§3/§4）+§1.2 覆盖规则；五文件无空/恒真断言；熔断三形态（三连/异错重置/两连成功重置）均真触发计数链；T2-T6 变异三连齐全且红档恰中目标文件与机制；范围漂移零（区间 `docs/specs/` 零 diff）；F-10 亲自证实（specs/mloop.md:111,131 四值 vs storage.py:32 五值）且正确留 #8③；门禁链与 50 聚焦数（9/9/8/14/10）实测吻合；ROADMAP 行 7/README 均 ⏳ 不翻 ✅ 互洽；#8 八件指针实存。

**③**
`已验证: 规格/任务包/verdict/notes/package 全文对照；五测试文件全文+用例数实测；F-10 两处枚举；T1-T6 变异与门禁日志逐档读验；64e6042..54da078 零 spec 改动；ROADMAP/README 一致性`
`未验证: 469 全量门禁本机实跑复现（仅读日志）；真实 OS 符号链接逃逸；真实付费 LLM（D-6 离线范围）`

### R-C PRD/红线/运维（追认面成立）

**①结论**：追认面成立——红线零弱化、PRD 五项对得上、#8 留人件指针实存；仅 CHANGELOG 旧 Unverified 陈述已过时，v0.3.0 盘点须更正。

**②发现清单**：
- **[中·发版面]** CHANGELOG.md 0.2.0 Unverified 第 4 条「Defender 排除后未复发」已失效：本行 gate run1 第 10 次复发（.harness/flaky-ledger.md 第 6 行、tmp/m6-t6-gate-run1.log）。非本次提交错误，但 v0.3.0 必须改写为「复发至第 10 次、环境抖动定性、隔离授权待 #8④」。其余三条（真实模型单端点/judge 网络隔离/init 真终端）M6 未触及，原样结转。
- **[低]** F-10 同步面可补全：#8③ 只点名 docs/specs/mloop.md:111,131，§4.2 终止检查清单（:105）也未列 tool_error_fuse——执行 #8③ 时建议一并核（候选非证实）。
- **[低·已知]** 单次全绿口径（469×1+AV 失败件+聚焦复跑）未凑 469×2，已如实披露 #3/#6/#8④ 留人裁，非新发现。

**已核无发现**：密钥形态（区间 diff 仅 TokenUsage/协议名误报）；D-6 门零弱化（src/mloop/llm/ 零 diff）；零运行时依赖（pyproject dependencies=[] 未动，tests/test_zero_deps.py 在且 verdict 复跑绿）；git add -A 痕迹（无杂物混入）；删除面（119 行删除均为重构，assets 守卫面零删）；看板/MCP 只读双门（mcp.py/dashboard.py 零改动）；PRD 符合（D-19=spec:298 五项映射 S1/S2/S3/S6/P1，S4/S5/P2/P3 零蔓延）；AC-M6-2 与 D-8 语义分离（同 run 同指纹 vs goal 连续尾）；立项时序（调研→立项 64e6042→首个代码提交，符合调研报告 §3 不热修）；文档一致性（README.md:34 M6 ⏳ a6c87d6、ROADMAP 行 7 ⏳、notes 八节+§9、package #8 八件指针实存）。版本三体=0.2.0 自洽，v0.3.0 待追认后。

**v0.3.0 用户可感知清单**（盘点素材）：AC-M6-5 工作区模板+loop-authoring.md＞AC-M6-2 同错熔断（pause_reason=tool_error_fuse+exit 2）＞AC-M6-4 compare 四级判定＞AC-M6-3 judge parse-first 不丢评分＞AC-M6-1 重放防双执行；F 修复中 F-2（direction=down 阈值真生效）/F-5（熔断前 token 计入 budget）/F-1（wire Turn 2 不再炸）用户可感知，F-3/4/6/8/9/11 属边界加固，F-7 纯注释。

**③**
`已验证: 区间全量 diff 红线扫描、D-19 五项映射、D-8/AC-M6-2 语义、只读双门、立项时序、版本三体、#8 指针`
`未验证: 任何测试/门禁/冒烟实跑（采信留档日志与 verdict）；469×2 连续全绿（#8④）；真实符号链接与真实付费 LLM（D-6 离线范围）`

## 4. 主会话逐条复核与处置

| 来源 | 项 | 复核 | 处置 |
|---|---|---|---|
| R-A-1 | 应修：运行期模板重载失败静默降级（direction=down 反向选 best） | 读 cli.py:795-810/678-691、projection.py:97-105 证实路径可达性逻辑；属 M3 既有行为被 M6 激活+规格未约定（非 AC 违反，三专家同意 PASS） | **登记 mloop-log.md DEBT-4（头号，附两个裁定选项 A 硬拒/B 落库）+验收包 #8⑦ 留人裁定**；未裁定前运维提示=勿编辑运行中 goal 的模板文件 |
| R-A-2 | 建议：深嵌套 JSON 递归护栏 | R-A 探针自证（~500 层 vs json.loads 2000 层） | 登记 DEBT-5 |
| R-A-3 | 建议：熔断闩锁被 waiting/interrupt 短路 | R-A 逐行核对成立；规格未定义交叉 | 登记 DEBT-6 |
| R-A-4 | 建议/口径：symlink monkeypatch 口径 | verdict 盲区已自曝；R-A 判口径可接受 | 留真机低风险观察，不登记 |
| R-B-1 | 低：T1 变异留档不齐（dedup-red 缺 restored/reuse 缺 baseline） | 读 tmp/ 证实；缓解=T6 wire-dedup 三连同面补齐 | 记录在案（本记录即勘误），不改动留档（历史如实） |
| R-B-2 | 低：notes 用例计数两处错（fuse 8→9、stats 16→14） | sed 行号亲自核实 | **本提交勘正**（:75/:77 及 :159/:161 同步） |
| R-B-3 | 低：notes 指针错号 #8⑦→应为 #8⑥ | 亲自核实 | **本提交勘正**（:129） |
| R-C-1 | 中·发版面：CHANGELOG 0.2.0 Unverified#4 已失效（AV 第 10 次复发） | flaky-ledger 第 6 行在库证实 | **v0.3.0 CHANGELOG 盘点改写**（本行发版时执行） |
| R-C-2 | 低：F-10 同步面补全（§4.1 终止检查清单 ：105） | 亲自核实（sed ：103-113） | **本提交随 F-10 一并同步**（终止检查清单+§4.2 枚举+§5.2 五值，三处） |
| F-10（verdict 盲区/#8③） | spec pause_reason 枚举未同步五值 | 三方（R-B/R-C/主会话）证实 | **本提交执行**——D-19 已授权 AC-M6-2 的 tool_error_fuse 语义，spec 枚举同步=执行既定授权非新决策；改动面=specs/mloop.md 三处（§4.1 步 6 清单/§4.2 枚举/§5.2 字段五值） |

**阻断项：0。** 三专家独立结论与 verdict PASS 一致；应修 1 项不阻断（非 AC 违反，系规格未约定面），已登记 DEBT-4 并留人裁定。verdict PASS 可采信。

## 5. 结论

行 7 门 2（委托专家评审）通过：自验双冒烟重跑绿 + gate 凭证 fresh + 三专家零阻断 + 应修/建议全部登记（DEBT-4..6）+ F-10 规格同步与三处勘误随记录提交。可追认：`ratify --rows 7 --via "委托专家评审:docs/phases/phase_07_gate_review.md"`。追认后 v0.3.0 发版（CHANGELOG 盘点含 R-C-1 改写与五 AC/F 修复清偿）。
