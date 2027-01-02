# MLoop 实现后改进调研报告（r1）——六仓再对照

- 日期：2027-01-02；口径：**实现后视角**——基线不是纸面对比（docs/research/mloop-deep-compare-report.md §14 M1-M12），而是 MLoop v0.2.0（63bfb3a）已交付的实现面
- 方法：两个并行只读调研分支（rt/rel/lx 内核控制面层；als/le/kit 打法运维层）逐条实读两侧代码核对，主会话合成；全部结论带 file:line
- 约束锚：零运行时依赖（机器哨兵钉死）、单 agent 定位、Q-06 容器不进 MVP、v0.2.0 后进入维护态（新工作须走行立项）

## 0. 口径说明

- 参考仓版本以 2026-12-30 深度调研冻结版为准（rt a9447bb / als f1169e6 / rel eb7e7bd / le df4eb56 / lx 071a2eaf / kit c437962），本轮未重拉。
- 全部结论为静态代码走读+文档实读；未运行参考仓测试，未做行为级压测（B 表每条的实做验证归落地行）。
- 判定四档：已吸收 / 部分吸收 / 未吸收 / 吸收但形态不同。

## 1. A 层：吸收状态复核（M1-M12 逐条 vs v0.2.0 实现面）

| 条目 | 判定 | 证据（参考侧 ↔ MLoop 侧，ml=src/mloop/） |
|---|---|---|
| M1 rt 协议注入内核 | 已吸收 | rt protocols.py:22/34/60/80 ↔ ml protocols.py:19/38/57/74（另加 EventSink:107） |
| M1 预算/重试/中断 | 已吸收，中断形态不同 | rt loop.py:214-229 ↔ ml loop.py:135-149/243-267（查询式+剩余调用信封补对） |
| M3 三对照 | 已吸收 | rel controls.py:154-155 ↔ ml checks.py:125-167（第三对照改作 judge 可用性检查） |
| M3 必须失败捷径 | 已吸收 | rel SKILL.md:124 ↔ ml checks.py:169-191 |
| M3 新鲜上下文复审 | **未吸收（漏）** | rel evaluation-and-review.md:53-56/75 ↔ ml freeze.py 仅防篡改，无「答案不可从输入读出」评审声明 |
| M3 trial 五态 | 已吸收 | rel summarize.py:10-12 ↔ ml model.py:45-52 一一对应 |
| M4 统计诚实 | 部分吸收 | rel verdict.py:25-40（四级判定）↔ ml stats.py:118-125（CI 重叠→unclear 二值） |
| M7 no-LLM 门/hard lease | 已吸收 | lx loop_controller.ts:1-2 ↔ ml goals.py:100-112；lx claim_execution.ts:95-104 ↔ ml storage.py:256-320 |
| M7 quota | 部分吸收 | lx effect_program.ts:108（跨 run 周期配额）↔ ml 仅 per-run gauge（goals.py:102-104） |
| M7 SettlementIdentity | 已吸收，形态不同（单进程下足够） | lx effect_program.py:262-266 ↔ ml storage.py:378-384（CAS 拒重放） |
| M2 als 五要素模型 | 已吸收，形态不同（MD 技能→JSON 规范+机检 X13） | als skill-authoring-rules.md:28-37 ↔ ml assets/__init__.py:18,69-97 |
| M2 authoring rubric | **未吸收** | als :213-220（面向写新 loop 用户）↔ ml assets/__init__.py:138-146 load_template 只读包内目录——用户自定义模板连装载面都没有 |
| M8 als 自校准评审器 | 已吸收 | als Judge.md:30-33 ↔ ml calibration.py:35-45,102-119 |
| M5 le 安全五件 | 已吸收 | le gate.yaml:6-23 等 ↔ ml safety.py:17-40 / budget.py:14 / g2_drill.py / evals/guard.py |
| M6 le 机检评分 | 已吸收，形态不同（35 信号→11 类 finding） | le auditor.ts:73-114 ↔ ml doctor.py:22-60,147-150 |
| M11 le 失败故事 | 部分吸收 | le stories/ 21 篇+anti-patterns.md（用户向）↔ ml 仅内部评审清单（phase_06_notes.md:58），无用户向反模式节 |
| M9/M10 kit 耦合门/折叠方法论 | 未吸收（PRD P1 已登记，非新缺口） | kit coupling_map.py:9-24 / 03-fold.md:23-31 ↔ docs/prd/03-prd-mloop.md:397,123 |
| M12 kit 知识诚实 | 已吸收 | kit README.md:137-160 ↔ CHANGELOG「Unverified」节 |

**复核结论**：纸面表吸收率高；真缺口三处——**新鲜上下文复审**（漏吸收）、**authoring rubric+自定义模板装载面**（产品延伸缺口）、**用户向反模式文档**（M11 半吸收）。

## 2. B 层：改进机会清单（分级）

### 2.1 立即小改级（七项；零依赖纪律内，均为点域修改+测试钉）

