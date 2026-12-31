
## 4. 技术设计

### 4.1 系统架构（四层）

技术路线为**三案中的案 B「核心自研+资产移植」**：自研统一内核与产品面，机制级移植六候选已验证的最优设计（映射表见 4.4）。三案对比与被否原因见 10.4；Q-01 已确认案 B（2026-12-31）。

```mermaid
graph TB
    subgraph L4["L4 资产层（可分发知识资产）"]
        TPL[loop 模板库<br/>五要素规范]
        PAT[运维 pattern<br/>daily-triage / pr-babysitter]
        DOC[authoring 规范<br/>与失败故事库]
    end
    subgraph L3["L3 质量门层"]
        EV[评测引擎<br/>构建/校验/冻结]
        RUN[评测运行器<br/>本地进程 / 容器可选]
        CMP[对比与统计<br/>Wilson CI / 不清晰协议]
    end
    subgraph L2["L2 控制面层"]
        GOV[Goal / Todo / Quota<br/>确定性门 no-LLM]
        AUD[审批门 / 审计日志<br/>/ kill switch]
        STO[状态权威<br/>SQLite + 操作日志]
    end
    subgraph L1["L1 内核层"]
        LOOP[loop 执行器<br/>预算/重试/中断/HITL]
        PROV[Provider 抽象<br/>中立类型 + 双 wire 适配]
        TOOL[工具注册分发<br/>副作用分级]
        CTX[上下文管理<br/>估算(CJK 感知)/压缩]
    end
    TPL -->|绑定运行| LOOP
    EV -->|分数门控| LOOP
    GOV -->|should-run / 预算| LOOP
    LOOP --> PROV
    LOOP --> TOOL
    LOOP --> CTX
    GOV --> STO
    EV --> RUN
    RUN --> CMP
    LOOP -->|台账与证据写入| STO
    AUD --> GOV
```

**架构原则**（每条有调研出处 `[已核实]`）：

| # | 原则 | 出处 |
|---|---|---|
| A1 | 确定性门优于 LLM 判断：控制面（should-run/预算/状态机）不调用模型 | lx 确定性门哲学（lx E-027） |
| A2 | 机制非策略：内核不含具体协作模式/工具/提示词，产品层组合注入 | rt 端口-适配器（rt E-011、rt E-012） |
| A3 | 无分数不合并：评测门是内核硬门而非运营约定 | rel evals-first（rel E-014）+ kit 度量纪律（kit E-009） |
| A4 | 终止三件套强制：termination + budget + kill switch，任何 loop 模板缺一不可发布 | als NEVER STOP 反面教训（als E-039）+ le 预算资产（le E-026） |
| A5 | local-first：默认零云依赖，状态全在本地（SQLite+文件），离线可用（除模型调用） | lx local-first（lx E-029、lx E-016） |
| A6 | Windows 一等：核心闭环不依赖容器与 bash（容器 runner 为可选增强） | G4；六候选 Windows 缺口（rel E-065、lx E-039） |
| A7 | 不可信输入是数据不是指令：外部文本（issue/PR/网页）永不直接进入指令通道 | le 不可信输入纪律（le E-029、le E-030）+ rel 原则 33（rel E-063） |

### 4.2 核心模块说明

