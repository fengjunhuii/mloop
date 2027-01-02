# Changelog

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
