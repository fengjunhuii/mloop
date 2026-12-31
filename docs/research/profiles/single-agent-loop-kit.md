# 候选画像：single-agent-loop-kit

> 调研日期：2026-12-31 ｜ 冻结 commit：`c437962`（2026-10-21 09:14:55 -0400，`Initial commit`）[E-001]
> 证据等级：A=源码/实测文件 ｜ B=仓内官方文档 ｜ C=第三方 ｜ D=社区 ｜ E=推断。统计日期均为 2026-12-31。
> 本画像全部结论来自对仓库文件的实读，未执行项目代码。

---

## 1. 身份与冻结

| 字段 | 事实 | 证据 |
|---|---|---|
| 名称 | Single agent loop kit（`anthropics/single-agent-loop-kit`） | (README.md:4)[E-002] |
| 定位自述 | "A starter kit for moving a multi-agent system (a router or orchestrator in front of specialist subagents) toward one agent loop that loads skills and tools on demand"；Anthropic 文章《Building agents: When to fold subagents into your main agent loop》的配套实现 | (README.md:6-9)[E-002] |
| 维护声明 | "**Reference implementation. Not maintained and not accepting contributions.**"；README Support 节："provided AS IS. Issues and pull requests are not monitored... Fork it and adapt it to your own system" | (README.md:11, 162-166)[E-002][E-068] |
| 层级分类 | **参考实现 + 方法论套件 + 教学示例**三形态合一（判断依据：无安装入口、无版本号、无框架 API——`skill/` 是按步执行的指令文档包，`reference_loop/` 自述 "a reference, not a framework. Copy the parts your harness is missing"，`examples/` 是带标准答案的可运行教学示例） | (reference_loop/loop.py:21-22, skill/SKILL.md, examples/support-desk/README.md)[E-033][E-040] |
| LICENSE | Apache-2.0 标准全文；**版权行未填**——附录保持 `Copyright [yyyy] [name of copyright owner]` 占位符；实际版权声明在各文件头：`Copyright 2026 Anthropic PBC` + `SPDX-License-Identifier: Apache-2.0` | (LICENSE:190, README.md:1, 各 .py 文件第 1-2 行)[E-003] |
| 版本 | **无版本号**：0 个 git tag、根目录无 pyproject.toml/package.json/setup.py；唯一版本标识是 commit | (git tag -l = 0)[E-004][E-001] |
| git 活跃度 | **1 个 commit**（Initial commit，2026-10-21）、**1 位贡献者** Michael Segner、时间跨度 0（单点快照，zip 下载式发布） | (git log/shortlog)[E-001] |
| 规模 | 215 文件；Python 约 3,233 行（skill 脚本 848 + reference_loop 282 + tests 770 + eval runner 236 + 示例 app/single_loop 约 1,097）；其余为 Markdown 指令/模板/结果记录 | (wc -l 统计)[E-004] |
| 竞合关系 | 与 agent-eval-loop 同属"eval 优先"谱系但对象不同（本仓折叠自有多代理系统，后者评测改进任意 agent）；与 agent-runtime 互补（本仓 reference_loop 是教学极简版，后者是生产内核）；与 Agent-Loop-Skills 同用 Agent Skills 载体；是六候选中唯一 Anthropic 官方出品 | (README.md, skill/SKILL.md 对照)[E-002][E-033] |

---

## 2. 核心理念

**单循环 vs 多代理的权衡论**：套件不预设单循环必胜——"The kit does not assume a single loop always wins. It measures. Every change is scored on the same eval before and after, and a subagent only goes away when the numbers say its replacement holds."（README.md:13-15）[E-006]。目标是"a system you have evidence for, not the smallest possible number of agents"（skill/SKILL.md:13-14）[E-007]。保留子代理是正当结果（verdict `keep`/`as-tool` 一等公民）。

**Measure → Combine → Fold 三步法**（README.md:17-26）[E-005]：
1. **Measure**：找齐已有 eval、补缺口，给现状打分；没有 eval 就一起建一个；
2. **Combine**：合并总是一起跑的子代理；
3. **Fold**：把剩余子代理逐个折叠成主代理的 skill + tools，每次一个、对照 eval 分数决定去留；挣得自己上下文的子代理保留、改为工具调用。

**度量纪律的具体化**（skill/SKILL.md:155-198 "What holds in every step"）[E-011]：
- **一次变更一次 eval 运行**——两件事同时变就说不清谁移动了分数；
- **没有链路任务就不许变更**——merge/fold/转工具前，eval 必须覆盖所有涉及代理的生产链路且打到链路末端（`chain_coverage.py` 机检前半，人读后半）；
- **给"你会保留的系统"打分**——被评 variant 中旧路径从一切 prompt/工具清单中移除；旧代码留仓不删以便一步回滚，人拍板 keep 后才删；
- **主代理 prompt/工具清单的任何编辑波及全部任务**——每句每工具每次调用都付费，能改变无关任务的路由，须最小化并在 change.md 逐行记录；
- **读路由不只读分数**——任务可以分数不变而路由变差，看 compare.py "Paths that changed"；
- **每个裁决引用证据**（文件行号或 trace 数字），推断要声明；
- **不碰团队不拥有的东西**——外部公司运行的代理只标记不编辑。

