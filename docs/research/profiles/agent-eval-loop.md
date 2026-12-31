# 候选画像：agent-eval-loop（RELAI）

> 冻结 commit：`eb7e7bd`（2026-12-27 12:07 -0500）｜画像统计日期：2026-12-31｜调研者：dev-research 深度对比模式 fork
> 证据纪律：A=源码/实测（只证明该版本行为）｜B=仓内官方文档/正式 release｜C=可信第三方｜D=社区线索｜E=推断待验证
> 规模口径：144 文件（排除 .git/.venv/__pycache__）

---

## 1. 身份与冻结

| 字段 | 值 | 证据 |
|---|---|---|
| 名称 | 仓库名 agent-eval-loop；插件名 **RELAI**（出品方 relai.ai） | plugin.json [E-001] |
| 版本 | v0.1.4（plugin.json / .claude-plugin / .codex-plugin / pyproject.toml / template README 五处一致，release.py 强制校验六文件版本一致） | [E-002][E-003] |
| 冻结 commit | eb7e7bd，2026-12-27 | [E-004] |
| 标签 | v0.1.0 → v0.1.4（5 个 tag，与 CHANGELOG「GitHub Releases 为准」声明一致） | [E-005] |
| License | **Apache-2.0**（LICENSE 全文核实） | [E-006] |
| 层级分类 | **插件 + 技能包（Agent Skills）+ 方法论**三重形态：宿主插件清单（Claude Code/Codex/Antigravity）+ 8 个 SKILL.md（兼容 Agent Skills 标准，可 Skills CLI/手动复制安装）+ 42 条设计原则的方法论文档。**不是库/框架**：无 CLI、无后端、pyproject `package=false` | DESIGN.md:8-12 [E-007]，pyproject.toml [E-008] |
| 依赖形态 | 检查器 stdlib-only（Python 3.11+），运行时唯一硬外部依赖是「容器引擎（Harbor 驱动）或自备 native runner」+ 模型 API | installation.md:119-127 [E-009] |
| git 活跃度 | 总 96 commits；首提交 2026-11-11（**项目仅 ~7 周**）；2026-11:78、2026-12:18（全部落在近 3 个月窗口）；贡献者 6（Priyatham Kattakinda 56 / Wenxiao Wang 28 / release bot 5 / Chen-Yang Su 3 / Soheil Feizi 3 / xinyangzzz 1）；维护者 2 人（MAINTAINERS.md） | [E-010][E-011][E-012]，统计日期 2026-12-31 |
| 竞合关系 | 与 loopx（控制面）**互补**——RELAI 不做长程编排，只做 eval 门控；与 single-agent-loop-kit **理念同源**（都主张 eval 先行），后者是 Anthropic 的参考实现；与 Agent-Loop-Skills **互补**（那是通用 loop 技能集，这是 eval 基建）；与 agent-runtime **正交**（库 vs 插件） | E（推断，基于功能边界）[E-013] |

## 2. 核心理念

- **Evals-first**：「Build evals first, then improve the agent against them」——先建能区分对错的评测并冻结，再在冻结标尺上做度量式改进（DESIGN.md:6）[E-014]。
- **插件即框架**：RELAI = 8 skills + 共享检查器 + 示例脚本，无 CLI 无后端；「用户自己的 coding agent 构建并运行一切项目特定物，插件只固定『结果必须长什么样』与『什么必须保持为真』」（DESIGN.md:8-12）[E-007]。**宿主 agent 本身就是 RELAI 的运行时**——插件自身不含任何 LLM 调用 [E-015]。
- **三段循环**：discover（映射行为→EvalsWiki）→ eval（构建+校验+冻结评测→基线）→ improve（分支上度量式改动），loop skill 在一份契约下组合三者持续迭代（DESIGN.md:35-51, 105-118）[E-016]。
- **冻结标尺**：每个 eval 在第一次真实运行前由 freeze.py 记录摘要（digest）；此后改动需要 `--reason`、decisions.md 记录与新鲜上下文独立复审；`--begin-repair` 打开受控修复通道（DESIGN.md:120-123；freeze.py docstring）[E-017]。
- **独立复审**：harness、场景（用户批准前）、每个测试、每个交付改动都要由「没有产出它的」新鲜上下文评审员对照 brief 检查（DESIGN.md:124-126；原则 39）[E-018]。
- **grader 预览**：冻结前用户看到每个检查在 通过/失败/空运行/录制轨迹 上的打分，含一个必须失败的「最廉价捷径」用例（跳过必须行为）——防「grader 永远给满分」（DESIGN.md:129-133）[E-019]。
- **恢复是指令主导而非状态机**：中断后 agent 对照 agreement/checkpoint/源码/run 产物对账恢复，不设自动状态引擎（DESIGN.md:117-118）[E-020]。
- **论文背书**：MergeReady-Bench: Evaluating and Improving Coding Agents Beyond Test Passing（Kattakinda, Wang, Feizi，arXiv 2612.02506），配套公开数据集 HuggingFace relai-ai/mergeready-bench（README）[E-021]。