| 模块 | 职责 | 关键设计 | 素材来源 |
|---|---|---|---|
| `mloop.kernel` | L1 内核：loop 主循环、预算、重试、中断、HITL、流式 | 四协议注入（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy）+ Noop 默认，内核可零接线单测 | rt（rt E-012、rt E-014） |
| `mloop.providers` | 中立类型 + openai-compatible / anthropic wire 转换器 | 转换器纯函数、永不反向依赖；reasoning 签名回放；CJK 感知 token 估算（rt 的 chars/4 算法已证实〔rt E-034〕，对中文低估的后果为画像推断〔rt E-043，E 级〕，MLoop 直接做 CJK 感知估算规避） | rt（rt E-024、rt E-027） |
| `mloop.tools` | 工具注册、副作用五级、JSON 信封返回 | effect 分级 + 协作模式双维封锁（名字+effect 类） | rt（rt E-029、rt E-032） |
| `mloop.control` | L2 控制面：Goal/Todo/quota/should-run 确定性门 | hard lease（TTL/幂等/CAS）；SettlementIdentity 防重（同轮重试不重复扣费） | lx（lx E-030、lx E-032） |
| `mloop.evals` | L3 质量门：eval 构建引导、有效性三检查、冻结摘要、受控修复 | 冻结=全任务内容 digest；三对照（参考解满分/起点最低分/首命令可跑）；「最廉价捷径」必败用例 | rel（rel E-043、rel E-019） |
| `mloop.runner` | 评测执行：本地进程 runner（M1）/容器 runner（M2 可选） | 本地 runner：子进程+超时+资源限额；容器 runner：「容器内 init 进程」自检+残留进程清理（仅容器形态） | rel（rel E-047） |
| `mloop.stats` | 对比报告：完成数、Wilson 95% CI、路由漂移、不清晰协议 | trial 分类互斥（scored/judge_pending/evaluator error/runtime failure/unscored 五态永不合并）；judge 花费单列累计；<10 任务自动警告 | kit（kit E-047）+ rel（rel E-044、rel E-046） |
| `mloop.assets` | L4 资产：模板加载校验（五要素齐备性）、ledger 读写、best-not-last 报告 | 模板缺 termination 拒绝加载（A4 硬门） | als（als E-014）+ le（le E-017） |
| `mloop.safety` | 两级安全门：硬 denylist（命中即拒、不可审批越过）与软危险动作（送审批门）；预算降级、修复尝试台账、注入演练、报告注入防御 | denylist 机读（YAML，文件名 `.mloop/safety.yaml` `[推断]`）；数据出名字进报告前转义 | le（le E-024、le E-027）+ kit（kit E-030） |
| `mloop.cli` | CLI 全套 + `--json` 机器可读输出 | 退出码契约：0 成功/1 有发现/2 用法或环境错误 | le doctor（le E-016）+ rel 检查器（rel E-048） |
| `mloop.board` | 本地看板（P1）：只读 HTTP 投影 | 回环绑定；零写入（写操作只经 CLI/审批门） | lx status 投影（lx E-002） |
| `mloop.hosts` | 宿主集成（P1）：Claude Code 插件、skills 分发、MCP 只读工具 | MCP 仅暴露只读查询与 should_run；写操作收束到审批门 | lx MCP（lx E-027）+ als 分发（als E-049） |

### 4.3 数据流：一次受门控 loop 迭代的时序

```mermaid
sequenceDiagram
    participant U as 用户/宿主
    participant C as mloop control(控制面)
    participant K as mloop kernel(内核)
    participant P as Provider(LLM API)
    participant E as mloop evals(评测门)
    participant S as SQLite/台账

    U->>C: mloop goal new（目标+绑定模板）
    U->>C: mloop run（显式启动迭代）
    C->>E: 检查冻结 eval 绑定
    E-->>C: 已冻结 eval X
    C->>C: quota should-run（确定性判定）
    C->>K: 放行一轮迭代（带预算票根）
    K->>P: 提议改动（LLM 调用，重试/退避内建）
    P-->>K: 改动 diff
    K->>K: 执行改动（工具分发，副作用分级）
    K->>E: 请求打分（runner 跑冻结 eval）
    E-->>K: 信号值 + trial 记录
    K->>K: 门控判定 keep/revert/crash
    K->>S: 写台账（变更/信号/裁决/证据哈希）
    K->>C: 回写结算（SettlementIdentity 防重）
    C->>C: 终止条件检查
    C-->>U: 报告或继续下一轮
```

**写路径纪律**：看板只读；写仅经 CLI 与审批门，台账与状态写操作全部发生在 `mloop` 进程内；`settlement` 携带幂等键，进程崩溃重启后重放不重复扣预算（借 lx journal 思路，lx E-032；`[推断]` 实现细节以 M1 设计为准）。