| # | 机制 | 参考 | MLoop 适配点 | 失败场景/收益 |
|---|---|---|---|---|
| S1 | 同 id 重复工具调用归一（相同去重/冲突先失败） | rt loop.py:362-397 | loop.py:221-297 逐个 dispatch 无去重 | 网关重放/宿主重发→双执行烧预算；确定性防重放 |
| S2 | 同错误 N 连击熔断+工具错误确定性指纹去重 | le loop-context/README.md:9-13 | loop.py:159-160 工具错误仅转信封；cli.py:911-923 熔断只数 crash | judge 持续返回同错→静默烧满预算才停；零 LLM 指纹计数即可熔断 |
| S3 | 「文件说了算，不信退出码」 | rel native.md:40-41 | runner.py:207-214 非零退出即 evaluator_error 且丢弃 stdout verdict | 判据「写了 verdict 文件但 exit 非零」被误判 evaluator_error 丢评分；先解析再定性 |
| S4 | 隐藏变体族（每 hide 控件×多隐藏法） | rel controls.py:168-173 | model.py:32 单 shortcut overlay；checks.py 拦截面泛化为列表 | 判据泄漏检测只有单变体，绕过面广；泛化后检得更全 |
| S5 | freeze 前强制 fresh-context 评审声明 | rel evaluation-and-review.md:53-56 | freeze.py 增声明字段+流程门 | 补 M3 漏吸收：声明「答案不可从输入读出」，防判据退化为抄写检查 |
| S6 | 对比四级判定（clear/leaning/too close/no evidence） | rel verdict.py:25-40 | stats.py:118-125 unclear 二值升级；compare 报告面 | 现在只有「不清晰」一档，小样本边界结论被过度简化 |
| S7 | 测试面两件：lease 事务任意步崩溃重放矩阵；「equal 不许判 improved」契约钉死 | lx test_effect_program_fault_replay_matrix.py:21-35；rel test_runner_contracts.py:16-33 | test_lease_race.py 补矩阵；stats 契约测试 | 防回归：CAS 重放边界+评分方向契约 |

### 2.2 需立项级（小行）

| # | 机制 | 参考 | 适配点 | 理由 |
|---|---|---|---|---|
| P1 | 用户自定义模板装载面+authoring rubric 文档 | als skill-authoring-rules.md:213-220 | assets loader 加工作区模板目录（如 .mloop/templates/）+docs/loop-authoring.md（五要素+反模式+checklist 移植） | 现状用户连模板都装不进——产品延伸的最大缺口；顺带补 M11 用户向反模式节 |
| P2 | 护栏实弹演练子命令（drill：对用户自配 safety.yaml 发真触发样本，验证真拦） | le loop-drill/README.md:1-8 | doctor.py:68-96 只查文件存在→增 drill 动作 | 「Verifier Theater」防范：安全配置存在≠生效 |
| P3 | 第 7 模板：对抗审计（direction=down+dry 终止） | als red-team/SKILL.md:17 | 六模板实测全 direction=up/dry:false；机制已齐备只差 JSON | 开 P-B 安全审计场景，机制零新增 |

### 2.3 需立项级（低优/条件触发）

| # | 机制 | 参考 | 触发条件 |
|---|---|---|---|
| L1 | token 烧耗/成功率跨 run 聚合视图（dashboard 新端点） | le loop-metrics/README.md:1-3 | trials 已存 tokens_in/out，只差聚合；用户反馈看板不够时做 |
| L2 | 跨 run 周期配额（quota_spend/throttled_skip） | lx effect_program.ts:108/1056-1058 | 引入 effect-program 语义，重；等「长期驻留 run」场景出现 |
| L3 | 宿主三层能力协商（3 tier+16 flags） | lx host_harness_capabilities.ts:112-118 | MLoop 走多宿主路线（MCP 外接桌面宿主立项）时的现成抽象 |

### 2.4 明确不建议（防重明发明踩）

| 项 | 理由 |
|---|---|
| lx canary premerge / AST ratchet / verify_tree | 提交洪水面不存在（ml 无 premerge）；体量不匹配；freeze digest+zero-dep 哨兵已覆盖等价需求（premerge.py:444-462 / maintainability_ratchet.py:31 / verify-tree-v0.md:193） |
| rt 子代理面 | 竞态担忧属实：状态流转无 per-agent 锁、无 in-flight 去重（rt control.py:143-181），仅 6 测试；双 runner 抽象（runners.py:28-69）留作未来并行工具参考 |
| le loop-swarm 多数派共识 | 与「keep 必须过冻结评测」硬门冲突；非确定性已由 reps+Wilson+不清晰协议覆盖（stats.py:147）；N 倍 token 费 |
| le loop-sandbox worktree | 即 spec N10 已登记未实现项（非新机会）；现 FileJournal+双工具面已限爆炸半径 |
| le loop-action CI 包装 | 与单机 CLI 定位错位，评测环境打包进 CI 是大工程（二期） |
| kit 折叠方法论轻量版 | 单 agent 无折叠对象；五去向表针对子代理 prompt，与 LLM 摘要 compaction（compaction.py:1-7）无可搬对应项；维持 PRD P1 登记 |

## 3. 建议落点（供拍板，非决议）

- **最优性价比**：S1+S2（防重放+同错熔断，一组用例可同批做）+S3+S6（judge 输出面+判定分级，同属 eval 面）——五项都是「信任」主题的补强，恰是 MLoop 的产品卖点。
- **一个真产品缺口**：P1（自定义模板+rubric）是六仓对照里唯一的「用户做不了的事」，比任何内部硬化都改变产品能力边界。
- **纪律提醒**：七项 S 级改动会动 loop.py/evals/stats.py 核心面——落地须走行立项+规格切片+全量门禁（430 基线会涨），不建议热修直接进维护树。

## 4. 开放问题（承接原 §16）

| # | 问题 | 去向 |
|---|---|---|
| Q1 lx canary 实拦率 | 随「不建议」项关闭（无 premerge 场景） |
| Q2 rel Windows 原生 | 部分回答：S3「文件说了算」即其 native runner 契约的精华；其余随 judge 网络隔离边界留 CHANGELOG Unverified |
| Q5 rt 子代理面成熟度 | 已答：竞态属实（control.py:143-181 无锁），不吸收 |
| Q6 le 六工具包 | 已答：context=吸收（S2）/drill=立项候选（P2）/metrics=低优（L1）/swarm·sandbox·action=不建议 |