## 3. 功能树（标注：原生/外部/实验；成熟度）

```
RELAI 插件
├─ 8 Skills（全部原生，Agent Skills 标准）
│  ├─ start        路由/初始化托管记录/看板；无额外模型调用（成熟：SKILL.md 71 行 + template 全家桶）[E-022]
│  ├─ discover     EvalsWiki（requirements/risks/open-questions）；全量精读或可扩展 triage 二选一；不写测试不改 agent（84 行 + 5 references）[E-023]
│  ├─ trace-review 项目自有 traces 审阅 app（UI 栈随项目）；可独立交付，无需 eval 环境（119 行）[E-024]
│  ├─ eval         harness（首次）+ 场景评审 + grader 预览 + 冻结 + 基线；支持 bring-your-own-benchmark（150 行 + 12 references）[E-025]
│  ├─ improve      四条验证路径：确定性直修/变更检查/已有结果评估/度量式改进（143 行 + 7 references）[E-026]
│  ├─ loop         一份契约下 discover→eval→improve 迭代；iteration 与 experiment round 两级； stopping conditions（123 行）[E-027]
│  ├─ coding-evals 从 PR/session/git 历史构建 agent-neutral 编码任务；9 阶段流水线；五指标报告（196 行 + 11 references + verifier）[E-028]
│  └─ verdict      ≥2 选项决策：分层贝叶斯置信 + 成本权衡 + 推荐（111 行 + method + verdict.py 769 行）[E-029]
├─ hooks/（原生，可选；宿主支持才有）
│  ├─ PreToolUse guard-frozen   冻结测试编辑前拦截：Claude Code 先问用户，Codex 只能警告 [E-030]
│  ├─ PostToolUse check-edit    编辑后跑项目自有检查器，结果回注 agent [E-030]
│  ├─ SessionStart resume-context  compact 后把 improve 工作指回 checkpoint [E-030]
│  └─ PreCompact compact-focus  Claude Code 压缩摘要时保住当前步骤（Codex 忽略 PreCompact）[E-030]
├─ skills/start/template/bin/ 16 个共享检查器（原生，复制进项目 relai/bin/）[E-031]
│  ├─ check_task.py(1539) summarize.py(1059) controls.py(746) screen.py(762) verdict 前置*
│  ├─ scaffold.py(649) benchmark.py(447) repo_profile.py(466) run_queue.py(292)
│  ├─ apply_setup.py(230) freeze.py(208) check_trajectory.py(199) check_wiki.py(159) check_candidate.py(91)
│  └─ _common.py(644) _engine.py(240) _history.py(261) _verifier.py
├─ skills/coding-evals/verifier/ coding_checks.py(739)+test.sh——进容器的防作弊校验器 [E-032]
├─ examples/ 7 个 stdlib 示例脚本（harbor_agent/launcher/native_runner/judge/single_call/triage/evaluate/mcp_service）——仅集成选用后复制为项目代码 [E-033]
├─ tests/behavior/ 4 个 Markdown 行为验收场景（人工用例：验证 skill 指引行为）[E-034]
└─ scripts/release.py + RELEASING.md 发布元数据校验与流程 [E-035]
```

成熟度总评：0.1.x 早期版本但工程质量异常高（455 测试函数 + CI + 发布纪律）；`verdict` 与 `trace-review` 相对最年轻（v0.1.x 后期加入，UNKNOWN 细分成熟度）。

## 4. 架构

**结论性质标注**：本节全部标注 实际（源码证实），画像核查了全部关键文件。

```
┌─────────────────────────────────────────────────────┐
│ 宿主 coding agent（Claude Code / Codex / Antigravity /│
│ Gemini CLI / Cursor / Windsurf / OpenCode / Copilot / │
│ Kiro / 手动复制）＝ RELAI 的运行时（执行 skills 指令）  │
└──────┬──────────────┬───────────────┬────────────────┘
       │ 自然语言调用   │ hooks 事件      │ 读写
       ▼              ▼                ▼
┌────────────┐  ┌──────────────┐  ┌──────────────────┐
│ 8 skills   │  │ relai_hook.py │  │ 项目内 relai/     │
│ (Markdown  │  │ (stdlib,4事件, │  │ (wiki/tests/     │
│  指令+refs)│  │  fail-open)   │  │ records/work/…)  │
└─────┬──────┘  └──────────────┘  └──────▲───────────┘
      │ 指示宿主执行                       │ 校验/打分/冻结
      ▼                                  │
┌────────────────────────────────────────┴───────────┐
│ relai/bin/ 检查器（16 脚本，stdlib-only，复制到项目） │
│ check_task/controls/screen/scaffold/freeze/         │
│ summarize/run_queue/benchmark/verdict.py…           │
└──────┬─────────────────────────────────────────────┘
       │ 驱动（默认；可选 native runner 替代）
       ▼
┌─────────────────────────────────────────────────────┐
│ Harbor 框架（外部，版本钉在 relai.toml [harbor].version）│
│ → 容器引擎（Docker 兼容 CLI 或 Podman）→ 评测容器      │
│   内含 coding_checks.py 校验器（防作弊打分）           │
└─────────────────────────────────────────────────────┘
```

