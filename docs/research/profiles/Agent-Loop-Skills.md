# 候选画像：Agent-Loop-Skills（agent-loop-skills）

> 冻结 commit `f1169e6`（2026-06-30 00:03:46 -0400，HEAD）｜调研日期 2026-12-31｜纯本地只读核查
> 层级判定：**技能包/方法论库**（Agent Skills 标准的 loop 集合，无运行时、无库代码）

---

## 1. 身份与冻结

| 字段 | 值 | 证据 |
|---|---|---|
| 名称 | agent-loop-skills（GitHub `gaasher/agent-loop-skills`；插件名 `agent-loops`） | [E-001][E-002] |
| 定位 | 「Loop until it's better — drop-in agentic loops, packaged as open-standard Agent Skills」：把通用 agentic loop（autoresearch、科学写作、数据分析、code/SQL/prompt 优化、红蓝紫队）做成开放标准技能，调用时绑定用户自己的任务 | [E-003] |
| 层级 | 技能包 + 方法论库。依据：`dependencies = []`、`[tool.uv] package = false`（「this repo is a collection of skill folders, not an importable package」）、产物是 25 个自包含 SKILL.md 文件夹，无任何运行时代码 [E-004][E-005] |
| LICENSE | MIT（标准 21 行全文，Copyright (c) 2026 Gabriel Asher），允许商用/二开/再分发 | [E-006] |
| 版本 | pyproject `0.1.0`、plugin.json `0.1.0`、全部 loop `metadata.version: "0.1.0"`；**无 git tag** | [E-004][E-002][E-007] |
| git 活跃度 | **121 commits 全部落在 2026-06 单月**（2026-06-14 22:01 至 2026-06-30 00:03，16 天窗口）；作者 gaasher 83 + Gabriel Asher 38（LICENSE 版权人为 Gabriel Asher，判定同一人，bus factor=1）[E-008][E-009]。**2026-06-30 后零提交——截至冻结日 2026-12-31 已停更约 6 个月**，仓库无分支活动迹象（HEAD 即最后提交）[E-010] |
| 规模 | 153 文件：25 个 loop、9 个 showcase 真实运行存档、4 篇 docs、~1,922 行 stdlib Python 工具（16 文件） | [E-011] |
| 竞合关系 | 与 loop-engineering 同为「模式/方法论」层但形态不同（loop 技能 vs 运维 pattern 库）；与 agent-runtime 完全互补（其运行时内核可执行本仓 loop 所述机制）；与 agent-eval-loop 理念同源（信号门控）但对象不同（优化产物 vs 评测 agent）；README 自述「not a model or runtime (bring your own host)」[E-012] |

## 2. 核心理念

1. **loop-as-skill（循环即技能）**：技能成为可移植单元（Agent Skills 开放标准，~30 宿主），循环成为程序（Karpathy autoresearch / Ralph bash loop）——本仓让「循环本身就是技能」。每个条目不是任务专用技能，而是**通用循环**，调用时绑定到用户任务 [E-003][E-013]。
2. **五要素模型**（authoring rubric 硬约束，缺一即 underspecified）[E-014]：
   - **Program** — SKILL.md 中的编排指令
   - **Artifact slot** — 被改进物（代码/查询/prompt/假设集…），以命名绑定 `<artifact>` 表示，禁止硬编码
   - **Feedback signal** — 决定下一步的分数/批评，**优先客观、本地可运行**信号（tests、latency、complexity 数、verified-claim 数）
   - **Run ledger** — append-only `ledger.tsv`，每次迭代记录 `{change, signal, decision}`
   - **Termination/budget** — 显式停止：阈值、plateau（K 轮无改进）、loop-until-dry（K 轮无新发现）、迭代预算
3. **verification-gated discipline**：README「诚实部分」自述——90% 单步正确率的 5 步链约 40% 概率失败；无人监督 loop 以「永远旋转并自信交付垃圾」著称。因此每个 loop 由客观反馈信号决定每一步 + 显式终止条件结束 [E-015]。
4. **spawn-or-degrade**：多角色 loop（judge/critic/mutator/reviser）在支持宿主（Claude Code）spawn 真隔离子代理，否则降级为同上下文 inline 采纳角色——一份 loop 定义全宿主可跑 [E-016]。
5. **环境三层契约**（A skill never ships or downloads heavy deps）：Tier A 自带 tools/ 纯 stdlib 零安装；Tier B 用户产物经绑定 `<run_cmd>` 在**用户自己的环境**跑（skill 只 shell out 读结果）；Tier C 确需三方包时 probe→降级→征得同意的版本 pin 安装（PEP 723 + uv run），永不静默 [E-017]。
6. **非目标**（deliberate scope）：这是**人工监督的 loop**，不是全自动 agent；不是模型或运行时（自带宿主）；不是领域穷举（自定义 workflow 请 fork loop）[E-012]。

## 3. 功能树

共 **25 个 loop**（6 组）+ 1 个共享工具型技能 + 9 个 showcase 存档。†=多角色（Claude Code 真子代理，别处 inline）。全部原生、全部 `metadata.version 0.1.0`、成熟度=experimental（README 明示 expect breaking changes）[E-007][E-018]。