### 4.4 技术选型与可复用资产映射

| 选型项 | 决定 | 理由 | 状态 |
|---|---|---|---|
| 产品路线 | 案 B：核心自研+资产移植 | 用户已确认「全新统一产品」；案 A 异构集成面大（四语言三套状态模型），案 C 丢弃全部已验证资产（调研报告 §15） | ✅ 已确认（Q-01，2026-12-31） |
| 主语言 | Python 3.12（≥3.12），全仓单语言 | 与全部机制蓝本同语言（rt/rel/kit 均 Python）；单语言消 lx 双语过渡期债务（lx E-028） | ✅ 已确认（Q-02，2026-12-31） |
| 状态存储 | SQLite（标准库 `sqlite3`）+ JSONL 台账文件 | 零部署、local-first、事务与 CAS 可用（lx sqlite authority store 四表结构可参考，lx E-015） | ✅ 已确认（Q-02，2026-12-31） |
| CLI 框架 | argparse（标准库） | 用户确认运行时零第三方依赖路线（Q-02） | ✅ 已确认（Q-02，2026-12-31） |
| HTTP 客户端 | 标准库 urllib（运行时零第三方依赖） | rt 零依赖先例（rt E-008、rt E-025）；第三方依赖白名单机制见 8.2 | ✅ 已确认（Q-02，2026-12-31） |
| 容器 runner | 可选组件，默认不安装 | Windows 一等优先（A6）；强隔离场景 M2 后按需启用 | ✅ 已确认不进 MVP（Q-06，2026-12-31） |
| 看板前端 | M3 开工前定（推荐任意可单文件构建的轻栈） | 只读投影复杂度低 | ✅ 已确认延后至 M3 开工前（Q-02，2026-12-31） |
| License | Apache-2.0（含 NOTICE；企业闭源兼容） | 六候选三家用 Apache-2.0 先例 | ✅ 已确认（Q-08，2026-12-31） |

**可复用资产映射**（移植方式：机制/模板移植为主，代码级引入仅限零依赖脚本）——承接调研报告 §14：

| MLoop 模块 | 移植来源 `[已核实]` | 移植方式 | 许可 |
|---|---|---|---|
| kernel | rt 四协议/loop/预算/中断（rt E-012~E-020） | 架构蓝本+代码参考（Apache-2.0 可直接引入） | Apache-2.0 |
| providers | rt wire 转换器与流式（rt E-025~E-028） | 代码参考/引入 | Apache-2.0 |
| control | lx hard lease/quota/SettlementIdentity 语义（lx E-030/E-032） | 语义参考+自研实现（lx 实现过重） | Apache-2.0 |
| evals/runner/stats | rel 冻结/三对照/防作弊/五态（rel E-043~E-047）+ kit Wilson/裁决/不清晰协议（kit E-029/E-031/E-047） | 机制移植+stdlib 脚本借鉴 | Apache-2.0 |
| assets | als 五要素 rubric/台账/自校准（als E-014/E-036/E-038）+ als 模板 6 个 | 模板移植+规范改写 | MIT |
| safety/doctor | le denylist/预算/演练/33 信号评分（le E-024/E-026/E-027/E-017） | 模板+机制移植（评分重设计信号集） | MIT |
| 折叠审计工具（P1） | kit coupling_map/chain_coverage（kit E-030/E-031） | 脚本直接借用（零依赖） | Apache-2.0 |
| 文档工程 | le 失败故事库（le E-037）+ kit 诚实清单（kit E-064） | 流程规范移植 | MIT/Apache-2.0 |

**引入纪律**：任何代码级引入必须 (1) 保留原 LICENSE 与版权头；(2) 登记进 `THIRD_PARTY.md`；(3) pin 到调研冻结 commit 或更新 tag；不引入停更候选的可变部分（只引机制与模板，不引其维护负担——回应调研 R1/R2）。