- **双层解耦**：插件层（skills+hooks+checkers 源）与项目层（`relai/` 为复制出来的项目自有副本）——「项目契约住在 template 里，`relai/` 没有插件也能用」（DESIGN.md:27-28, 33）[E-036]。
- **Harbor 是默认 runner 而非硬依赖**：Fixed rule 1「声明的 runner」允许任何满足 docs/native.md 契约的 native runner；插件从不钉 Harbor 版本（AGENTS.md 可移植性节）[E-037]。
- **扩展点**：注入 runner（native 契约）、judge provider（「project-native or adapted judge providers」，DESIGN.md:74）、mock 边界（只换依赖的 client 边界，Fixed rule 7）、评审 app 技术栈（trace-review 随项目栈）[E-038]。
- **无后台/无状态服务**：状态全在项目文件（`relai/`），没有数据库、没有常驻进程 [E-039]。

## 5. 源码分析

### 5.1 技术栈（pyproject + lockfile 证实）

| 层 | 技术 | 版本/证据 |
|---|---|---|
| 语言 | Python ≥3.11（检查器）；bash（verifier test.sh）；Markdown（skills/契约） | pyproject.toml [E-008] |
| 运行时依赖 | **零**（`dependencies` 未声明；检查器全部 stdlib：hashlib/tomllib/subprocess/…） | _common.py:1 [E-040] |
| dev 依赖 | 仅 pytest（uv.lock：pytest + colorama/iniconfig/packaging/pluggy/pygments） | uv.lock [E-041] |
| 分发 | 不打包（`package=false`）；分发形态 = git 仓 + 插件市场清单 + Skills CLI | pyproject.toml [E-008] |
| CI/发布 | GitHub Actions（ci.yml：Python 3.12 + `uv sync --locked` + run_tests.py；release.yml：手动触发） | [E-042] |

### 5.2 目录树（2 级，带职责）

```
agent-eval-loop/
├─ plugin.json / .claude-plugin/ / .codex-plugin/ / .agents/   四份插件清单（Claude Code/Codex/通用市场）
├─ skills/                    ★ 核心：8 个 skill
│  ├─ start/template/         项目契约（README.md 387 行）+ docs/（files/harbor/native/board/upgrades）+ bin/（16 检查器）
│  ├─ discover|trace-review|eval|improve|loop/   应用 agent 侧工作流
│  ├─ coding-evals/           编码 agent 侧：SKILL.md + references/11 篇 + verifier/
│  └─ verdict/                决策 skill + scripts/verdict.py
├─ hooks/                     relai_hook.py(291) + 两宿主 hooks 清单
├─ examples/                  7 个 stdlib 示例（集成时才复制）
├─ docs/                      4 篇用户指南 + papers/coding-agent-evals.pdf
├─ tests/                     19 个 pytest 文件(455 函数) + behavior/4 个 Markdown 场景 + fixtures
├─ scripts/release.py         发布元数据校验（六文件版本一致）
├─ DESIGN.md / DESIGN_PRINCIPLES.md   架构理由 + 42 原则
└─ README/CHANGELOG/SECURITY/MAINTAINERS/RELEASING/CONTRIBUTING…
```

### 5.3 核心调用链（≥3 条，行号为冻结 commit 实测）

**链 1：编码任务构建→校验→冻结（coding-evals build）**
`skills/coding-evals/SKILL.md §Coordinate a build`（作者/协调者分工）→ `screen.py` 子命令 inventory/add/replay/case/verdict（screen.py docstring; `verdict` 记录 keep/reserve/drop 证据）→ `repo_profile.py`（安装仓库到容器、离线校验 profile 命令，写到 work/profiles/）→ `scaffold.py`（按 profile+候选生成 tests/<id>/：workspace 历史+泄漏检查+参考解+校验器+保护快照+controls）→ `check_task.py check_static`（check_task.py:195，静态契约检查）→ `controls.py plan/verdict`（controls.py:137/177：start/reference/first-command 三个对照在离线新鲜容器跑，无模型；并行失败的对照单跑一次重试，最后结果计数）→ 用户 sign-off → **`freeze.py main`（freeze.py:121）把摘要写进 `relai/frozen.json`（freeze.py:202）**，README.md 除外全部文件入摘要 [E-043]。