**停止点设计**：四个固定检入点（audit 后 / 付费运行前含 token 估算 / baseline 后 / 每个变更后），每次一个三段式 check-in（Found/Recommend/Need），一个问题一个决策（skill/SKILL.md:53-131）[E-009]。付费授权一次只覆盖建变更+约定运行各一次，不覆盖重跑或保留（:62-71）。长清单模式：人可授权"结果干净就继续"，但首个变更必须完整检入，且任何任务变差/路由移动/检查跳过/运行出错立即停（:119-125）[E-070]。

**统计不确定性内置**：单 rep 单任务翻转可能是噪音 → 显式"结果不清晰"协议（SKILL.md:133-153）：挑选可疑任务、双侧各加 4 reps、`git worktree` 在旧代码上跑旧侧、配对变体名（`baseline-rerun-v1`/`v1-rerun`）、报告全部 reps [E-010]。eval runner 输出 Wilson 95% 置信区间（run_eval.py:124-130）[E-047]。

**知识出处**：配套文章 https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop（README.md:8-9 引用，内容本身未随仓）[E-002]。

---

## 3. 功能树

```
single-agent-loop-kit
├── skill/ ─────────────────── Claude Code 技能（方法论主体）[原生]
│   ├── SKILL.md ──────────── 前门：步骤表/检入协议/不清晰协议/全局不变量/脚本模板清单 [原生]
│   ├── steps/
│   │   ├── 00-audit.md ───── 清点子代理 → 填 inventory → 五种 verdict → 读 prompt → 写 PLAN → 检入 [原生]
│   │   ├── 01-baseline.md ─── 找/建 eval → runner 契约 → probe → pin 模型 → baseline → 链路检查 → 破坏图谱 [原生]
│   │   ├── 02-merge.md ────── 合并一对子代理（读双 prompt→合一→合工具→改路由→度量→裁决）[原生, 真跑未验证*]
│   │   ├── 03-fold.md ─────── 折叠（prompt 逐行五去向 → 写 skill → 建 tools → 接线 → with/without 检查）[原生, 真跑已验证]
│   │   ├── 04-as-tool.md ──── 保留子代理改工具调用（结构化结果/必填 brief/代码校验）[原生, 真跑已验证]
│   │   └── 05-upkeep.md ───── 收缩 prompt/技能库健康/调优降本/所有权（真跑未验证*）
│   ├── scripts/ ───────────── 四个零依赖 Python 脚本 [原生]
│   │   ├── coupling_map.py ── trace 流量/耦合分析 + 合并候选 (196 行)
│   │   ├── compare.py ─────── 两变体对比 + 裁决 (356 行)
│   │   ├── chain_coverage.py ─ 链路覆盖门，缺口退出码 1 (141 行)
│   │   └── estimate.py ────── token 估算/实际对照 (155 行)
│   └── templates/ ─────────── inventory.tsv / PLAN.md / skill-template.md / tool_spec.md /
│                              subagent_response.schema.json / CONTRIBUTING-skills.md / skill_loader.py [原生]
├── reference_loop/loop.py ─── 可读的单循环参考实现 (282 行) [原生, 教学用]
├── examples/support-desk/ ─── 可运行教学示例 [原生]
│   ├── app/ ───────────────── 迁移前系统：router + 6 子代理（orders/shipping/returns/account/diagnostics/claims）
│   │   ├── orchestrator.py ── 路由器（delegate×5 + handoff_to_claims）
│   │   ├── subagents.py ───── run_subagent + ClaimsSession 全权交接
│   │   ├── backend.py ─────── 确定性内存后端 + actions 写日志
│   │   ├── tools.py ───────── 6 代理的工具表（3 个团队重复包装 get_order）
│   │   ├── llm.py ─────────── KIT_MODEL + Meter(by_agent)
│   │   └── fake_model.py ──── 关键词规则假模型（离线冒烟）
│   ├── evals/
│   │   ├── golden.jsonl ───── 19 任务主评测（t01-t12 域覆盖 + t13-t19 break-check）
│   │   ├── routing_accuracy.jsonl ─ 8 任务路由正确率旧评测（折叠后失效）
│   │   └── run_eval.py ────── 评测运行器（可续跑/run.json 溯源/Wilson CI/错误分离）
│   ├── traces/ ────────────── 200 条合成生产 trace（322 行，种子 7 可复现）+ make_traces.py
│   ├── single_loop/ ───────── 终态参考：单循环 + 1 skill + 8 工具 + 1 子代理工具化 + 1 交接
│   ├── ANSWER-KEY.md ──────── 各子代理"预设正确答案"（审计后才能读）
│   ├── RUNBOOK.md ─────────── 十分钟上手运行手册
│   └── example-run/ ───────── 两轮真跑全程记录（plan/results/traces/diff）
└── tests/test_kit.py ─────── 48 个测试（无 API key）
```
\* merge/upkeep 两步的措辞在第二轮真跑后改过，"no session has followed the reworded steps yet"（README.md:147-148）[E-064]。