**Autoresearch（6）——对 ML 产物按指标迭代** [E-019]
| Loop | 机制 | 反馈信号 | 终止 | 成熟度 |
|---|---|---|---|---|
| karpathy | 最小基线：提议→训练→keep-if-better，忠实复刻 Karpathy autoresearch | 单标量 metric（grep run.log） | **NEVER STOP**（人工中断） | 实验性 |
| ml-autoresearch † | analysis-first：每轮读梯度/激活/loss 曲线，下一步改动以证据为据；`<literature>` 拨盘接论文 | metric delta + 逐轮真实分析产物 | NEVER STOP | 实验性 |
| exploratory-autoresearch | 温度/swing 调度器强制早期多样探索（全重写/换架构），stagnation guard 禁止长期小步利用 | metric + move_type 注册表 | NEVER STOP | 实验性 |
| tournament-autoresearch † | `<n>` 个 ResearchAgent 提案竞争，Judge 批评-排名-选一执行，**按 predicted-vs-realized 自校准** | metric delta + judge hit-rate | NEVER STOP（idea 干涸时挖台账） | 实验性 |
| dueling-autoresearch † | 两方案（如经典 vs ML）同指标并行赛跑，共享记分板、跨 lane 借 idea | 共享 eval 指标 | NEVER STOP，报告当前领先者 | 实验性 |
| alpha-evolve † | 种群进化：MAP-Elites 档案 + 岛屿迁移 + SEARCH/REPLACE diff 变异 + cascade-eval（AlphaEvolve/OpenEvolve 简化复刻） | 训练运行 cascade 评分 | 固定算力预算或人工中断 | 实验性 |

**Literature & writing（7）** [E-020]
| Loop | 机制 | 信号 | 终止 |
|---|---|---|---|
| literature-search | **共享工具链非 loop**：paper 发现/新颖性检查/全文片段/citation-graph，CLI over Semantic Scholar+arXiv（可选 OpenAlex/Sonar/bgpt），全 JSON，缺席降级 WebSearch | —（工具） | — |
| literature-survey | 饱和式证据/矛盾矩阵（sources×claims），逐轮扩搜至覆盖停止增长 | 每轮新增 matrix-changing 来源数 | saturation/patience/budget |
| research-question | 模糊话题→强研究问题（Specific/Answerable/Novel/Feasible/Significant 五轴 + 文献/网络新颖性检查） | rubric 分（≥75） | 够数或 budget |
| hypothesis-gen † | Generator 提案→LiteratureScout 文献落地→Judge rubric 评分留强去重，向 open gaps 变异 | verdict schema 评分 | 新轮不再产 keeper（dry） |
| research-proposal † | ScholarEval 评 proposal vs 文献→Judge 0-100 评分→Reviser 改写最差点 | ScholarEval grade + rubric 分 | grade 过线或 budget |
| scientific-writer † | 5 专家 judge（figures/scientific/style/formatting/code）批评 + 独立 peer_reviewer 打分（honesty guardrails）→writer 修订 | peer-review 分（1-5 轴→百分比） | 分数过线或 budget |
| scientific-figure † | generator 画出版级图→adversarial critic 按冻结 rubric 打 1-5（message/aesthetic/clarity/integrity + 条件 domain-completeness）聚合 0-100；**双角色可查文献核验领域内容** | 0-100 分 | 过阈值或 budget |

**Data（4）** [E-021]
| Loop | 机制 | 信号 | 终止 |
|---|---|---|---|
| data-analysis | 假设→verify 发现；每条 finding 须复现数字+有意义效应量 | 复现数值+效应量 | 无新 verified finding 或 budget |
| anomaly-investigation | 已知异常根因：候选原因清单→逐个测试排除→唯一幸存者+阳性确认测试 | 排除/确认测试结果 | 唯一根因确认 |
| claim-verify | 出版前对抗核验：抽取可检 claim→复现数字→压力测试（outliers/confounds/Simpson 反转/小子群/替代规格）→verified/fragile/refuted | claim 状态 | 全部 verified 或恰当限定 |
| tabular-cleanup | 脏表→推断数据契约（确定性 pass/fail 检查清单），逐 transform 保持无回归；产出可重放 pipeline | 检查违规数 | 全过/全 residual/budget |

**Code & optimization（4）** [E-022]
| Loop | 机制 | 信号 | 终止 |
|---|---|---|---|
| optimize-loop | evaluator-optimizer：可插拔**正确性 gate（必须过）+ 最小化 metric（必须降）**；内置 code 模式（tests+complexity）与 sql 模式（结果集 hash+median_ms） | gate exit 0 + metric | plateau（patience=3）或 budget=8 |
| prompt-optimize | 对用户已有评分命令（黑盒 oracle）逐轮做一条质量编辑 | 用户 eval 打印的 metric | target/plateau/budget |
| plan-loop † | prompt→可执行计划：第一性分解→PR 级任务（deps/tests/subtasks）→拓扑排序→principal-engineer 批评循环；产出 plan.md+验证过的 tasks.json | critique 通过 | critique 过或 budget |
| swe-loop † | 执行 plan-loop 的 tasks.json：Engineer 写码（只 source）⇄QA 写测试+质量 rubric（只 tests）逐任务循环；**堆叠 PR（每任务一个）**；produce/critic 写权限不相交防 gate gaming | tests 全绿+回归绿+quality_check 阈值+rubric | 任务全 kept 或 blocked |

