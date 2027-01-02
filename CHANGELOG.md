# Changelog

## 0.3.0 - 2027-01-02

M6 信任补强包：实现后调研（docs/research/mloop-improvement-survey-r1.md）建议落点五项全部落地（D-19），AC-M6-1..5 全绿（机器初审 PASS + 委托专家评审 phase_07_gate_review.md）。

### Added

- 防重放归一：同一模型响应内重复 tool_use id——相同调用（JSON 深等值）只执行一次、信封复用；冲突组（同 id 名/参不一致）整体拒绝并报 `duplicate_tool_call_conflict`，循环可自愈（网关重放不再双执行烧预算）
- 同错误熔断：同一 run 内连续 3 次同指纹工具错误（工具名+error_type+归一化文本）自动熔断——crash 家族收尾、goal 暂停 `pause_reason=tool_error_fuse`、退出码 2；判据持续返回同错不再静默烧满预算
- judge parse-first：judge 退出码非零但 stdout 含合法评分 verdict 时按评分处置（不再误判 evaluator_error 丢评分）；退出码仅作兜底
- compare 四级判定：`clear / leaning / too_close / no_evidence` 取代二值「不清晰」，四级各有独立建议文案；`unclear` 字段保留为派生布尔（消费面零回退），退出码族不变
- 用户自定义模板：工作区 `.mloop/templates/*.json` 优先装载（同名覆盖包内），过与包内同一的五要素机检（非法拒绝含文件路径）；配套 `docs/loop-authoring.md` 编写指南（五要素/反模式/checklist）
- 规格台账 docs/specs/mloop-log.md：门 2 建议项债务登记处（DEBT-1..6）

### Fixed

- **direction=down 的 threshold 终止此前从不触发**（`>=` 硬编码）：TerminationPolicy 支持 direction，down 目标按 `<=` 正确终止
- 重复 tool_use id 的对话历史导致第二轮 wire 序列化必炸（Anthropic/OpenAI）：按唯一 id 1:1 归一，tool_events 保留全量
- 熔断触发前已消耗 token 不计入预算：budget_state 曾停留在 ok；现在 FuseTrigger 携带用量记账
- 模板目录跨目录泄露：.mloop 发现改为仅当前 cwd（对齐 api_contract）
- Windows 模板扫描的大小写覆盖/目录同名陷阱/符号链接逃逸/`v1..2` 词干一致性与路径穿越防护
- judge 输出解析边界硬化：NaN/Infinity/布尔分数/非 dict JSON/多行日志尾行全部失败关闭，诊断信息保留

### Unverified

- 真实模型冒烟仍仅智谱单端点一次（glm-4-flash，0.1.0 时点）；其他 provider/模型组合未实测
- judge 沙箱网络隔离未实现（stdlib 无进程级网络隔离，列后续里程碑备忘）
- init 四问真终端体验未实测（测试为 isatty 伪造 + monkeypatch input）
- Windows 安全软件对 %TEMP% sqlite 锁：在 Defender 排除后仍复发（累计第 10 次，M6 门禁期间；flaky-ledger 第 6 行，环境抖动定性；隔离执行序已备 av-isolation-assessment.md §3，启动需授权）
- 运行中 goal 的模板文件被破坏后 resume 的处置未裁定（验收包 #8⑦/DEBT-4：选项 A 硬拒 / B 落库；裁定前勿编辑运行中 goal 的模板）

## 0.2.0 - 2027-01-02

M5 收尾包：五个明示不做/待人裁项全部转正闭环（D-18），AC-M5-1..5 全绿（机器初审 PASS + 委托专家评审 phase_06_gate_review.md）。

### Added

- `mloop init` 四问引导：TTY 下依次问①改进什么（artifact 绑定）②怎么算变好（信号类型）③跑在哪（本地命令确认）④预算上限（默认 8 轮/20 万 tokens），空回车即推荐默认，答案落 mloop.toml 注释头与 `[budget]` 实际消费键（三层覆盖 CLI > toml > 默认不变）；非 TTY 与 `--yes` 静默零提问；Ctrl+C/EOF 在动笔前取消、零半成品
- judge 沙箱可行子集：第三方判据子进程环境净化（系统必需键白名单，`*KEY*/*TOKEN*/*SECRET*/*CREDENTIALS*` 形态、`MLOOP_*`、`PYTHONPATH` 全剥）+ 工作区只读快照（judge 写落临时副本，原工作区字节不变，评分 stdout 契约不破）；网络隔离 stdlib 不可行如实留边界（judge-adopt-policy.md 两节）
- 看板结构契约：pytest 双源断言（`lang=zh`/零外链 script/css/恰 1 内联 script/fetch 白名单恰 3 端点/HTML 源与 served 逐字节一致）+ 八步浏览器真机验证清单与执行记录（ego lite 实测八步全过、console 全程零错误，tmp/m5-browser-r1/）
- MCP 协议版本集补 `2025-03-26`（三版本 2024-11-05/2025-03-26/2025-06-18；集外仍回最新支持版，怪 id 拒绝等 AC-M4-14 语义零回退）+ 新版本入库两条件判据注释化
- AV 环境隔离评估文档（docs/verification/av-isolation-assessment.md）：Windows 安全软件对 %TEMP% sqlite 锁单发的复发执行序前置落盘，与 flaky-ledger 双向互链——复发时照单执行不再临场评估
- 规格台账 docs/specs/mloop-log.md（行 6 门 2 建议项登记处：DEBT-1..3）

### Fixed

- judge 快照 copytree 失败（如 %TEMP% 被安全软件锁定）映射为该任务 EVALUATOR_ERROR，不再无映射直达 main 崩溃
- 快照清理重试耗尽时 stderr 一行留痕，不再静默弃置