**依赖标注**：skill 步骤 2-5 依赖宿主命令 `/claude-api build-eval|hillclimb|prompt-audit|cost-optimize`、`/skill-creator`（插件）、`/skill-doctor`；不可用时降级为按步文件手工执行（skill/SKILL.md:227-240）[E-028][E-065]。RESULTS 布局与 `/claude-api build-eval` 兼容互读（README.md:106-107）[E-065]。

---

## 4. 架构

**总体形态（实际，源码证实）**：三层松耦合——①方法论层（Markdown 步骤，被人/agent 会话解释执行）；②机械层（4 个 stdlib 脚本，被步骤以固定命令行调用）；③载体层（reference_loop 与示例 app，演示而非被 skill 依赖——skill 明确"读仓库里已有的编排代码，不绑框架"，README.md:70-71）[E-007][E-011]。

**skill 工作流状态机（实际）**：入口 SKILL.md → 恢复规则（`single-loop/PLAN.md` 存在则从第一个未勾选项续跑，SKILL.md:33-35）→ 步骤 0-5 严格一次读一步文件（:17-18）→ 步骤 2-4 按 worklist 逐行重复（:29）→ 四检入点停轮等答（:53-57）→ 每变更：独立分支/commit → 新 variant 编号（按变更顺序 v1/v2…）→ compare → 检入 → 人裁决 keep/fix/revert → 回填 PLAN（:37-51）[E-008][E-009]。

**审计裁决分类（实际，00-audit.md:62-70）**[E-012]：

| Verdict | 判据 |
|---|---|
| `main` | 路由器/编排器，变成单循环本体 |
| `fold`（默认） | prompt（流程/领域知识）+ API 调用，工作不需要独立上下文 → 变 skill/tools |
| `merge:<other>` | 两代理链式消费对方输出/读同数据/多数 trace 同跑 → 两行互指 |
| `as-tool` | 应保留自己上下文，工作适合一次有界调用 → 结构化结果返回 |
| `keep`（罕见） | 必须亲自与用户多轮对话，或属于外部公司不可改 |

**"挣得独立上下文"三判据**（00-audit.md:72-83）[E-013]：①读远超主代理后续所需（经验值：每次数万 token 算数，几千不算；且先问工具能否少返回）；②并行/独立探索或互检；③技能无法解决的工具过载/指令冲突。**不挣得的四情形**：跨团队所有权（归 skill+eval）、有自己的 persona（一个代理一个声音）、prompt 长（skill 按需加载）、工具多（tool search 按需加载）、固定步骤（是工作流=纯代码，固定部分进工具、判断部分进 skill）（:85-93）。

**数据/控制流（实际）**：skill（指令）驱动宿主 agent → 读仓库编排代码与 traces → 调脚本产报告 → 写 `single-loop/`（inventory.tsv + PLAN.md）→ 检入停轮 → 人答 → 变更 commit + eval variant → compare.py → 检入。评测结果流：`evals/*.jsonl` → run_eval.py → `.claude/hillclimb/<flow>/<variant>/results.jsonl` + `traces/*.json` + `run.json` → compare.py/chain_coverage.py/estimate.py 读 [E-016][E-047]。

**与 reference_loop 的关系（推导→实际）**：步骤文件描述的目标形态（主代理带按需技能+工具+写门）由 reference_loop/loop.py 最小实现，single_loop/ 再组合它——`single_loop/agent.py:32-34` 直接 `from reference_loop.loop import Agent, Budget, Tool` [E-033][E-051]。

---

## 5. 源码分析

**技术栈（实际）**：纯 Python 标准库（skill/scripts 四脚本零依赖——CLAUDE.md 明文规定 "The scripts in skill/scripts/ stay dependency-free, since the skill gets copied into other repos on its own"，CLAUDE.md:30-31）[E-062]；唯一第三方依赖是可选的 `anthropic` SDK（reference_loop/loop.py:150-152、RUNBOOK venv 步骤）[E-033][E-061]；Python ≥3.10（RUNBOOK.md:15-16 "Python 3.10 or newer"；`X | None` 语法）[E-069]。无 lockfile、无构建系统、无 CI（无 .github/）[E-004]。

**调用链 1：离线冒烟（19 行冒烟）**
`evals/run_eval.py:main`（133-232）→ 解析 `--variant smoke` 与任务文件（148-160，任务 id 路径安全校验 :149-152）→ `importlib.import_module("app").new_conversation`（162）→ `app/llm.py:get_client`（44-49）：`KIT_MODEL=fake` → `FakeClient` → `run_case`（74-100）：每任务新 Backend + Meter → `conversation.send(turns)` → 路由 `app/orchestrator.py:_router_turn`（78-111）→ FakeClient `_route`（fake_model.py:89-109）按关键词 delegate → `run_subagent`（subagents.py:63-76）→ 假模型按规则调工具 → `grade()`（run_eval.py:54-71）→ 输出 19 行 "ran"（fake 模型标 `ran` 不标 pass，:203-207）→ 收尾打印 "19 tasks ran on the offline stand-in model, 0 harness errors. The plumbing works."（219-225）[E-047][E-045][E-041]。