**Security（3，明示仅授权测试）** [E-023]
| Loop | 机制 | 信号 | 终止 |
|---|---|---|---|
| red-team | loop-until-dry：对抗输入→target vs oracle 分歧按技术类去重 | 新 failure class 数 | 一轮无新类（dry） |
| blue-team | 防守修复：每轮关一类根因，回归 gate 下 keep，收尾开 PR | 类关闭+无回归 | 类全关（dry）或 budget |
| purple-team † | 编排 red→blue→fresh-red-re-verify 闭环 | 新一轮攻击是否 dry | fresh pass dry 或 cycle budget |

**Other（1）**：power-analysis——两臂实验 sizing+preregistration，Monte-Carlo 求目标功效的最小 n [E-024]。

**Showcase（9 个真实运行存档）**：data-analysis、ml-autoresearch、optimize-loop×2（refactor+sql）、power-analysis、red-team、research-proposal、scientific-figure、tournament-autoresearch——各含 ledger.tsv/results.tsv + RESULT.md [E-025]。

## 4. 架构

**实际（源码证实）**：
- 无运行时架构——宿主 agent 是引擎；每个 loop 是自包含文件夹（安装即 `cp -r` 隔离复制，**运行时文件夹外之物不可用**：禁 `../`、禁链接 docs/）[E-026]
- 技能文件夹布局硬约束：恰好一个顶层文件 `SKILL.md` + 恰好五个子目录 `tools/ roles/ schemas/ rubrics/ examples/`（无 README）[E-027]
- SKILL.md 正文结构约定：Title→Overview→When to use→Setup→Loop（可复制 `- [ ]` checklist）→Ledger→Constraints→(Stops)；<~500 行；引用一层深（防嵌套引用被 partial-read 漏读）[E-028]
- frontmatter 契约：`name`==文件夹名（spec 强制）、`description` ≤1024 第三人称以 `Use when…` 开头带负触发器、`metadata.version`、可选 `compatibility` [E-029]
- 共享机制（source 证实）：① 绑定协议——`loop.run.yaml` 存在则加载跳过，否则 Claude Code 用 AskUserQuestion 推断+推荐、其他宿主引号逐项问，写盘确认后才建文件 [E-030]；② literature-search 作为 sibling skill 被 research loops 一行声明调用（`<lit>`=python3 …/lit_search.py），缺席降级 WebSearch/WebFetch [E-031]；③ keys.env 共享密钥约定（见 §11）[E-032]
- 插件封装：`.claude-plugin/plugin.json`（name=agent-loops, skills=./loops/）+ `marketplace.json` → `/plugin marketplace add gaasher/agent-loop-skills` 命名空间安装为 `agent-loops:<name>` [E-002]
- 迭代策略双模：`branches`（每 keep 一次 git commit）或 `snapshots`（每轮 iter<N>/ 文件夹拷贝，脏树更安全）[E-033]

**推导（文档声称，未逐宿主实测）**：~30 宿主可安装（Agent Skills 开放标准宣称）；Claude Agent SDK 亦支持子代理派发（引官方文档，未本地验证）[E-016]。

## 5. 源码分析

**技术栈**：纯 Markdown 技能（产品本体）+ stdlib-only Python 3.9+ 工具脚本；`requires-python = ">=3.9"`（3.9-safe 写法：无 match、无 `X|Y` unions，ast.Match 用 getattr 防护）[E-004][E-034]；dev 依赖仅 ruff；uv 仅作本地开发环境（`package = false`）。

**带职责目录树**（2 级）：
```
Agent-Loop-Skills/
├── loops/                  # 25 个自包含可安装技能，每文件夹一个 loop
│   ├── <loop>/SKILL.md     # 程序本体（编排指令+绑定表+ledger 格式+约束）
│   ├── <loop>/tools/*.py   # 确定性信号工具（stdlib，见下）
│   ├── <loop>/roles/*.md   # 多角色子代理提示（Judge/Mutator/Engineer/QA…）
│   ├── <loop>/schemas/*.json # 结构化输出 JSON Schema（draft-07）
│   ├── <loop>/rubrics/*.md # 评分 rubric
│   ├── <loop>/examples/*.yaml # run.example.yaml 绑定示例
│   └── literature-search/tools/lit/ # 共享文献 CLI 包（cli/http/keys/normalize/sources×5）
├── showcase/               # 9 组真实运行存档（ledger + 结果 + 进度图）
├── docs/                   # authoring 规则/兼容矩阵/api-keys/快速上手（不随技能安装）
├── assets/                 # 生成图（tournament 曲线）
└── .claude-plugin/         # 插件/市场清单
```