### Unverified

- 真实模型冒烟仍仅智谱单端点一次（glm-4-flash，0.1.0 时点）；其他 provider/模型组合未实测
- judge 沙箱网络隔离未实现（stdlib 无进程级网络隔离，需宿主防火墙或容器，列后续里程碑备忘）
- init 四问真终端体验未实测（测试为 isatty 伪造 + monkeypatch input；非 TTY 静默形态已有冒烟实证）
- Windows 安全软件 %TEMP% sqlite 锁残余单发：Defender 排除后未复发，复发执行序已备（av-isolation-assessment.md §3）

## 0.1.0 - 2027-01-02

MLoop 首版——可测量的验证门控 agent loop 平台（M0 骨架 → M1 内核+评测门 → M2 控制面+资产 → M3 看板+宿主 → M4 硬化清偿，五里程碑同日发版倒填盘点）。

### Added

- `mloop` CLI 全命令面：`init` / `eval`（new·adopt·check·freeze·repair）/ `goal`（new·list·show·pause·resume·unblock·archive·delete·lease·done）/ `run` / `compare` / `status` / `approve` / `budget` / `doctor` / `halt` / `audit` / `board`——`--json` 全覆盖，退出码统一 0=成功/1=有发现/2=用法或环境错误
- 评测门：任务判据冻结（sha256 目录摘要，X5 篡改检测→compare 拒绝）、有效性三检查（参考解满分/起点最低分/首命令可跑+必须失败捷径预检）、防植入溯源守卫（伪 digest 拒绝，G1 注入 26 变体全拦）、Wilson 95% CI 对比报告（漂移清单+小样本警告）
- 确定性控制面（零 LLM 调用）：Goal 七态状态机（14 合法边表驱动）、审批队列（typed preview + y/n/--always 三选，非 TTY 拒绝 X12）、safety.yaml 硬 denylist（X6a 命中不可审批越过）、quota 确定性门、lease CAS+心跳续约（lost→exit 2+audit）、kill switch（`mloop halt`，停止领取 ≤5s）、断点续跑（强杀后 (task,rep) 计费一次）、doctor 健康评分 0-100 三档退出码
- 六模板 JSON 资产：optimize-loop / auto-experiment / data-analysis / claim-verify / daily-triage / pr-babysitter（缺 termination 要素拒载 X13）
- 只读看板：`mloop board` 回环独占绑定 127.0.0.1:7737（无 token，D-4），GET-only（写经 CLI）
- MCP stdio 服务器：恰三只读工具 should_run / goal_status / ledger_tail（projection 全 mode=ro）+ `mloop-mcp` console 入口
- 宿主集成：Claude Code 插件（/mloop 命令 + mloop-loop skill + MCP，marketplace 可装）+ Codex CLI 接入片段（均经真宿主会话验证）
- 自校准台账：≥5 轮迭代后评审器 hit-rate 可复算（keep/revert 计分口径）
- `mloop.toml` 全局覆盖：预算/单步超时/双熔断阈值，三层优先级 CLI > toml > 默认
- `MLOOP_LIVE_MODEL` 开关门：真实 provider 须显式开关 + `MLOOP_LLM_CONFIG` 外部凭证（D-6，缺省拒绝）
- 运行时零第三方依赖：机器哨兵覆盖全部 35 个子模块逐一 import（fresh subprocess）
- 上下文压缩接线：AgentLoop 阈值触发，middle 段工具结果占位保留
- 第三方判据接入政策：docs/judge-adopt-policy.md（执行语义声明框架）

### Fixed

- `eval check` 对冻结未篡改 eval 不再静默降级回 valid（GAP-1：曾致篡改检测静默失效，X5 链现已闭合）
- 防植入溯源：绕过 run 路径直写 Store 的伪 digest 拒绝（store 边界独立复检 + cmd_run 校验前置）
- lease 心跳续约（长跑不再过期形成双写者）；心跳线程 Store 构造失败重试+耗尽诚实置 lost；强制接管审计如实
- task_id slug 白名单：judge argv 与证据写盘两处路径穿越封死（eval adopt 第三方包面）
- 看板 405 前排空请求体（Windows 晚到 body RST 吞响应）+ GET 异常兜底 500 + 连接超时 30s
- `goal delete` / `eval freeze` 审计行补齐（破坏性操作审计，AC-G-3）
- 收尾轮 provider 故障：记 crash 台账行 + 退出码 2（不再裸 traceback 退 1）
- 路径穿越守卫补齐：read_ledger 读侧 / compare 报告名 / eval_id 五点位前置校验 / eval new 非法 id 零残留
- interrupt 中断时全部剩余 tool_use 补配对信封（消息列表可回放、wire 有效）
- ledger 追加 fsync + iter 单调校验；trial/approval id 统一 UUIDv7；anthropic 流式解析 message_start 取 input_tokens

### Removed

- 旧 Python 版 optimize-loop 模板（`src/mloop/assets/optimize_loop.py`）——由六模板 JSON 资产替代（`src/mloop/assets/templates/`）

### Unverified

- 真实模型冒烟仅智谱一端点一次（glm-4-flash，13 tokens，成功）；其他 provider/模型组合未实测（接入路径与 OpenAI 兼容端点一致）
- 看板页面 JS 无浏览器级断言（端点面/payload 同源性已断言；是否升级浏览器门待人裁）
- Windows 安全软件对 %TEMP% sqlite 锁的残余单发（Defender 排除后未复发；升级判据在册 flaky-ledger 第 5 行）
- judge 沙箱化（第三方判据在 judge 进程内执行工作区代码的奖励黑客面）：设计要点已登记（judge-adopt-policy.md），实现列后续里程碑