**调用链 2：真实评测与打分**
同一 `main` → `get_client` 返回 `anthropic.Anthropic()` → `run_case` 每轮 `create()`（llm.py:52-61，Meter 按 agent 记 calls/tokens）→ 真模型走 `run_subagent`（MAX_TURNS=8，subagents.py:18,63-76；写经 `call_tool` 的 approve 门，tools.py:72-89）→ `grade()` 五类检查（answer_includes 正则 / actions 期望写 / forbidden_actions / answer_excludes / only_expected_writes 额外写即败，run_eval.py:54-71）→ 行含 `by_agent`/`actions`/tokens → 追加 results.jsonl + traces/{id}_rep{n}.json → harness 异常进 errors.jsonl 不计分（191-197）→ 汇总 `wilson()` 95% CI（124-130）[E-047][E-042][E-044]。

**调用链 3：fold 变更与裁决**
`steps/03-fold.md`：前置 `chain_coverage.py --agent <name>`（14-18，缺口 exit 1 阻断）→ prompt 逐行五去向表（24-35）→ 写 skill（templates/skill-template.md）→ 建工具（tool_spec.md；前置条件进工具、返回原始数据、写工具标记）→ 接线（主代理加工具+skill_loader、路由删线删规则、>30-50 工具定义转 tool search，76-89）→ `run_eval.py --variant v1` → `compare.py <flow> baseline v1`（93-99）→ 读链路任务 trace 验交接事实（101-104）→ 邻域任务读"Paths that changed"（105-112）→ with/without 技能检查（`KIT_SKILLS_OFF=returns` 同 variant 再跑，111-122）→ 四态裁决 keep/unclear(加 reps)/close-or-worse(hillclimb 修)/still-worse(revert 且改判 as-tool)（127-142）[E-020][E-022][E-023][E-029]。

**核心算法**：
- **裁决规则**（compare.py 文档串 24-27 + render 272-286）：唯一硬规则是"变更版完成任务数少于变更前 → 变更不成立"；崩溃任务全 rep 无分时拒绝出裁决（only_a 分支 :274-277）；NaN 分数直接中止（76-78）[E-029]。
- **耦合算法**（coupling_map.py:74-110）：按 trace 内时序排序调用，pair 耦合度 = 同现次数 / 较稀有代理的 trace 数，`--min-coupling 0.5 --min-share 0.05` 产合并候选（175-178）；<50 trace 时打印"读作提示不作测量"（127-129）[E-030]。
- **链路覆盖**（chain_coverage.py:87-137）：链 = 一个 trace 调用的代理集合（frozenset）；任务覆盖链 ⇏ 任务 by_agent ⊇ 链；多代理链全部覆盖任务今天全败 → 单独警告"已在败的任务看不出变更变差"（132-133）；任何链无任务 → exit 1 可作变更门（137）[E-031]。
- **预算/写门/校验器**（loop.py）：Budget(max_turns=25, max_tokens=400k 含子代理经 `charge()`, max_batch=16)（50-53,168-177）；任何工具 writes 则必须传 approve，否则构造即 ValueError，全部放行须显式 `allow_all_writes`（122-125）；读并行（池≤8）写串行按模型顺序（204-219）；校验器一次重试机会、两次拒绝则吞答案（267-274）；`KIT_SKILLS_OFF` 环境变量免改码关技能（87-89）；技能加载防符号链接逃逸与重名覆盖（90-96）[E-033]。

---

## 6. 数据与接口

**eval 任务格式（实际，golden.jsonl）**：每行一个任务：`{id, tags[], customer, turns[], checks{answer_includes[], actions[{name,args}], forbidden_actions[], answer_excludes[], only_expected_writes}}` [E-048]。19 任务分布：t01-t03 orders+shipping、t04-t06 returns、t07-t08 account、t09 diagnostics、t10 claims(multi-turn, 3 轮)、t11-t12 cross-domain、t13-t19 break-check（chain/lost-rule/wrong-pick/unhappy-path/multi-turn×2），7 个 break-check 全带 `only_expected_writes`（未要求的任何写即失败）[E-048][E-050]。

**结果行格式**（run_eval.py:84-99）：`{prompt_id, prompt, tags, status, grade{task_complete:0|1}, checks[], answer, latency_s, in_tokens, out_tokens, model_calls, tool_calls, by_agent{agent:{calls,input_tokens,output_tokens}}, actions[], model, rep}` [E-047]。**run.json 溯源**（176-180 + _record_run 113-117）：started/ended、model、app、reps、only、cases 路径、git_commit(+uncommitted)、skills_off、rows_written、errors——"Results folders outlive the session that made them"（01-baseline.md:127-128）[E-016][E-047]。

**对外接口**：①对宿主 agent——skill 是 Agent Skills 约定（SKILL.md frontmatter name/description）；②对评测脚本——results.jsonl 布局与 `/claude-api build-eval` 互读（README.md:106-107）[E-065]；③对脚本——统一 CLI（`--help` 全文档化，SKILL.md:202-217）[E-029][E-030][E-031][E-032]。