**Python 工具清单（16 文件 / ~1,922 行，全部 stdlib）** [E-035]：
| 工具 | 行数 | 职责（已抽查实现） |
|---|---|---|
| optimize-loop/tools/metrics.py | 139 | AST 环路复杂度+max_nesting+loc，JSON 输出；解析错误→非零退出（防幽灵优化）|
| optimize-loop/tools/bench.py | 106 | SQLite 基准：临时副本上跑（--setup DDL 不污染种子库），median over repeat（1 次 warm-up 不计时），**sha256 行多重集指纹**（排序后哈希，行序不敏感，ORDER BY 需单独 eyeball）|
| red-team/tools/harness.py | 95 | target vs oracle 双命令跑候选输入，分歧记 bypass/overblock，按 class 去重，输出 new_classes |
| power-analysis/tools/power_sim.py | 100 | Monte-Carlo 功效模拟（two-sample-mean/two-proportion，NormalDist.inv_cdf，小 n<20 稍乐观已注明）|
| blue-team/tools/ingest.py+verify.py | 117+219 | 失败清单归一化 + oracle/tests 双模式验证 |
| swe-loop/tools/quality_check.py | 197 | 质量阈值检查（comment block/行长/func loc/nesting/file loc）|
| plan-loop/tools/validate_plan.py | 210 | tasks.json 结构校验 |
| literature-search/tools/lit/* | 822 | cli(161)+http(200)+keys(136)+normalize(105)+sources/{arxiv,bgpt,openalex,semantic_scholar,sonar} |
| showcase/plot_progress.py | 117 | ledger 进度绘图 |

**核心机制解剖（3 条，行号实读）**：

1. **tournament-autoresearch 锦标赛-自校准循环**（loops/tournament-autoresearch/SKILL.md:84-132 + roles/Judge.md）[E-036]：
   - 每迭代 10 步：State→Tournament（Judge 视角：spawn `<n>` ResearchAgent→按 `rubric.active.md` 批评打分→refine `<refine_rounds>` 轮→选 rank==1）→Snapshot/apply→Analysis plan（含败者 idea 的分析步骤+≥1 未测维度）→Run（redirect 不 tee）→Analyse（执行 plan 每行+检验 winner prediction）→Log（results.tsv 行+calibration.tsv realized delta+hit）→Keep/revert→Self-calibrate。
   - Judge 决策算法（roles/Judge.md:1-33）：**gate**（无 testable prediction 直接拒）→**pointwise 0-5 三轴（grounding/impact/feasibility）仅作学习信号不作排名**→**de-biased pairwise（每对双序比较，只保留一致判定——杀位置偏差）**按当前权重计票得 rank→选唯一 rank1（禁止合并 idea）。verdict.schema.json 强制结构（idea_id/scores/rank/decision select|reject/critique）[E-037]。
   - 自校准：calibration.tsv 记 predicted direction/magnitude/confidence vs realized delta+hit；judge_lessons.md 逐轮 1-3 条；rubric.active.md 有界权重微调（floor 0.1，renormalize），**只改工作副本永不改 shipped rubric** [E-038]。
2. **verification gate 判定**（loops/karpathy/SKILL.md:89-98 + loops/optimize-loop/SKILL.md:66-103）[E-039]：
   - karpathy 8 步 checklist：metric improved→keep commit；equal/worse→`git reset` 回滚；crash→小错修、根本坏则记 crash 跳过。固定 budget（epochs/time）+ 2×budget 硬杀。simplicity criterion：等指标更简代码也算 keep。
   - optimize-loop 双信号：gate（tests exit 0 / hash==baseline）**必须过**且 metric（complexity 三元组字典序 / median_ms 带 ≥3% 噪声余量）**必须降**才 keep；plateau 计数每轮无新 best 即+1，keep 清零；停止时恢复到 best 迭代。约束明示「A green gate after a behaviour change means the gate is too weak, not that the change is safe」。
   - 防 reward hacking：两条 loop 均明令禁改 ground truth（eval harness/tests/db/bench.py）——「editing what measures you to move the number defeats the loop」[E-040]。
3. **swe-loop Engineer⇄QA 不相交写权限**（loops/swe-loop/SKILL.md:92-111,156-168）[E-041]：Engineer 只写 source、QA 只写 tests——「the producer can't weaken the tests it's judged by, and the critic can't patch the source to make a test pass. A change that crosses scopes is a hard gate failure」。外循环按 tasks.json 拓扑序逐任务，内循环 Engineer→QA 至 verdict.pass 或 task_budget=6/patience=2；blocked 任务记 open_question 停线不建后续；PR 三模式（stacked 默认每任务一 PR 链式 base / single / none）。

## 6. 数据与接口

- **Run ledger 格式**：TSV、append-only、自由文本禁逗号；每 loop 自定义列。karpathy：`commit/<metric>/memory_gb/status/description`，status∈{keep,discard,crash}；tournament 三台账 results.tsv + calibration.tsv（9 列预测 vs 实现）+ judge_lessons.md；optimize code：`iter/complexity/max_nesting/loc/status`；swe-loop：`iter/task/phase/tests/quality/pass/note`，phase∈{baseline,engineer,qa,keep,blocked}；停止时报告 **best 迭代而非最后** [E-042][E-043]。
- **反馈信号类型清单**（跨 25 loop 归纳）：tests exit 0｜单标量 metric grep｜metric delta｜复杂度三元组字典序｜median_ms+sha256 hash｜新 failure class 数（dry）｜rubric 分数阈值（0-100/1-5）｜ScholarEval grade｜peer-review 分｜功效 power｜矩阵饱和增量｜judge hit-rate｜契约检查违规数 [E-044]。
- **终止条件表达**：budget（默认 8）/plateau patience（默认 3）/threshold/loop-until-dry/NEVER STOP 三 loop（见 §12 风险）[E-045]。
- **对外接口**：① Agent Skills frontmatter（宿主按 description 决定加载）；② tools/*.py CLI（argv 进 JSON stdout 出，错误非零退出）；③ `loop.run.yaml` 绑定文件（examples/run.example.yaml 为格式参考，setup 后落盘 `<sandbox_root>/loop.run.yaml`）；④ verdict/idea/change 等 schemas/*.json（draft-07，subagent 返回值强制校验）[E-046][E-037]。

## 7. AI 能力

- **宿主假设**：任何 Agent Skills 标准宿主可安装运行单角色 loop；多角色真隔离**仅 Claude Code 验证**。兼容矩阵（docs/compatibility.md:13-24）：Claude Code ✅/✅（verified here）；Claude Agent SDK ✅/✅（引官方文档）；Codex CLI、Cursor ✅/➖inline；Hermes/Antigravity/Pi/OpenClaw/NemoClaw ✅*(reported)*（未验证）[E-016]。
- **为何子代理只有 Claude Code**（compatibility.md:26-43，精确理由）：阻碍不是「能否 spawn」而是其他宿主要求子代理**预注册**/显式用户动作，loop 需要**运行时把任意 role 文件交给子代理**——Codex 只 spawn 预定义 TOML（引 openai/codex#23496）、Cursor 主代理只委派预注册子代理。宿主检测法：`AskUserQuestion`/Task tool 是否可用→Claude Code [E-047]。
- **Judge 用模型自身**：role 文件是给宿主模型采纳的提示，校准靠 predicted-vs-realized 台账机制而非外部模型；scientific-writer 用「fresh, independent peer_reviewer」降低同上下文偏置 [E-038][E-048]。
- **文献能力**：共享 lit CLI 接 5 源（Semantic Scholar/arXiv 必备，OpenAlex/Sonar/bgpt 可选），无 key 逐级降级至内置 WebSearch [E-031][E-032]。

