
## 3. 功能设计

### 3.1 功能清单（树状，P0=MVP 必须 / P1=重要增强 / P2=远期规划）

```text
MLoop
├── F1 loop 运行内核 ─────────────────────────────── P0
│   ├── F1.1 loop 执行器：提议→执行→验证→保留/回滚→记录 主循环
│   ├── F1.2 Provider 抽象：中立消息/请求/响应类型 + openai-compatible、anthropic 双适配
│   ├── F1.3 工具注册与分发：ToolSpec + 副作用分级（read_only/…/repo_mutating/external_mutating）
│   ├── F1.4 迭代预算与终止：轮次预算、plateau patience、阈值、显式 termination 四型齐备
│   ├── F1.5 重试与错误遏制：模型调用退避重试；工具异常→结构化错误消息（不静默）
│   ├── F1.6 HITL 暂停与优雅中断：工具请求人工输入→暂停；用户中断→干净退出
│   └── F1.7 上下文管理：token 估算（CJK 感知，吸取 rt 教训）+ 阈值压缩
├── F2 确定性控制面 ─────────────────────────────── P0
│   ├── F2.1 Goal 生命周期：注册/激活/修订提案/关闭/归档
│   ├── F2.2 Todo 结构化工作项：认领/执行/验证/回写，状态机见 6.2
│   ├── F2.3 Quota 预算：per-goal 轮次/token/费用限额 + should-run 确定性门
│   ├── F2.4 审批门：危险动作 typed preview + 显式确认（写操作、外部发布）
│   ├── F2.5 状态持久化与断点恢复：SQLite 权威 + 操作日志 + 重启续跑
│   ├── F2.6 Kill switch：`mloop halt` 一键全停（触发后 ≤5s 停止领取新迭代 `[估算，M2 实测]`；进行中迭代按单步超时上限（默认 600s）收尾）
│   └── F2.7 路径 denylist 门：机读 YAML 硬 denylist，命中即拒、不可审批越过 ── P0
├── F3 评测门（差异化核心）──────────────────────── P0
│   ├── F3.1 Eval 定义：任务集 + 判据（确定性检查或 LLM judge）+ 对照组
│   ├── F3.2 有效性检查：正确解必须通过 / 错误解必须失败 / 「最廉价捷径」用例必须失败
│   ├── F3.3 冻结与受控修复：内容摘要冻结 → 改动检测 → `--reason` 受控修复 → 复审
│   ├── F3.4 评测运行：本地进程 runner（M1，跨平台零容器）；容器 runner（M2 可选，强隔离场景）
│   ├── F3.5 对比报告：任务完成数、Wilson 95% 置信区间、路由漂移清单、「结果不清晰」加重复数协议
│   └── F3.6 防作弊基线：禁改评测本体（写门）、结果文件完整性校验、分数文件防植入
├── F4 loop 资产库 ──────────────────────────────── P0（首批）/ P1（机制增强）
│   ├── F4.1 五要素模板规范：program/artifact slot/feedback signal/run ledger/termination
│   ├── F4.2 首批 6 个模板：optimize-loop、auto-experiment、data-analysis、claim-verify、daily-triage、pr-babysitter
│   ├── F4.3 运行台账：append-only ledger + 「报告 best 而非最后」规则
│   ├── F4.4 自校准评审器：评审器预测 vs 实际效果台账 + 有界权重微调 ── P1
│   └── F4.5 模板分发与市场（skills 目录分发起步；市场远期）── P2
├── F5 运维模式与安全资产 ───────────────────────── P1
│   ├── F5.1 运维 pattern：daily-triage、pr-babysitter 两个 pattern 的编排配置（P0 首批模板已含，此项指 pattern 机制化）── P1
│   ├── F5.2 安全资产增强：超预算自动降级 report-only、修复尝试上限台账（默认 3 次；与 F1.4 熔断为两个机制——台账计改动尝试、熔断计运行崩溃）、guardrail 注入演练 ── P1（硬 denylist 本体在 F2.7 为 P0）
│   ├── F5.3 doctor 健康评分：机检「是否适合交给 loop」+ top-3 改进行动
│   ├── F5.4 worktree 隔离执行：无人值守写操作独立 worktree + 验证失败即弃 ── P1
│   └── F5.5 产出复核：第二上下文（独立会话）验证 loop 产出，REJECT 即弃 ── P1（场景 2 依赖项）
├── F6 开发者界面
│   ├── F6.1 CLI 全套（P0，完整清单见 6.3）：init/doctor/eval/goal/run/compare/status/approve/budget/halt/audit
│   ├── F6.2 本地看板（P1）：只读投影——Goal 看板、台账曲线、对比报告、审批队列
│   └── F6.3 宿主集成（P1）：Claude Code 插件 + skills 分发；MCP 只读工具（should_run/goal 查询）
└── F7 企业能力 ─────────────────────────────────── P2（本期明确不做，边界声明）
    ├── F7.1 多租户 / RBAC / SSO
    ├── F7.2 云同步与团队协作
    └── F7.3 集中审计与合规报告
```

**不做什么**（边界，与 F7 呼应）：