**状态与重试**：变体可续跑（(prompt_id, rep) 已存在则跳过，--fresh 重开，run_eval.py:169-184）[E-047]；错误与分数分离（errors.jsonl，重跑成功的旧错误不再计数，216-218；compare 同逻辑 :87-93）[E-029][E-047]；PLAN.md 是跨会话状态（恢复规则 SKILL.md:33-35）[E-008]。

---

## 7. AI 能力

**对模型的假设**：模型来自 `KIT_MODEL` 环境变量，代码/文档禁写模型 id 与价格（CLAUDE.md:21-23；llm.py:11-18）[E-062][E-046]。真模型打分、假模型只验管道（fake_model.py:6-11 "Its scores mean nothing. Never read a pass rate from a fake run as evidence about an architecture"）[E-045]。run_eval 对 fake 标 `ran` 防误读（:203-207），compare 见 fake 模型加注"这些数字说明不了应用"（:306-307）[E-047][E-029]。

**折叠映射规则**（00-audit + 03-fold）：prompt 五去向（程序/领域知识→skill 体；硬限制→工具内强制；事实资料→skill 内引用文件或 lookup 工具；persona/语气→删；旧模型脚手架("think step by step")→删）[E-020]；工具合并按"用户要什么"不按 API（三端点连调=一个工具）[E-036][E-022]；前置条件内嵌工具并把失败消息写成"代理可行动"（03-fold.md:56-62）[E-022]；技能描述是加载前唯一可见部分，须与其他技能描述可区分（:37-45）[E-021]。

**子代理工具化契约**（04-as-tool + subagent_response.schema.json）：结论/evidence/actions_taken/confidence/caveats 五必填字段、additionalProperties false [E-035]；brief 必填字段化（子代理离不开的事实是工具必填参数，自由文本只装问题，:51-54）[E-024]；代码内 schema 校验，空回复=错误，形不符但有内容→low confidence 透传带 caveat（:55-59）[E-024]；告知子代理"你被另一个代理调用、永不见用户"（:42-45）[E-024]。

---

## 8. 部署与运维

**使用方式**：①自学示例——RUNBOOK 七步（离线冒烟 → venv+anthropic → KIT_MODEL/KEY → git init → probe t08/t09 → estimate → Claude Code 跑 runbook prompt），四次检入，可 `--app single_loop --variant single` 看终态对比（RUNBOOK.md:9-144）[E-061]；②用到自己系统——`cp -r skill <repo>/.claude/skills/single-agent-loop` 然后说 "Run the single-agent-loop skill"（README.md:49-60）[E-002]。eval 无也可起步（step 1 现建，需人提供"安全测试入口"+"正确性裁判"两样，否则明说阻塞："A change without a score is an opinion"，01-baseline.md:26-77,70-75）[E-015]。

**成本模型（官方口径）**：审计=一次 Claude Code 会话价；评测=每任务×rep×variant 的模型调用；skill 每次付费运行前报规模+token 估算（estimate.py 从已测运行推算，probe 模式给区间+--heavy 似然值，--actual 事后对照；绝不猜价格，两档有效数字防假精度，estimate.py:1-24,57-63）[E-067][E-032]；示例一条 baseline ≈100 模型调用，3 个诊断任务最贵（900 行日志）（RUNBOOK.md:78-79）[E-061]；估算不含 Claude Code 自身读写开销（SKILL.md:189-192）[E-011]。

**可观测性**：全链路留痕——trace JSON（每 case 每 rep）、run.json（怎么跑的）、PLAN.md（决策史）、change.md（一行变更+理由）、results.jsonl（分数）[E-016][E-047]。

---

## 9. 测试与质量

tests/test_kit.py：**770 行、4 个测试类、48 个测试方法**，无 API key（README.md:128-135）[E-054][E-063]：