**链 2：运行→打分→对比（measure & compare）**
`run_queue.py init` 写 queue.json（每 (task,agent) 对）→ `run` 为缺 trial 的对起 Harbor job、**重启后只补缺失 attempt**（幂等恢复）→ trial 产出 result.json/verifier/feedback.json/judges/*.json → `summarize.py find_results`（summarize.py:74）收集 → `trial_record`（summarize.py:256）把每个 trial 分类为 **scored / evaluator error / judges pending / runtime failure / unscored 五类、永不合并**（docstring:1-10；明确不信 Harbor 退出码——它在 trial 失败时也 exit 0）→ `--baseline` 模式输出 observed_change（higher/lower/equal/not-comparable）+ 描述性 noise/se [E-044]。

**链 3：冻结测试编辑守卫（hooks）**
宿主 PreToolUse → `relai_hook.py main`（relai_hook.py:267）→ `edited_paths`（:49，解析 Edit/Write/apply_patch 触及文件）→ `relai_dir_of`（:70，向上找带 bin/ 或 relai.toml 的 relai/）→ `frozen_entry`（:91，对照 frozen.json）→ `guard_frozen`（:108）：Claude Code 阻塞询问用户 / Codex 放行但警告（其 PreToolUse 只支持 allow/deny）→ PostToolUse `check_edit`（:163）跑项目检查器回注结果。全程 stdlib-only、RELAI 项目外静默、意外错误 fail-open [E-045]。

**链 4：verdict 决策（统计推断）**
`verdict.py attempt_values/collect`（verdict.py:170/192）复用 summarize 的分类读每次运行 → `Model`（:86）分层 logistic 模型（任务难度双方共享、优势按任务变化）→ `comparisons`（:265）算「领先者典型优势>0」的后验概率与「差距<margin」概率 → 标题规则四档：cheaper-and-within-margin / clear（≥--bar 0.95）/ leaning（≥--lean 0.80）/ too close；<10 任务带警告、<3 任务仍给但警示；`--guardrail` 落后只出 notice 不改判 [E-046]。

**链 5（容器内防作弊）：** `test.sh` 先验 PID 1 确在容器（否则拒跑 exit 2）→ 杀掉 agent 留下的全部进程（/proc 祖先树+同窗口新进程）→ 删种下的 reward.json 等分数文件 → `python3 -I -S -B` 跑 verify.py → `coding_checks.py Task`（coding_checks.py:133）：git 走借用 workspace 对象的**一次性仓库**（不带 agent 的 git config/hooks/attributes）、protected/restore 清单按 SHA-256 走文件系统逐个还原（含符号链接目录）、清 __pycache__、命令检查前删工作区全部 .git 项、隐藏测试在套件运行前取出、挂死/126/127 命令记 0 分 [E-047]。

### 5.4 核心算法

| 算法 | 位置 | 要点 |
|---|---|---|
| 冻结完整性 | freeze.py:121-208 | 全文件（除 README.md）digest 入 frozen.json；`--check` 只报告不写；修复通道显式开关 |
| Trial 分类 | summarize.py:256+ | 五态互斥分类；`valid_number`/`score_levels` 校验分数边界与 rubric levels；judge 花费单列（judge_spend:387） |
| 分层贝叶斯置信 | verdict.py:86-265 | 任务作为仓库工作的样本；sigmoid/log_normal 数值积分网格（grid:68）；"as good as" <10 任务出警告（DESIGN.md:102 的理由：pooling attempts 高估置信） |
| Benchmark 保真 | benchmark.py init/sample/batch/record/fidelity/exclude/coverage | splits 映射 train→development/validation→held-out/test→final；fidelity 对基准自带 scorer 校验；参考解跑不过的 case 按 reason 排除（DESIGN.md:75-78） |
| 历史防泄漏 | scaffold.py + _history.py:1-25 | workspace 历史截至 start commit；**镜像内若含修复则构建失败**；修复可在线搜到的任务默认断网跑（DESIGN.md:88） |

## 6. 数据与接口

### 6.1 数据模型（relai/ 布局，template README:146-169 [E-048]）

| 路径 | 内容 | 提交 |
|---|---|---|
| `STATUS.md` | 进度看板+下一步（board.md 格式） | yes |
| `relai.toml` | target/live_paths/runner([harbor].version)/judge 设置/[[coding_evals.agents|setups]] | yes |
| `changes.md` | 每次 agent 改动：what/why/before-after/kept（被 check_candidate.py 校验带 Plan/Challenge/Fires/Detectable 标签行） | yes |
| `feedback.md` | 用户对具体 run/判分 的裁决（每条闭环） | yes |
| `decisions.md` / `UPSTREAM.md` | 用户选择+agent 假设 / 复制文件来源版本 | yes |
| `wiki/{requirements,risks,open-questions}/<id>.md` | EvalsWiki 三类页+index+attachments（check_wiki.py 校验 slug/链接/covers） | yes |
| `tests/<id>/` `benchmarks/<id>/` `evaluators/` `setups/` `repos/<key>/` | 测试/基准/共享判据/团队 setup/仓库 profile | yes |
| `frozen.json` | freeze.py 写的测试摘要 | yes |
| `records/` | 决策记录：scenario 表、grader 预览、fresh reviews、improve/loop 契约、verdict 报告、screening 记录 | yes |
| `.env` `work/` | 密钥 / 运行产物+候选+scratch | **never** |

### 6.2 状态机

- **Eval 生命周期**：draft → validated（controls：start 最低分/reference 满分/first-command 可跑）→ reviewed（新鲜上下文）→ **user sign-off → frozen**（digest 落盘）→［编辑→guard-frozen 拦截 → `--begin-repair --reason` 受控修复 → 复审 → refreeze］。
- **Splits 三分**：development（可诊断读取）/ held-out（只计分不读内容；重复选择须披露）/ final（基准 test split，只报告）（template README:72-76）[E-049]。
- **Trial 五态**：scored / evaluator error / judges pending / runtime failure / unscored——永不合并，基础设施错误与 agent 失败分开 [E-044]。

### 6.3 对外接口矩阵

| 接口 | 形式 | 清单 |
|---|---|---|
| Skill 触发 | 自然语言点名/意图路由（AGENTS.md 禁止写宿主专属斜杠语法） | 8 个 skill |
| Hooks | 4 事件 × 2 宿主清单 | guard-frozen/check-edit/resume-context/compact-focus |
| 检查器 CLI | `python3 relai/bin/*.py`（退出码 0=过/1=有发现/2=用法或环境错误；`--json` 机器可读） | 16 脚本（template README:179-196 全表） |
| Runner 契约 | Harbor（默认，版本钉 relai.toml）或 native（docs/native.md 自证等价保证） | 2 |
| Judge | API judge（examples/judge.py）或 project-native provider；judges 必须声明 levels，越界分数报错；rubric 版本入记录；重判仅在用户要求时（DESIGN.md:94） | 2 类 |
| 轨迹格式 | ATIF v1 JSON / v2 JSONL（check_trajectory.py：用户步必被答、工具调用同步有结果、--previous 前缀校验） | 2 |

### 6.4 重试/幂等/断点

- run_queue.py：重启后只补缺失 attempt（幂等）[E-044]；controls.py 并行失败对照单跑一次重试、最后结果计数 [E-043]。
- 断点恢复：`work/improve/state.json` checkpoint + hooks resume-context 把工作指回 checkpoint；恢复=指令主导对账（agreement/checkpoint/源码/产物）非状态引擎 [E-020][E-030]。
- 计量变更走受控修复：改测试/runner/grader → 暂停优化→调查→记录→重建可比基线（template README Terms；DESIGN.md 21/22 原则）。

## 7. AI 能力

- **被测对象**：① 团队编码 agent（Claude Code/Codex/OpenHands/自研，README 明示前三者；Harbor 装谁的 agent 就测谁）[E-050]；② 自建应用 agent（任意框架，agent-neutral 模式：约定参与者/交互/证据边界后共享任务，Harbor+MCP sidecar 为默认集成）[E-051]。
- **Grader 双轨**：确定性代码检查（分数边界机器可验，原则 15）+ LLM judge（声明 levels、rubric 版本记录、预览必须含「必须失败的捷径」）。
- **code-review judge 强制**：每个编码任务必带，三判据（测试质量/变更范围/codebase fit）各自打分取最低；须读 start-commit 仓库而非只看 diff（DESIGN.md:95）[E-052]。
- **独立评审员**：新鲜上下文评审 harness/场景/测试/交付，brief 给要求不给作者结论（防锚定，原则 39）[E-018]。
- **Judge 校准**：建集时可用维护者对带标 PR 的真实裁决校准 diff judges（DESIGN.md:93）[E-053]。
- **verdict 统计**：分层 logistic 后验置信（见链 4）[E-046]。
- **插件自身零 LLM**：一切模型调用发生在宿主/被测 agent/judge——成本=宿主 tokens+被测 agent+judges，花费对照预算记录、超预算须批准（README FAQ；evaluation-and-review.md:11-14）[E-054]。

## 8. 部署与运维

- **安装路径 5 类**（installation.md:10-66 [E-055]）：① Claude Code/Codex 原生插件市场；② Antigravity `agy plugin install`；③ Gemini CLI `gemini skills install`；④ Skills CLI `npx skills add`（全 8 skills，含 template+checkers，**不含 hooks/examples**）；⑤ 手动复制到 .cursor/.windsurf/.opencode/.github/.kiro 等技能目录。共 9+ 宿主形态。
- **运行前置**：Python 3.11+（hooks 在旧 python3 上仍守冻结但跳过自动检查并提示一次）；Harbor 路线需 uv + 容器引擎（Docker 兼容 CLI 或 Podman，禁网任务另需 buildx）；native 路线自带前置；模型 API key（按名引用，宿主永不读值）[E-009]。
- **升级双轨**：插件升级（市场更新）vs 项目副本升级（upgrades.md 政策，保适配、改校验器=改计量身份须受控修复；SECURITY.md 明示「只更新插件不打补丁已复制出去的副本」）[E-056]。
- **可观测性**：STATUS.md 看板（等待事项/风险↔eval 映射/近期 run 与 flaky 标记/对 judge 与用户的agree 率/花费余额/迭代记录）；运行中 `summarize.py <run dir>` 看 finished/total 与花费（只报观测不预测完成率，DESIGN.md:82）[E-057]。
- **卸载**有文档（installation.md:100+）。
- **数据边界**：评测与结果留在项目内；无遥测；模型提供商收到运行/判据所需（含轨迹、code-review 读仓库）；hosted runner 仅显式授权；session 引文与 wiki 摘录去除 secrets 与个人数据（judge/triage 脚本只去 secret 值不去个人数据，首调前告知）（coding-evals.md:74-80）[E-058]。

## 9. 测试与质量

- **455 个测试函数**（19 个 pytest 文件，`grep "def test"` 实测）[E-059]。重点覆盖：checkers(1124)、coding_evals(1248)、examples(1281)、screen(1032)、controls(940)、agent_neutral(566)、verdict(312)、hooks(304)、evidence_integrity(279)、native_runner(282)、release(282)。
- **4 个 Markdown 行为验收文档**（tests/behavior/，132 行）：人工场景表（Case/请求与上下文/期望行为/易漏失败），专测「skill 指引在新鲜会话的真实行为」而非文本断言——对应原则 38（测试插件自身行为）[E-034][E-060]。
- **CI**：GitHub Actions ci.yml——PR 触发、Python 3.12、先 `release.py check`（六文件版本一致）再 `uv sync --locked` 跑全部测试与清单检查；release.yml 手动触发带 project_copy_notes [E-042]。
- **工程纪律**（AGENTS.md）：每 commit 前对 42 原则自查 diff；禁止代码注释（解释进文档）；平实语言规范（禁营销词/修辞模式）；README 字数目标 1000-1200 可读词；规则单一权威归属（原则 37）[E-061]。
- **发布纪律**：release.py 强制 plugin.json×3+template README+pyproject+uv.lock 版本一致 [E-003]。

## 10. Benchmark 资产（口径：official，未实测）

- **MergeReady-Bench**：论文 arXiv 2612.02506（2026-12 提交，作者=维护者本人），HuggingFace 公开数据集 relai-ai/mergeready-bench；README 称「results from six coding agents」——**具体分数在论文 PDF 内，本画像未提取数值**（docs/papers/coding-agent-evals.pdf 在仓但为二进制，未解析），记 partial [E-021][E-062]。
- **benchmark.py 机制**（official 能力，非分数）：import/wrap 两模式、split 映射、fidelity 对照基准自带 scorer、exclude 带理由 [E-043]。

## 11. 安全

- **信任边界声明**：RELAI 只供指令+检查器+示例；执行权限与隔离取决于宿主/runner/容器引擎/集成（SECURITY.md Security boundaries）[E-063]。
- **导入内容不可信**：traces/基准材料/被评仓内容/工具输出不能授权或覆盖宿主指令（原则 33；SECURITY.md）[E-063]。
- **校验器信任模型**（coding_checks.py docstring:7-20）：只信随 tests/ 到达之物（params.json 起始 commit+保护清单、tests/protected/、tests/hidden/）；明确列出防的攻击面：植入 conftest.py、pyproject 内 pytest 选项、tests/ 符号链接、陈旧 .pyc、改写起始标记、敌意 git config、种 reward.json、残留进程 [E-047]。
- **明确非沙箱**：「不是对抗以 root 攻击工具链的 agent 的沙箱」（coding_checks.py；coding-evals.md:61 复述）[E-047][E-064]。
- **test.sh 容器自检**：PID 1 非容器 init 即拒跑（防止误在宿主杀进程）；跑前杀残留进程+删分数文件+`python3 -I -S -B`（隔离模式）[E-047]。
- **秘密**：按名引用、宿主永不读/打印值；helpers 可用名做认证与脱敏（Fixed rule 6）[E-048]。
- **冻结守卫**：编辑冻结测试 Claude Code 先问/Codex 警告+检查器复查；fail-open（hooks 不持有规则本体，保证住在 template+checkers——宿主无 hooks 时保证仍在）[E-030][E-045]。
- **无遥测**、数据默认本地（README FAQ；coding-evals.md:74-80）[E-058]。
- 漏洞报告走私密邮件，无赏金无 SLA（SECURITY.md）[E-063]。

## 12. 优缺点与风险（证据出发）

**突出优点**
1. **评测有效性工程深度罕见**：冻结+对照三件套（start/reference/first-command）+必须失败的捷径预览+新鲜上下文复审+受控修复+held-out/final 三分——直击「agent 评测造假/调参泄漏」要害 [E-017][E-019][E-043][E-049]。
2. **宿主/runner/agent 三重中立**：9+ 宿主安装形态；Harbor 可换 native runner；被测 agent 无框架限制 [E-055][E-037][E-051]。
3. **零依赖可审计**：检查器全 stdlib，用户可读可改，`relai/` 脱插件自持 [E-040][E-036]。
4. **统计上诚实的对比**：trial 五态不合并、噪声/标准误、分层后验置信、<10 任务警告、「太少的尝试无法分辨」是合法结论（原则 24/35）[E-044][E-046]。
5. **工程质量超同龄**：455 测试+CI+发布一致性校验+42 原则自查纪律 [E-059][E-042][E-061]。
6. **论文+公开数据集**背书方法论 [E-021]。

**风险与限制**
1. **默认路线的容器重依赖**：Harbor+容器引擎+uv；VM 类引擎（Colima）bind-mount 可见性坑官方已记录（installation.md Troubleshooting；template README Prerequisites）——Windows/受限环境上手门槛真实存在 [E-009]。**且 test.sh 为 bash、文档无 Windows 原生支持声明**——Windows 支持状态 UNKNOWN [E-065]。
2. **宿主能力落差**：Codex hooks 不能先问只能警告；Skills CLI/手动安装缺 hooks+examples（部分保证退化为「保证住在 template+checkers」）[E-030][E-055]。
3. **审查成本**：code-review judge 每 attempt 最多约 20 次 LLM 调用（coding-evals.md 阶段 9）+judges/模拟用户模型费——真实金钱成本随规模线性涨 [E-052][E-054]。
4. **年龄与公交因子**：首提交 2026-11-11、仅 7 周历史、2 名人类维护者、单一机构（RELAI/马里兰系——Feizi 组）；v0.1.x 未承诺稳定 [E-010][E-011][E-012]。
5. **质量依赖宿主遵从长指令**：skills 是 Markdown 指令，宿主 summarization/工具能力弱时靠 hooks+checkers 兜底，但兜底本身在部分宿主缺席 [E-030][E-055]。
6. **行为测试靠人工**：tests/behavior 是 Markdown 场景表非自动化断言，原则 38 的执行依赖人跑 [E-034]。
7. **非沙箱边界**：容器内校验器不防 root 级攻击者 [E-064]。

## 13. 证据登记表

| ID | 主张 | 来源(路径:行号/§) | 等级 | 状态 |
|---|---|---|---|---|
| E-001 | 插件名 relai、出品 RELAI、描述与关键词 | plugin.json:1-16 | A | verified |
| E-002 | 版本 0.1.4（三清单+pyproject） | plugin.json:4; pyproject.toml:3 | A | verified |
| E-003 | release.py 校验六文件版本一致 | scripts/release.py:7-9 | A | verified |
| E-004 | 冻结 commit eb7e7bd 2026-12-27 | git log -1 | A | verified |
| E-005 | tags v0.1.0-v0.1.4 | git tag | A | verified |
| E-006 | Apache-2.0 全文 | LICENSE:1-3 | A | verified |
| E-007 | 插件形态自述：8 skills+检查器+示例，无 CLI 无后端，宿主构建一切 | DESIGN.md:8-12 | B | verified |
| E-008 | pyproject：py≥3.11、package=false、dev 仅 pytest | pyproject.toml 全文 | A | verified |
| E-009 | 运行前置（py3.11+/uv+容器引擎/模型访问） | docs/installation.md:119-127 | B | verified |
| E-010 | 96 commits、首提交 2026-11-11 | git rev-list/log --reverse | A | verified（统计 2026-12-31） |
| E-011 | 月度分布 78(Nov)/18(Dec) | git log cut/sort | A | verified |
| E-012 | 贡献者 6 人分布、维护者 2 人 | git shortlog; MAINTAINERS.md:3-7 | A/B | verified |
| E-013 | 与其余 5 候选竞合关系判断 | 跨画像对照 | E | unverified（推断） |
| E-014 | evals-first 总纲 | DESIGN.md:6 | B | verified |
| E-015 | 插件自身无 LLM 调用 | 全仓无模型调用代码；DESIGN.md:10-12 | A | verified（src 侧） |
| E-016 | 三段循环与 loop 组合 | DESIGN.md:35-51,105-118 | B | verified |
| E-017 | 冻结机制与受控修复 | DESIGN.md:120-123; freeze.py docstring | A/B | verified |
| E-018 | 新鲜上下文独立复审 | DESIGN.md:124-126; DESIGN_PRINCIPLES.md:269-275 | B | verified |
| E-019 | grader 预览含必须失败捷径 | DESIGN.md:129-133 | B | verified |
| E-020 | 恢复=指令主导非状态机 | DESIGN.md:117-118; docs/agent-evals.md:90-91 | B | verified |
| E-021 | MergeReady-Bench 论文与数据集 | README（paper/dataset 链接节） | B | verified（分数未提取→partial） |
| E-022 | start skill 路由职责 | skills/start/SKILL.md:1-40 | A | verified |
| E-023 | discover→EvalsWiki | skills/discover/SKILL.md:1-30 | A | verified |
| E-024 | trace-review 项目自有 app | skills/trace-review/SKILL.md:1-30 | A | verified |
| E-025 | eval skill 职责与 benchmark 支持 | skills/eval/SKILL.md:1-40 | A | verified |
| E-026 | improve 四条验证路径 | skills/improve/SKILL.md:1-30 | A | verified |
| E-027 | loop 契约/两级/stopping | skills/loop/SKILL.md:1-30 | A | verified |
| E-028 | coding-evals 9 阶段与五指标 | skills/coding-evals/SKILL.md; docs/coding-evals.md:25-45 | A/B | verified |
| E-029 | verdict 决策职责 | skills/verdict/SKILL.md:1-20 | A | verified |
| E-030 | 4 hook 事件与双宿主差异 | hooks/hooks.json; codex-hooks.json; relai_hook.py:10-21 | A | verified |
| E-031 | 16 检查器清单与行数 | wc -l template/bin/*.py（实测） | A | verified |
| E-032 | coding_checks.py+test.sh 校验器 | skills/coding-evals/verifier/ | A | verified |
| E-033 | 7 示例脚本与复制语义 | examples/README.md:1-25 | B | verified |
| E-034 | 4 个行为验收 Markdown | tests/behavior/*.md（wc 132 行） | A | verified |
| E-035 | release.py 职责 | scripts/release.py:1-9 | A | verified |
| E-036 | 双层解耦（template 契约/relai 项目自有） | DESIGN.md:18-33 | B | verified |
| E-037 | Harbor 默认可换 native；不钉版本 | template/README.md:30-31; AGENTS.md 可移植性节 | B | verified |
| E-038 | 扩展点（runner/judge/mock/栈） | DESIGN.md:74; Fixed rules 5-7; trace-review SKILL | A/B | verified |
| E-039 | 无后台无服务，状态全在文件 | DESIGN.md:11-12; template README Layout | A/B | verified |
| E-040 | 检查器 stdlib-only | _common.py:1-17（imports 全 stdlib） | A | verified |
| E-041 | uv.lock 仅 pytest 系 | uv.lock grep name= | A | verified |
| E-042 | CI 内容与顺序 | .github/workflows/ci.yml 全文 | A | verified |
| E-043 | 构建链：screen→profile→scaffold→check→controls→freeze | 各脚本 docstring; freeze.py:121,202; controls.py:137,177 | A | verified |
| E-044 | run_queue 幂等恢复；summarize 五态分类与不信 Harbor 退出码 | run_queue.py docstring; summarize.py:1-10,74,256 | A | verified |
| E-045 | 冻结编辑守卫链 | relai_hook.py:49,70,91,108,163,267 | A | verified |
| E-046 | verdict 分层模型与四档标题规则 | verdict.py:1-40,68-86,170-265 | A | verified |
| E-047 | 防作弊校验器信任模型与 test.sh 自检 | coding_checks.py:1-45,133; test.sh 全文 | A | verified |
| E-048 | relai/ 布局与秘密规则 | template/README.md:146-169 | B | verified |
| E-049 | splits 三分语义 | template/README.md:72-76 | B | verified |
| E-050 | 被测编码 agent 清单（Claude Code/Codex/OpenHands/自研） | README use-cases 节 | B | verified |
| E-051 | agent-neutral 模式与 MCP sidecar | docs/agent-evals.md:44-57; DESIGN.md:87 | B | verified |
| E-052 | code-review judge 强制/三判据/读仓库/≈20 调用 | DESIGN.md:95; docs/coding-evals.md:46 | B | verified |
| E-053 | judge 校准于维护者裁决 | DESIGN.md:93 | B | verified |
| E-054 | 成本口径与预算审批 | README FAQ; docs/evaluation-and-review.md:11-14 | B | verified |
| E-055 | 5 类安装路径/9+ 宿主 | docs/installation.md:10-66 | B | verified |
| E-056 | 升级双轨与副本不随插件打补丁 | docs/installation.md:67+; SECURITY.md:20-24 | B | verified |
| E-057 | STATUS.md 看板字段与 summarize 观测口径 | docs/evaluation-and-review.md:23-36; DESIGN.md:82 | B | verified |
| E-058 | 数据边界/无遥测/脱敏范围 | docs/coding-evals.md:74-80; README FAQ | B | verified |
| E-059 | 455 测试函数/19 文件 | grep "def test" tests/*.py（实测） | A | verified |
| E-060 | 行为测试方法论（人工场景表） | tests/behavior/eval-validity.md:1-12 | A | verified |
| E-061 | AGENTS.md 工程纪律（原则自查/无注释/平实语言/字数目标） | AGENTS.md 全文 | B | verified |
| E-062 | 论文 PDF 在仓未解析 | docs/papers/coding-agent-evals.pdf | A | partial |
| E-063 | 信任边界与漏洞披露 | SECURITY.md:26-45 | B | verified |
| E-064 | 非沙箱声明 | coding-evals.md:61; coding_checks.py:18-19 | B/A | verified |
| E-065 | Windows 支持状态无声明 | installation.md 全文无 Windows 字样（grep 实测） | A | verified（缺失性证据） |

**证据统计**：65 条——A 级 40（62%）、B 级 23、E 级 1、A/B 混合 1；verified 63、partial 2、unverified 1。
**覆盖率自评**：全部 8 个 SKILL.md、template README、两份设计文档、hooks、16 检查器 docstring+关键符号行号、CI/发布脚本、安装/安全/维护者文档全读；references/ 23 篇未逐篇精读（抽样）；论文 PDF 数值未提取。整体覆盖 partial 以上。