1. 不做通用 agent 框架/模型网关——模型调用始终经 provider API，MLoop 不代理、不缓存模型响应本体 `[推断]`（与 lx「不替换宿主执行器」同一边界哲学，lx E-047）；
2. 不做全自动无门控自主运行——所有写操作与外部发布必须过审批门；命中硬 denylist（F2.7）的动作一律拒绝、不可被审批越过，denylist 之外的危险动作走审批门（回应调研报告 R6 教训：无人监督 loop 必须终止+预算+kill switch 三件套）；
3. 不做评测集内容本身的生产——MLoop 提供 eval 的构建引导与校验，任务内容由用户领域决定；
4. 本期不做多租户与企业治理（F7 全部 P2）；
5. 默认零遥测：MLoop 不上传任何使用数据；采纳/留存度量仅靠本地计时脚本与自愿开启的匿名统计开关（Q-11 已确认：默认关，2026-12-31）。

### 3.2 核心流程一：Goal 主流程（发起→门控→迭代→裁决→收尾）

```mermaid
graph TD
    A[用户发起 Goal<br/>mloop goal new] --> B{评测门检查<br/>goal 是否绑定冻结 eval?}
    B -->|无 eval| C[评测构建引导<br/>F3.1-F3.3]
    C --> D[冻结 eval<br/>记录摘要]
    B -->|已有| E[quota should-run 检查<br/>预算/审批门/降级状态]
    D --> E
    E -->|拒绝| F[停止并给出原因<br/>预算耗尽/待审批/降级 report-only]
    E -->|允许| G[loop 迭代一轮<br/>提议→执行→信号验证]
    G --> H{信号门控判定}
    H -->|改进| I[keep：保留变更<br/>写台账与证据]
    H -->|持平/退化| J[revert：回滚变更<br/>写台账]
    H -->|错误/崩溃| K[记 crash 跳过<br/>连续崩溃触发熔断]
    I --> L{终止条件检查<br/>budget/patience/threshold/dry}
    J --> L
    K --> L
    L -->|继续| E
    L -->|停止| M[收尾报告<br/>best 迭代+完整台账+复现命令]
    M --> N[用户裁决<br/>采纳/丢弃/继续下一目标]
```

### 3.3 核心流程二：评测构建与冻结（evals-first，无分数不合并）

```mermaid
graph TD
    A[用户描述要改进什么] --> B[MLoop 引导：找已有测试/评测<br/>或按任务模板生成]
    B --> C[构建 eval：任务集+判据+对照]
    C --> D[有效性检查<br/>F3.2 三项]
    D -->|任一项失败| E[判据过弱警告<br/>返回修判据]
    D -->|全部通过| F[独立复审<br/>新鲜上下文对照 brief 检查]
    F --> G[用户 sign-off<br/>预览每个检查的打分]
    G --> H[冻结：内容摘要落盘 frozen.json]
    H --> I[此后任何编辑触发检测]
    I --> J{改动来源}
    J -->|受控修复 --reason| K[暂停优化→调查→记录<br/>→重建基线→重新冻结]
    J -->|未声明改动| L[硬门拦截：<br/>该 eval 上的分数全部标记无效]
```

**机制性规则**（回应 G1）：没有绑定冻结 eval 的 Goal 不允许进入 keep 状态；`mloop compare` 只对冻结 eval 的运行结果出报告。此规则实现为内核硬门（见 4.2），不是运营约定。

### 3.4 loop 模板的五要素规范（资产格式）

每个 loop 模板资产必须写全五要素，缺一不可发布 `[已核实：该模型来自 als authoring rubric，239 行可检查清单，als E-014]`：

| 要素 | 含义 | MLoop 落点 |
|---|---|---|
| Program | 编排指令（步骤序列） | 模板 YAML 的 `steps` 段 |
| Artifact slot | 被改进物的命名绑定（禁止硬编码任务） | 模板 `bindings` 段，运行时绑定用户目标 |
| Feedback signal | 决定 keep/revert 的信号（优先客观、本地可运行） | 模板 `signal` 段：命令+解析器+阈值 |
| Run ledger | append-only 台账格式 | 统一写 `.mloop/ledgers/<goal_id>/ledger.jsonl` |
| Termination | 显式停止条件 | 模板 `termination` 段：budget/patience/threshold/dry 四型，**必须至少一个，NEVER STOP 禁止** |

首批 6 个模板（M2 交付）：

| 模板 | 用途 | 信号 | 终止 | 素材来源 `[已核实]` |
|---|---|---|---|---|
| optimize-loop | 代码/查询优化 | 正确性 gate（必须过）+ 目标 metric（必须降） | plateau(3) 或 budget(8) | als optimize-loop（als E-039） |
| auto-experiment | ML 实验迭代 | 单标量 metric + 基线对照 | budget 或 threshold | als karpathy（als E-039，**补上终止**） |
| data-analysis | 数据验证分析 | 每条 finding 复现数值+效应量 | 无新 verified finding 或 budget | als data-analysis（als E-021） |
| claim-verify | 结论对抗核验 | claim 状态 verified/fragile/refuted | 全部 verified 或 budget | als claim-verify（als E-021） |
| daily-triage | 仓库日常巡检 | 事项清单（report-only 起步） | 每日一次 | le daily-triage（le E-011） |
| pr-babysitter | PR 护送 | CI/review 状态 | PR 合并或放弃 | le pr-babysitter（le E-011） |

### 3.5 界面结构

三个界面形态，按里程碑交付（详见第 5 章线框）：

1. **CLI（P0，M1-M2）**：主界面。`mloop <command>` 子命令族；所有状态查询可 `--json` 机器可读；
2. **本地看板（P1，M3）**：只读 Web 投影（Goal 看板/台账曲线/对比报告/审批队列），本地回环启动，不引入云端依赖；
3. **宿主集成（P1，M3）**：Claude Code 插件 + Agent Skills 分发；MCP 只读工具暴露 should_run/goal 状态给宿主 agent。