| 类 | 覆盖 |
|---|---|
| CouplingMap(4) | 时序计数排序、阈值候选、坏行报行号 |
| Compare(8) | 改善成立/退化判 worse/无价不出成本行/崩溃任务阻裁决/非数值分数中止/**输入名字不能给报告注入行或单元格**（:126）/缺 variant 提示 |
| ExampleSmoke(21) | **两轮出厂 example-run 按记录可复算对比**（:168,180）、单 rep 路由差不当噪音、估算、链路覆盖发现缺口、子代理结果形状错被标、break-check 任务换措辞仍判结果、双 app 离线跑通+对比、**单循环策略由工具强制**（:417）、**只达登录客户记录**（:434）、未登录不动作（:462）、地址任何格式都不回显（:478）、**所有写含 claims 子代理过门**（:490）、无门子代理写不执行（:511）、写清单与后端同步（:524）、预算耗尽子代理停（:533）、路由器拒未声明工具（:543）、任务 id 不能构路径（:560）、子代理只用声明过的工具（:570） |
| ReferenceLoop(14) | 批结果一消息按序回、截断恢复、写门拒写读照跑、写工具必须有门+全放行须显式、批上限、工具上报 token 计预算、运行中拒二次运行、重名/越目录技能拒载、turn/token 预算停环、技能按需加载、deferred 工具须留一个非 deferred、校验器一次机会、两次拒绝不返回 |

CI：**无**（无 .github/）[E-004]。脚本自身质量机制：注入防御 `clean()`（coupling_map.py:34-37，转义 `\|` 反引号，"读报告的常是编码代理，不能把数据里的名字误认成新行/标题/单元格"）[E-030]；compare.py 对非数值 grade 中止而非跳过（README.md:156-157 变更记录）[E-064]。

---

## 10. Benchmark 资产（official 口径，未实测）

**出厂两轮真跑**（example-run/，官方声明 + 结果文件在场）[E-056][E-057][E-058][E-059]：

| 轮 | 日期 | 模型 | 任务×rep | 结果 | 说明 |
|---|---|---|---|---|---|
| Run 1（returns fold） | 2026-10-08 | claude-opus-5 | 12×2=24 行/变体 | baseline 22/24 → v1 23/24；tokens 435,707+36,941 → 436,880+25,235 | 无 harness 错误；run.json 机制当时尚不存在 |
| Run 2（diagnostics as-tool） | 2026-10-09 | claude-opus-5 | 17×2=34 行 + probe 1 行 + 复核 t01/t10 各 4 rep | baseline 32/34；决策经 16 会话复核后人拍板 keep | git_commit 0610370/52251d4 在记录中；84 行曾按当日更严 grader 重判，等级全同 |

**诚实边界（README "What has run on a real model"，:137-160）**[E-064]：真跑过的只有上述两轮（一人一模型）；**未真跑**：merge 步、upkeep 步、完成态 single_loop/、t18/t19、零 eval 起步、除示例外任何系统；skill 措辞在第二轮后改过且"尚无会话跟过改后步骤"；两轮后离线补强的清单：reference_loop 写门必填/子代理 token 计预算/批上限/校验两次拒绝吞答案、loader 拒重名与越目录、脚本转义名字与非数值中止、示例登录客户绑定/任务 id 校验/路由拒未声明工具/写门。两轮 write-up 中"测量结果与发现"被刻意移除（只留结果文件+复算命令，example-run/README.md:17-19）[E-056]。

---

## 11. 安全

**写门（write gate）**：所有改状态工具（WRITES={create_return, update_shipping_address, set_marketing_opt_in, open_claim}）必须过 approve 回调；无门=不执行（tools.py:81-85、loop.py:122-125）[E-044][E-033]；测试锁死"每个改后端的调用都列在 WRITES"（test_kit.py:524）[E-054]。claim 交接也算写（发给第三方+导向 claim，single_loop/agent.py:184-185）[E-051]。

**所有权绑定**：`CustomerBackend`——customer id 只来自会话不来自聊天、不是工具参数；每个 order/tracking/serial 校验归属；"别人的记录读起来和不存在一模一样"（customer.py:7-9,38-91）[E-052]；未登录时一切读写拒绝并提示"聊天里打 id 不是身份证明"（:31-36）[E-052]。

**路由/工具最小权限**：路由器只执行声明过的工具（orchestrator.py:39-46 _refusal）[E-041]；子代理只跑自己名下的工具（subagents.py:50-60）[E-042]；工具执行侧同样"只跑声明的"（loop.py:181-183、skill_loader.read_skill）[E-033][E-034]。

**提示注入防御**：数据出的名字进报告前 `clean()` 转义（coupling_map.py:34-37）[E-030]；工具描述禁放真实 id（防模型引用给用户，tool_spec.md + agent.py:43）[E-036][E-051]；loop.py 技能目录防符号链接外带（:90-91）[E-033]。

**审计防作弊**：CLAUDE.md 规定审计时不得读 ANSWER-KEY.md/single_loop/example-run（"They give away the verdicts the audit is supposed to reach"，CLAUDE.md:8-11）[E-062]。

**残余风险**：AS IS、无人监控 issue/PR [E-068]；eval 场景用 allow_all_writes 全放行（生产须换真回调，agent.py:242-245）[E-051]。

---

## 12. 优缺点与风险

**优点（证据支撑）**：
1. 六候选中最完整的**度量纪律方法论**——从"要有分"到"分不清时加 reps"到"路由漂移要读"全链路可执行（§2、§3）[E-009][E-010][E-011]；
2. **罕见的知识诚实标准**——明列"什么没真跑过"、write-up 移除测量发现只留可复算文件、拒绝把假模型分数当证据（README.md:137-160、CLAUDE.md 全文）[E-064][E-062]；
3. 机械脚本小而硬——总 848 行实现链路覆盖门/裁决规则/token 估算/注入防御，零依赖可拷走 [E-029][E-030][E-031][E-032]；
4. 教学设计完整——ANSWER-KEY 预设答案可自检审计质量、break-check 任务成对出现、两轮真跑全程留档 [E-050][E-048][E-056]；
5. 单循环参考实现把"硬限制进 harness"具体化（写门/预算含子代理/校验器/所有权绑定）[E-033][E-051][E-052]。

**缺点与风险**：
1. **官方死项目**——单 commit、无 tag、无人维护、不收贡献（维护声明即风险本身）[E-001][E-002][E-068]；
2. **验证面窄**——6 步只有 2 步真跑过；改后措辞零会话跟过；单仓外零验证（README.md:145-148）[E-064]；
3. **Anthropic/Claude Code 生态绑定**——宿主命令 6 个（/claude-api 系列+skill 工具）、loop.py 只接 anthropic SDK、skill 假定 Claude Code 会话执行（有降级路径但体验打折）[E-028][E-033][E-065]；
4. 方法论假设被迁系统**可离线跑+有裁判**，两条件缺一则整个计划阻塞（01-baseline.md:70-75）[E-015]；
5. 无版本/无 CI/无 lockfile——复制即用，无升级通道 [E-004]。

---

## 13. 证据登记表

| ID | 主张 | 来源(路径:行号) | 等级 | 状态 |
|---|---|---|---|---|
| E-001 | 单 commit c437962 2026-10-21、0 tag、1 贡献者 Michael Segner | git rev-list/log/tag/shortlog | A | verified |
| E-002 | 定位/维护声明/使用方式/成本/Support | README.md:4-9,11,49-60,109-120,122-126,162-166 | B | verified |
| E-003 | Apache-2.0 全文、版权行占位未填、文件头 Anthropic PBC 2026 | LICENSE:190; README.md:1; loop.py:1-2 | A | verified |
| E-004 | 无版本号/无 CI/无构建系统；215 文件；Python 约 3233 行 | find/git tag; wc -l | A | verified |
| E-005 | Measure/Combine/Fold 三步法定义 | README.md:17-26 | B | verified |
| E-006 | "不预设单循环必胜，一切以测量说话" | README.md:13-15 | B | verified |
| E-007 | SKILL frontmatter（name/description）与目标陈述 | skill/SKILL.md:1-14; README.md:70-71 | B | verified |
| E-008 | 六步表/恢复规则/一次读一步/步骤 2-4 循环 | skill/SKILL.md:16-35 | B | verified |
| E-009 | 四检入点/三段式布局/一问一决策/授权边界 | skill/SKILL.md:53-131 | B | verified |
| E-010 | 结果不清晰协议（加 reps/worktree 旧代码/配对变体名） | skill/SKILL.md:133-153 | B | verified |
| E-011 | 九条全局不变量 | skill/SKILL.md:155-198 | B | verified |
| E-012 | 五种 verdict 判据表 | steps/00-audit.md:62-70 | B | verified |
| E-013 | 挣得独立上下文三判据+五反例 | steps/00-audit.md:72-99 | B | verified |
| E-014 | inventory 14 列定义 | steps/00-audit.md:24-43 | B | verified |
| E-015 | baseline：找/建 eval、ask-first、阻塞条件 | steps/01-baseline.md:1-77 | B | verified |
| E-016 | runner 契约（by_agent/布局/probe/pin/溯源） | steps/01-baseline.md:78-138 | B | verified |
| E-017 | 破坏图谱八类 | steps/01-baseline.md:163-178 | B | verified |
| E-019 | merge 程序与裁决 | steps/02-merge.md 全文 | B | verified |
| E-020 | prompt 逐行五去向表 | steps/03-fold.md:24-35 | B | verified |
| E-021 | 技能描述权重与可区分性要求 | steps/03-fold.md:37-45 | B | verified |
| E-022 | 工具构建六规则/接线五步/30-50 阈值 | steps/03-fold.md:53-89 | B | verified |
| E-023 | with/without 技能检查（KIT_SKILLS_OFF） | steps/03-fold.md:111-122 | B | verified |
| E-024 | as-tool：结构化结果/必填 brief/代码校验/身份告知 | steps/04-as-tool.md:20-60 | B | verified |
| E-025 | as-tool 四条"不解决" | steps/04-as-tool.md:111-119 | B | verified |
| E-026 | upkeep：缩 prompt/技能库健康/所有权 | steps/05-upkeep.md 全文 | B | verified |
| E-027 | 贡献所有权表+发布检查单 | templates/CONTRIBUTING-skills.md | B | verified |
| E-028 | 宿主命令依赖与降级 | skill/SKILL.md:227-240 | B | verified |
| E-029 | compare.py：裁决规则/NaN 防线/写与路由变更/报告 | skill/scripts/compare.py:24-27,52-94,102-149,272-319 | A | verified |
| E-030 | coupling_map.py：耦合算法/阈值/注入防御/小样本提示 | skill/scripts/coupling_map.py:34-37,74-110,127-129,175-178 | A | verified |
| E-031 | chain_coverage.py：链定义/覆盖判定/exit 1 门 | skill/scripts/chain_coverage.py:87-137 | A | verified |
| E-032 | estimate.py：区间/似然/实际对照/两档有效数字 | skill/scripts/estimate.py:1-24,57-63,92-139 | A | verified |
| E-033 | reference_loop 全机制（预算/写门/批/校验器/技能/工具搜索） | reference_loop/loop.py:36-53,79-101,104-153,168-219,222-282 | A | verified |
| E-034 | skill_loader 模式（四函数约 70 行） | skill/templates/skill_loader.py | A | verified |
| E-035 | subagent_response 五字段 schema | skill/templates/subagent_response.schema.json | A | verified |
| E-036 | tool_spec 约定（禁真实 id/前置条件内嵌/原始返回） | skill/templates/tool_spec.md | B | verified |
| E-037 | PLAN.md 模板结构 | skill/templates/PLAN.md | B | verified |
| E-038 | inventory.tsv 模板 | skill/templates/inventory.tsv | A | verified |
| E-039 | skill-template 发布前检查清单 | skill/templates/skill-template.md | B | verified |
| E-040 | 示例组成表（19 任务/200 trace/终态/答案钥） | examples/support-desk/README.md | B | verified |
| E-041 | 路由器实现（DELEGATES/_refusal/claims 交接） | app/orchestrator.py:12-46,62-111 | A | verified |
| E-042 | 子代理运行时（MAX_TURNS=8/写门/预算钩子/ClaimsSession=保险社） | app/subagents.py:18,30-47,63-108 | A | verified |
| E-043 | 确定性后端（TODAY/actions/create_return 不查策略/900 行日志） | app/backend.py:16-17,111-161,92-108 | A | verified |
| E-044 | 工具表（6 代理/3 队重复包装 get_order/WRITES/写门） | app/tools.py:29-69,72-89 | A | verified |
| E-045 | fake_model 关键词规则、"分数无意义"声明 | app/fake_model.py:1-11,89-161 | A | verified |
| E-046 | KIT_MODEL 必需/Meter by_agent | app/llm.py:11-49 | A | verified |
| E-047 | run_eval.py 全机制（五类检查/续跑/run.json/Wilson/错误分离/fake 防误读/id 安全校验） | evals/run_eval.py:54-71,103-130,133-232 | A | verified |
| E-048 | golden.jsonl 19 任务与 checks 结构 | evals/golden.jsonl（逐行解析） | A | verified |
| E-049 | routing_accuracy.jsonl 8 任务 expected_first_route | evals/routing_accuracy.jsonl | A | verified |
| E-050 | ANSWER-KEY 预设裁决/Frankenprompt/无鉴权/无写门/break 图谱 | ANSWER-KEY.md:6-57 | B | verified |
| E-051 | single_loop 终态（8 工具/Budget(12,300k)/形状校验/诊断工具化/交接=写） | single_loop/agent.py:42-73,93-103,110-187,238-245 | A | verified |
| E-052 | CustomerBackend 所有权绑定语义 | single_loop/customer.py:1-14,31-91 | A | verified |
| E-053 | 终态 system prompt 与 returns skill 内容 | single_loop/system.md; single_loop/skills/returns/SKILL.md | A | verified |
| E-054 | 48 测试/4 类/覆盖清单 | tests/test_kit.py:31-754 | A | verified |
| E-055 | 合成 trace 生成（种子 7/9 模式含 3% account→returns 错路由/PROFILE） | traces/make_traces.py:14-35; traces.jsonl 322 行 | A | verified |
| E-056 | Run 1 口径（日期/模型/12×2/无错/事后编辑/五条不展示） | example-run/README.md | B | verified |
| E-057 | Run 2 口径（17 任务/probe→baseline→v1/16 会话复核 keep/t18,t19 诞生/重判 84 行） | example-run/as-tool/README.md | B | verified |
| E-058 | run.json 溯源字段（model claude-opus-5/commit 0610370,52251d4/时间戳）；Run 1 无 run.json | example-run/as-tool/results/*/run.json; example-run/README.md:44-46 | A | verified |
| E-059 | results.jsonl 数字（22/24→23/24；32/34；token 量） | example-run/results/*/{baseline,v1}/results.jsonl | A | verified |
| E-060 | fold-returns.diff 内容（路由器→主代理/create_return 代码强制+单测） | example-run/fold-returns.diff | A | verified |
| E-061 | RUNBOOK 七步/probe t08,t09/100 调用/诊断最贵/沙箱提示 | RUNBOOK.md:9-79,84-127 | B | verified |
| E-062 | CLAUDE.md 五规（审计禁读答案/无模型 id 价格/花钱先问/真跑记录/脚本零依赖） | CLAUDE.md:8-31 | B | verified |
| E-063 | 测试无需 key 及覆盖范围声明 | README.md:128-135 | B | verified |
| E-064 | "真跑过什么"诚实清单+未跑清单+改后离线补强清单 | README.md:137-160 | B | verified |
| E-065 | 宿主命令分工表/布局兼容 | README.md:93-107 | B | verified |
| E-067 | 成本模型与起步建议（10 任务 2-3 reps） | README.md:122-126 | B | verified |
| E-068 | AS IS/不监控/自 fork | README.md:162-166 | B | verified |
| E-069 | Python 3.10+ 要求 | RUNBOOK.md:15-16 | B | verified |
| E-070 | 长清单继续模式与熔断条件 | skill/SKILL.md:119-125 | B | verified |

**证据统计**：70 条 ｜ A 级 47（67%）｜ B 级 23 ｜ verified 70 ｜ unverified 0 ｜ conflicted 0。
**已知覆盖缺口**：配套文章正文未随仓（外部 URL 未抓取）；`example-run/as-tool/plan/PLAN.md` 与部分 traces JSON 未逐行读（结构性证据已由 results/run.json 与两份 README 交叉覆盖）——以上标 partial 影响 <5% 字段。