## 8. 部署与运维

- 安装 4 途：① Claude Code 插件市场（`/plugin marketplace add gaasher/agent-loop-skills` → `/plugin install agent-loops@agent-loop-skills`）；② `npx skills add`（自动探测宿主目录）；③ `gh skill install --agent <host>`（支持 --pin/--update）；④ 手动 `cp -r loops/* ~/.claude/skills/`（或 `~/.agents/skills/` 跨工具）[E-049]。
- 升级：重装或 `gh skill update`；README 建议需要稳定时 pin 版本（experimental）[E-018]。
- 可观测性：ledger.tsv/sandbox 产物为第一等输出；showcase/plot_progress.py 可视化进度；安装形态无 daemon/无服务——完全寄生宿主进程 [E-043][E-050]。
- 运行成本：loop 多模型调用（README 明示 cost & latency 限制，建议低 budget 起步）；文献/ask/bgpt 有免费档但 Sonar 走 OpenRouter 付费、bgpt 50 条后 $0.02/条 [E-015][E-032]。

## 9. 测试与质量

- **无 CI**：`.github/` 仅 CODEOWNERS，无 workflows。⚠️ 与 CONTRIBUTING.md「CI / checks should be green (layout, JSON/Python validity)」表述冲突——仓内无任何 CI 配置支撑该句 [E-051]。
- **无 tests/ 目录、无单测**。质量策略是「eval-driven, Sonnet-run」：每 loop 配 `sandbox/` 测试案例（小产物+预解析绑定+ground-truth 信号，≤10 分钟/3-5 迭代），用 Sonnet 子代理真跑并从观察迭代——**但 sandbox/ 是 gitignored、不入库**；roadmap 中「Per-loop sandbox/ eval cases committed for every loop」仍未勾选 [E-052][E-053]。
- **Showcase 可复核性**：台账数据存在且内部自洽——tournament results.tsv 11 迭代 7 keep/4 discard 与 README「7 of 11 kept, reverted all 4」吻合，逐轮 analysis_summary 含梯度/激活细节与预测偏差记录；sql ledger 1131.754→1.055ms 与宣称一致 [E-054][E-055]。**但「real Sonnet runs」的 provenance（确为真实模型运行而非人工编写）无法在仓内独立核实**——状态 partial。

## 10. Benchmark 资产（official 口径，未实测）

| 案例 | 宣称结果 | 口径 |
|---|---|---|
| tournament-autoresearch | CIFAR-10 SmallCNN 5-epoch 预算（Apple MPS 笔记本 GPU）：val_acc **0.734→0.798**，11 迭代 7 keep、4 回归全回滚，judge hit-rate 可从台账复算 | official（自报，self-consistent ledger）[E-054] |
| optimize-loop sql | SQLite 1131.754ms→**1.055ms（~1073×）**，每 keep 迭代结果集 hash 与基线一致 | official [E-055] |
| optimize-loop refactor | complexity 23→15、nesting 7→3、13/13 tests 绿 | official [E-003] |
| research-proposal | ScholarEval grade 45→84（soundness 2→4、contribution 1→4），5 轮 | official [E-003] |
| scientific-figure | 同 brief 有无 loop 对照：单次调用 y 轴截断 50%+非论文数字；loop 版逐值核验 arXiv、标记 GoogLeNet 借用 top-1，80→96 PASS | official [E-003] |
| red-team | 对朴素内容过滤器找齐 **全部 5 个预埋弱点**（大小写/leetspeak/空格/同义/过杀），39 bypass+6 over-block | official [E-003] |
| power-analysis | Monte-Carlo 解 n=100/组@80% 功效，修 6 处效度缺陷，产出完整 preregistration | official [E-003] |
| data-analysis | 3 真实 finding+2 正确驳斥，效应量与 ground truth 吻合（Cohen's d=2.13；RR=4.0），发现混淆后**自行反转**一个貌似正确的 claim | official [E-003] |

无标准化 benchmark、无与竞品对比、无样本量声明之外的统计口径——全部为单次演示运行。

## 11. 安全

- **失控防护**：verification gate（客观信号决定每步）+ 显式终止（阈值/plateau/dry/budget）+ 可回滚（branches/snapshots 双策略）[E-015][E-033]。⚠️ 例外：karpathy/ml-autoresearch/exploratory/dueling 为 NEVER STOP 设计，无内建预算终止，依赖人工中断（见 §12）[E-039]。
- **防 reward hacking**：read-only ground truth 约束（禁改 eval harness/tests/门工具）；swe-loop produce/critic 写权限不相交；Judge 只改 rubric 工作副本 [E-040][E-041][E-038]。
- **授权边界**：red/blue/purple 组明示「authorized testing only」/「not for attacking a system the user is not authorized to test」[E-023]。
- **密钥卫生**：keys.env 单项目共享、gitignored、0600；真实 OS 环境变量优先；skill 只读 presence-as-booleans **永不读值**，密钥不进对话；`--init` 只追加不覆盖 [E-032]。
- **沙箱自包含**：`<sandbox_root>/` 禁 `../` 逃逸；skills 禁运行时链 docs/ [E-026]。

## 12. 优缺点与风险

**优点（证据支撑）**：
1. 教科书级 loop 方法论沉淀——239 行 authoring rubric 把五要素/绑定协议/渐进披露/反模式写成可检查清单，对任何「循环设计」工作可直接复用 [E-014]。
2. 零依赖极致可移植：stdlib-only Python + 纯 Markdown，`cp -r` 即装，任何有 shell 的宿主可用 [E-004][E-026]。
3. 信号工程真实丰富：13 类反馈信号、9 个自洽 showcase 台账、工具实现质量高（指纹基准/AST 复杂度/去重干燥终止均有防作弊细节）[E-044][E-035]。
4. spawn-or-degrade 兼容策略诚实且理由精确（预注册子代理限制的宿主级分析）[E-047]。
5. 自校准 judge（predicted-vs-realized + 有界 rubric 微调）是六候选中少见的「评审器自己被评测」机制 [E-036]。

**风险/限制**：
1. **停更+bus factor 1**：121 commits 单人 16 天冲刺（2026-06），其后 6 个月零提交；作者自述 experimental/expect breaking changes [E-008][E-010][E-018]。
2. **质量保障缺口**：无 CI、无入库测试；sandbox eval cases 未交付（roadmap 未完成项），CONTRIBUTING 的「CI green」表述与仓内现实冲突 [E-051][E-052]。
3. **NEVER STOP 与卖点部分自相矛盾**：README 卖点含「an explicit termination condition ends it」，但 4 个 autoresearch loop 明示 loop forever 仅靠人工中断——「无人监督旋转」风险在其主推场景并未被终止条件兜住 [E-039][E-045]。
4. **真隔离仅一家宿主**：多角色 loop 离开 Claude Code 退化 inline 串行（正确但慢且无上下文隔离）；Roadmap 的宿主适配器未实现 [E-016][E-053]。
5. showcase provenance 不可独立核实（partial）；非确定性输出明示无正确性保证 [E-054][E-015]。

## 13. 证据登记表

| ID | 主张 | 来源 | 等级 | 状态 |
|---|---|---|---|---|
| E-001 | 仓库名 agent-loop-skills | README.md:3 | B | verified |
| E-002 | 插件名 agent-loops、skills=./loops/、命名空间安装 | .claude-plugin/plugin.json; marketplace.json | A | verified |
| E-003 | 定位/五要素调用绑定/showcase 数字（SQL 1073×、复杂度 23→15、ScholarEval 45→84、figure 80→96、red-team 5 弱点、power n=100、data 3+2） | README.md:5-9,46-49,128-146 | B | verified（宣称原文）；宣称背后运行 provenance=partial |
| E-004 | pyproject v0.1.0、requires-python>=3.9、dependencies=[]、package=false、stdlib-only 设计自述 | pyproject.toml:1-31 | A | verified |
| E-005 | 层级判定依据（skill 集合非包） | pyproject.toml:12-14,27-29 | A | verified |
| E-006 | MIT License 全文、版权人 Gabriel Asher 2026 | LICENSE:1-21 | A | verified |
| E-007 | 全部 loop metadata.version=0.1.0；experimental 状态徽标与「expect breaking changes」 | loops/*/SKILL.md frontmatter；README.md:13,262-263 | A/B | verified |
| E-008 | 121 commits；gaasher 83+Gabriel Asher 38 | git shortlog -sn | A | verified |
| E-009 | 提交窗口 2026-06-14～06-30（16 天） | git log 首末 %ci | A | verified |
| E-010 | 全部 121 commits 在 2026-06 单月；此后零提交（统计日 2026-12-31） | git log %ci 按月计数 | A | verified |
| E-011 | 153 文件；25 loops；9 showcase；工具 16 文件/1922 行 | find 统计；wc -l | A | verified |
| E-012 | 非目标：人工监督 loop/非运行时/非领域穷举 | README.md:270-272 | B | verified |
| E-013 | loop-as-skill 两大思想碰撞叙事（Skills 标准~30 宿主/Karpathy 700 实验/Ralph bash loop） | README.md:34-49 | B | verified（叙事）；外链事实未核（C/D 级线索） |
| E-014 | 五要素模型与 authoring rubric 全文 | docs/skill-authoring-rules.md:28-37 及全篇 | B | verified |
| E-015 | 90% 单步→5 步链 ~40% 失败；verification-gated 定义；cost/latency 限制 | README.md:51-55,265-268 | B | verified（自述算术正确：0.9^5≈0.59） |
| E-016 | spawn-or-degrade 定义；兼容矩阵（Claude Code verified、SDK 文档级、Codex/Cursor inline、其余 reported） | docs/compatibility.md:13-24,45-56 | B | verified（文档口径） |
| E-017 | 环境三层契约（stdlib tools/用户 run_cmd/同意式 pin 安装） | docs/skill-authoring-rules.md:181-194 | B | verified |
| E-018 | 安装 4 途与 pin 建议 | README.md:79-107,263 | B | verified |
| E-019 | Autoresearch 组 6 loop 的机制/信号/终止（各 SKILL.md frontmatter+正文） | loops/{karpathy,ml-autoresearch,exploratory-autoresearch,tournament-autoresearch,dueling-autoresearch,alpha-evolve}/SKILL.md | A | verified（karpathy/tournament 全文精读，其余 frontmatter+README 表核verified） |
| E-020 | Literature&writing 组 7 项机制 | loops/{literature-search,literature-survey,research-question,hypothesis-gen,research-proposal,scientific-writer,scientific-figure}/SKILL.md frontmatter | A | verified |
| E-021 | Data 组 4 项机制 | loops/{data-analysis,anomaly-investigation,claim-verify,tabular-cleanup}/SKILL.md frontmatter | A | verified |
| E-022 | Code&optimization 组 4 项机制 | loops/{optimize-loop(全文),prompt-optimize,plan-loop,swe-loop(全文)}/SKILL.md | A | verified |
| E-023 | Security 组 3 项机制与授权边界措辞 | loops/{red-team,blue-team,purple-team}/SKILL.md frontmatter | A | verified |
| E-024 | power-analysis 机制与两臂限定 | loops/power-analysis/SKILL.md frontmatter | A | verified |
| E-025 | 9 个 showcase 存档存在（ledger+结果） | find showcase/ 文件清单 | A | verified |
| E-026 | 安装即隔离复制；禁 ../、禁 docs/ 链接；沙箱自包含 | docs/skill-authoring-rules.md:40-53；SKILL.md 约束节 | B/A | verified |
| E-027 | 一顶层文件+五子目录布局 | docs/skill-authoring-rules.md:45-53 | B | verified |
| E-028 | SKILL.md 正文结构约定与 <500 行/一层引用规则 | docs/skill-authoring-rules.md:82-99 | B | verified |
| E-029 | frontmatter 契约（name==folder、description≤1024 Use when、metadata.version） | docs/skill-authoring-rules.md:55-80 | B | verified |
| E-030 | 绑定协议（loop.run.yaml/AskUserQuestion 推断/引号询问） | docs/skill-authoring-rules.md:101-122；tournament SKILL.md:44-53 | A/B | verified |
| E-031 | literature-search sibling 调用与降级 | README.md:105-107；skill-authoring-rules.md:120-122 | B | verified |
| E-032 | keys.env 约定全文（0600/gitignored/booleans/追加式） | docs/api-keys.md；loops/literature-search/tools/lit/keys.py:1-50 | A/B | verified |
| E-033 | branches/snapshots 双迭代策略 | loops/karpathy/SKILL.md:35-40；tournament SKILL.md:62-70 | A | verified |
| E-034 | 3.9-safe 写法（ast.Match getattr 防护） | loops/optimize-loop/tools/metrics.py:23-24 | A | verified |
| E-035 | 16 个 Python 工具清单与行数；metrics.py/bench.py/harness.py/power_sim.py/keys.py 实现抽查 | wc -l；各文件源码 | A | verified（抽查 5 个全文，其余行数+docstring） |
| E-036 | tournament 10 步迭代与 Judge 决策算法（gate/pointwise 学习信号/de-biased pairwise 双序/select rank1 禁合并） | loops/tournament-autoresearch/SKILL.md:84-132；roles/Judge.md 全文 | A | verified |
| E-037 | verdict.schema.json 结构（draft-07；scores 仅学习信号、rank 由 pairwise 定） | loops/tournament-autoresearch/schemas/verdict.schema.json | A | verified |
| E-038 | 自校准机制（calibration.tsv/judge_lessons.md/rubric.active.md 有界微调 floor0.1/只改工作副本） | tournament SKILL.md:138-173；roles/Judge.md 自校准节 | A | verified |
| E-039 | karpathy 8 步 gate 判定与 NEVER STOP；optimize-loop gate+metric 双信号与 plateau 计数 | loops/karpathy/SKILL.md:89-98,142-148；loops/optimize-loop/SKILL.md:66-103 | A | verified |
| E-040 | 禁改 ground truth 约束原文 | loops/optimize-loop/SKILL.md:128-130；karpathy SKILL.md:134-141 | A | verified |
| E-041 | swe-loop 不相交写权限与 stacked PR/ blocked 停线 | loops/swe-loop/SKILL.md:92-137,156-168 | A | verified |
| E-042 | 各 loop ledger 列定义与 best-not-last 报告规则 | karpathy:120-132；tournament:138-173；optimize:105-125；swe-loop:139-154 | A | verified |
| E-043 | ledger.tsv TSV/append-only/禁逗号约定 | docs/skill-authoring-rules.md:174-179 | B | verified |
| E-044 | 13 类反馈信号归纳（从 25 loop frontmatter+正文） | loops/* 聚合 | A | verified（归纳口径） |
| E-045 | 终止条件五型；budget 默认 8、patience 默认 3（optimize-loop 绑定表） | optimize-loop SKILL.md:57-59；各 loop Stops 节 | A | verified |
| E-046 | run.example.yaml 格式与 schemas 用途规则 | tournament examples/run.example.yaml；skill-authoring-rules.md:124-134 | A/B | verified |
| E-047 | 子代理仅 Claude Code 的宿主级精确理由（Codex TOML 预注册引 openai/codex#23496、Cursor 预注册委派） | docs/compatibility.md:26-43 | B | verified（文档口径；外链 issue 未访问） |
| E-048 | scientific-writer 独立 peer_reviewer+honesty guardrails | loops/scientific-writer/SKILL.md frontmatter | A | verified |
| E-049 | 4 种安装途径命令原文 | README.md:79-103 | B | verified |
| E-050 | 无 daemon/寄生宿主形态（仓内无服务代码）；plot_progress.py | find/文件清单；showcase/plot_progress.py | A | verified |
| E-051 | 无 CI（.github 仅 CODEOWNERS）vs CONTRIBUTING「CI / checks should be green」**冲突** | ls .github/；CONTRIBUTING.md PR workflow 节 | A | **conflicted**（表述与现实不符，记入报告） |
| E-052 | sandbox eval-driven 测试策略；sandbox gitignored 不入库 | docs/skill-authoring-rules.md:203-211,53 | B | verified |
| E-053 | roadmap 未完成项（per-loop sandbox 提交、宿主子代理适配器、更多领域） | README.md:245-258 | B | verified |
| E-054 | tournament ledger 内部自洽：11 迭代 7 keep/4 discard、0.734→0.798、逐轮预测偏差记录 | showcase/tournament-autoresearch/results.tsv 全文 vs README.md:114-119 | A | verified（自洽）；真实运行 provenance=partial |
| E-055 | sql ledger 1131.754→1.055ms 与宣称一致；hash_ok 全 yes（除 baseline） | showcase/optimize-loop/sql.ledger.tsv vs README.md:139 | A | verified（自洽）；provenance=partial |

---

## 附：与其他候选的接口提示（供横评矩阵用）

- 可复算性亮点：judge selection hit-rate、SQL speedup、complexity triple 均可从台账复算——六候选中「信号可复算」维度预计得分高。
- 硬门槛：MIT ✅；无隐私/数据驻留问题（本地运行、密钥不外传）✅；安全=人工监督定位+授权边界明示 ✅（NEVER STOP loops 需在风险节标注）。
- 层级：技能包/方法论库——与产品/平台/框架层不混排排名，横评矩阵中按「loop 设计资产」口径比较。
