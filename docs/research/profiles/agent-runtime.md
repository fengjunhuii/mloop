# 候选画像：agent-runtime

> 深度对比模式候选档案 ｜ 调研日期：2026-12-31 ｜ 版本冻结：commit `a9447bb`（2026-07-23）｜ 证据协议：E-xxx 编号，等级 A=源码 / B=仓内官方文档 / E=推断

## 1. 身份与冻结

| 项 | 值 | 证据 |
|---|---|---|
| 名称 | agent-runtime（PyPI 包名 `agent-runtime`，导入名 `agent_runtime`） | (pyproject.toml:6)[E-001] |
| 一句话定位 | 独立的 agent 运行时核心库：拥有 agent loop、中立 LLM 类型、按 LLMConfig 选择的 provider HTTP 客户端、tool/prompt/cache 原语、协作模式机制、hooks、预算、上下文助手 | (README.md:1-7)[E-002] |
| 层级分类 | **库（Library/SDK）**——非产品、非框架、非范式；被下游产品组合消费 | (README.md:132-143)[E-003] |
| 许可证 | Apache-2.0（LICENSE 文件本身 201 行 Apache 2.0 全文） | (LICENSE:1-4)[E-004] |
| 版本 | pyproject.toml `0.2.7`；(uv.lock 同为 0.2.7)；git tag 最深 `v0.2.6`；`__init__.py.__version__ = "0.2.6"` —— **存在版本漂移**（见 §11 风险） | (pyproject.toml:7)[E-001]、(src/agent_runtime/__init__.py:117)[E-005] |
| git 远端 | `https://github.com/easylink-ai-open/agent-runtime.git`，分支 main | (git remote -v)[E-006] |
| git 活跃度 | 11 个 commit，跨度 2026-06-08 → 2026-07-23（约 6.5 周），此后无提交（截至冻结日约 5 个月未动）；8 个 tag（v0.1.0→v0.2.6）；单一作者 `sycamore <sangyunchang@easylink-ai.com>`（10+1 commits） | (git log)[E-007] |
| 规模 | 50 文件；src 约 3,760 行 + tests 约 1,600 行 ≈ 6,200 行；单一 Python 包，零第三方运行时依赖 | (pyproject.toml:12 dependencies=[])[E-008]、(wc -l)[E-009] |
| 下游消费者 | 仓内文档自述被 `samantha-agent`、`agent-cloud` 以精确版本 pin（`agent-runtime==X.Y.Z`）——同组织（easylink-ai）产品矩阵的核心内核 | (AGENTS.md:97-100)[E-010] |

竞合关系线索：与 loopx（控制面产品）、loop-engineering（模式库）、agent-eval-loop（评测插件）、Agent-Loop-Skills（技能包）不在同一层——它是这批候选中唯一的**纯代码级运行时库**，可作为其他方案的底层组件（互补关系为主）。

## 2. 核心理念

- **「机制，不是策略」（Mechanism, not policy）**：内核提供框架（loop、预算、协作机制、hooks、压缩机制），产品层填内容（具体工具、提示词、协作模式定义、持久化）。AGENTS.md 明文警告「想『顺手在这里硬编码 plan-mode 工具』时，停——那属于产品层」 [E-011]。
- **零依赖 invariant**：`dependencies = []`[E-008]；AGENTS.md 立为硬规则——永不 import 数据库/ORM（sqlalchemy）、Web 框架（fastapi/uvicorn）、任何产品包；内置 provider 客户端用标准库 `urllib` 实现而非 SDK [E-011]。
- **Provider 中立 invariant**：loop 永不引用 OpenAI/Anthropic 的 dict 键（`tool_calls`/`input_schema` 等）；所有 provider 形状只存在于 `llm/openai.py`/`llm/anthropic.py` 两个纯转换器；新 provider = 新增一个 `llm/<name>.py` 转换器，不在 loop 里特判 [E-011]。
- **无持久化耦合**：`TurnResult` 只带 messages+metadata，没有 Session 字段；持久化是产品的职责 [E-003][E-011]。
- **动机**（README "Why"）：loop、上下文估算、迭代预算、协作模式、hooks 是稳定可复用逻辑，绑死在产品包/数据库/Web 服务器上会不可复用 [E-002]。
- **协议注入架构**：四个核心扩展点（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy）全部是 `typing.Protocol` + Noop/Static 默认实现，内核单测可在零产品接线下自转 (protocols.py:1-8)[E-012]。

## 3. 功能树（成熟度标注）

```text
agent-runtime (库)
├── Agent 入口 ─────────────── 原生 / 成熟（v0.1.0 起） [E-013]
│   ├── Agent.ask(message) → TurnResult
│   ├── Agent.continue_turn()（无新 user 消息续跑）
│   └── create_agent(...) 工厂 + model_client_from_config()
├── Agent Loop（编排） ──────── 原生 / 成熟 [E-014]
│   ├── 迭代预算（IterationBudget，max_steps 默认 8，0=无限）
│   ├── 预算耗尽收尾（追加系统指令→禁工具末轮总结）[E-015]
│   ├── 模型调用重试（max_model_retries=2，指数退避封顶 4s）[E-016]
│   ├── 工具错误遏制（异常→{"ok":false,...} 工具消息，可关）[E-017]
│   ├── HITL 暂停（工具抛 WaitingForUserInput → 优雅返回）[E-018]
│   ├── 优雅中断（interrupt_check → interrupted=True 的 TurnResult）[E-019]
│   ├── 重复工具调用折叠（同 id 同参合并，冲突则先失败）[E-020]
│   └── 流式（stream=True + stream_callback；无回调自动回退 complete）[E-021]
├── 中立会话模型 ───────────── 原生 / 成熟 [E-022]
│   ├── Message(role, parts, hidden, metadata) + 便捷构造器
│   ├── ContentPart: TextPart / ImagePart(URL|base64) / ToolCallPart(structured args + raw_arguments) / ToolResultPart(call_id, is_error)
│   └── 多模态输入（user_with_images；OpenAI image_url 与 Anthropic base64/url 双映射）[E-023]
├── 中立 LLM 类型 ──────────── 原生 / 成熟 [E-024]
│   ├── LLMRequest(model, messages, system 顶层, tools, temperature, max_tokens, stream, extra, cache)
│   ├── LLMResponse(parts, stop_reason 归一 6 值, usage 归一, raw, reasoning, reasoning_blocks)
│   ├── 流事件 TextDelta / ToolCallDelta / MessageDone
│   └── PromptCacheSpec（中立缓存断点：tools/system/消息索引/ttl）
├── Provider 客户端（运行时自有 HTTP）── 原生 / 成熟（标准库 urllib，无 SDK）[E-025]
│   ├── openai-chat-completions（含别名归一 openai/openai-chat/...）
│   ├── anthropic-messages（含别名归一；anthropic-version: 2023-06-01）
│   ├── 非流式 POST + SSE 流式解析（两 provider 各自 collector）
│   └── reasoning 支持（OpenAI reasoning_content / Anthropic thinking+signature+redacted_thinking）[E-026]
├── Wire 转换器（纯函数） ──── 原生 / 成熟 [E-027]
│   ├── openai.py：Message→[可能多条 OpenAI 消息]、tool schema→function、finish→stop 映射、usage 解析
│   └── anthropic.py：system 提升为顶层参数、tool 消息折叠为 user+tool_result 块、重复 tool_use/tool_result id 校验、max_tokens 缺省 4096、cache_control 断点落地 [E-028]
├── 工具原语 ───────────────── 原生 / 成熟 [E-029]
│   ├── ToolSpec(name, description, parameters, effect) + 5 类 ToolEffect（read_only/cache_write/repo_mutating/external_mutating/agent_control）
│   ├── ToolRegistry（装饰器注册、重复名报错、JSON 信封返回 {"ok":bool,...}）
│   └── RegistryToolDispatcher
├── 提示词原语 ─────────────── 原生 / 基础 [E-030]
│   └── PromptParts(base/profile/skills/environment) + PromptProvider 分节拼装；无模板引擎/版本管理
├── 缓存策略 ───────────────── 原生 / 成熟（v0.2.2-v0.2.3 迭代）[E-031]
│   ├── PromptCacheStrategy：OpenAI 走 prompt_cache_key 注入；Anthropic 走 cache_control（tools+system+滚动末条断点，5m/1h ttl）
│   └── extract_usage：双 provider 口径对齐（OpenAI prompt 含缓存、Anthropic input 不含需补和），输出 CacheUsageInfo(hit_ratio)
├── 协作模式（机制） ────────── 原生 / 成熟 [E-032]
│   ├── CollaborationMode(name, developer_instructions, blocked_tools, blocked_effects)
│   ├── tool_allowed 双维校验（名字 + effect 类）
│   └── mode 指令以 <system-reminder> 包裹注入为 user 消息；不定义任何具体模式
├── Hooks 生命周期 ─────────── 原生 / 成熟 [E-033]
│   └── 6 钩点：on_messages_initialized / before_model_request(可改写请求) / after_model_response / before_tool_call(可改参) / after_tool_call(可改果) / after_turn(可改文)；CompositeAgentHooks 链式组合
├── 上下文管理 ─────────────── 原生 / 成熟（估算=启发式）[E-034]
│   ├── 估算：chars/4 + 每消息 8 开销 + 图片扁平 768；中立 Message 与 dict 双口径
│   └── 压缩：Compactor 协议 + NoopCompactor（默认零调用）+ SummarizingCompactor（head/tail 保留、中段模型摘要、tool-pair 安全、孤 result 清除）
└── 子代理控制面 ───────────── 原生 / 实验→基础（v0.2.0 新增）[E-035]
    ├── AgentControl：spawn/run/start_run/wait/send_message/list/read/close；max_depth=2、每代理 max_children=8
    ├── AgentStatus 7 态（created/idle/running/waiting/completed/errored/closed）状态机
    ├── 历史策略 4 种（empty/summary/selected/full）
    ├── 进程内 Mailbox（RLock 线程安全）+ AgentStore（InMemory，可换持久实现）+ Runner（同步 / ThreadPool 4 worker）
    └── SubagentToolDispatcher：向模型暴露 8 个工具（spawn/run/send_to/send_to_parent/wait/list/read/close），effect=agent_control
明确不做（产品层职责，库内不存在）：memory/会话持久化、沙箱、channels、云多租户、品牌策略、具体协作模式、具体工具实现 [E-003][E-011]
不支持/UNKNOWN：Gemini等其他 provider 转换器（未实现，扩展点已留）；tool 声明的 strict/schema 校验（无）；异步 async API（全同步阻塞）；并行工具执行（同轮工具串行执行，见 loop.py:249-259）[E-036]
```

## 4. 架构

**实际结构（源码证实）**——分层单向依赖，自上而下只允许向下引用：

```text
┌─ core.py (Agent 入口/装配) ── factory.py ─┐
│                                            ↓
│  loop.py (AgentLoop 纯编排) ──→ protocols.py (四协议边界) ──→ 产品适配器
│   │  budget.py / hooks.py / collaboration.py / config.py / errors.py
│   ↓
│  context/ (estimation + compaction，经 Compactor 协议注入回 loop)
│   ↓
│  messages.py (中立会话模型) ← llm/types.py (中立请求/响应/流类型)
│   ↓
│  llm/clients.py (urllib HTTP) ──→ llm/openai.py / llm/anthropic.py (纯转换器→只依赖 types)
└─ subagents/ (control/dispatcher/mailbox/runners/stores，组合 Agent+AgentLoop，复用同套协议)
```

依赖方向纪律（源码核实）：转换器依赖 types、永不反向 (llm/__init__.py:10)[E-027]；loop 只 import 协议不 import 具体客户端 (loop.py:32-46)[E-014]；subagents 只组合不复刻 loop (control.py:1-28)[E-035]。

**扩展点（四个协议 + 三个可注入件）** [E-012]：
| 协议 | 方法 | 默认实现 | 产品典型用法 |
|---|---|---|---|
| ModelClient | complete / stream | 由 LLMConfig 构建 ConfiguredHTTPModelClient | 测试假模型、自研 provider |
| ToolDispatcher | specs / dispatch | NoopToolDispatcher（无工具） | ToolRegistry 或自研 |
| SystemPromptProvider | build | StaticSystemPrompt("") | 拼 memory/skills/环境 |
| CacheStrategy | prepare / extract_usage | NoopCacheStrategy | PromptCacheStrategy |
| Compactor（构造注入） | should_compact / compact | NoopCompactor | SummarizingCompactor |
| Hooks（构造注入） | 6 钩点 | NoopAgentHooks / Composite | 压缩/策略/审计 |
| interrupt_check（构造注入） | () → bool | None | UI 取消按钮 |

**推导**（E 级）：这是六边形/端口-适配器架构在 agent 领域的一次教科书式落地；内核≈领域纯逻辑，协议≈端口，provider 客户端与 Registry≈内置适配器。

## 5. 源码分析

### 5.1 技术栈与依赖

| 项 | 值 | 证据 |
|---|---|---|
| 语言 | Python ≥3.11（`requires-python`）| (pyproject.toml:10)[E-001] |
| 运行时依赖 | **无**（dependencies=[]）；provider 客户端用 `urllib.request` | [E-008]、(llm/clients.py:12-13)[E-025] |
| 构建 | setuptools≥69，src 布局，含 py.typed（类型标记完整） | (pyproject.toml:2-19)[E-001] |
| 开发工具 | uv（venv+pip，README 开发节）；pytest 手动装（未进 lock） | (README.md:147-152)[E-037]、(uv.lock 仅含本包)[E-009] |
| CI | **无**（仓库无 .github/ 等任何 CI 配置） | (ls -a)[E-038] |
| 并发模型 | 全同步阻塞；唯一并发在 ThreadPoolAgentRunner（子代理后台轮） | (subagents/runners.py:43-69)[E-039] |

### 5.2 目录树（带职责标注，2 级）

```text
src/agent_runtime/
├── __init__.py        # 公共面导出（117 个符号，含 __all__ 全量清单）
├── core.py            # Agent：装配 + ask/continue_turn 公共入口
├── loop.py            # AgentLoop：run 主循环 + 模型/工具/流式/重试/收尾
├── config.py          # AgentConfig（max_steps/温度/流/重试/错误策略/上下文预算）
├── protocols.py       # 四协议 + Noop 默认（内核边界）
├── types.py           # ToolSpec / TokenUsage / ToolCallback
├── messages.py        # Message + 四种 ContentPart（中立会话模型）
├── events.py          # TurnResult / CacheUsageInfo / ToolEvent / 13 个流事件常量
├── errors.py          # AgentLoopInterrupted / WaitingForUserInput / ModelCallError
├── budget.py          # IterationBudget
├── hooks.py           # AgentHooks 协议 + Noop/Composite
├── collaboration.py   # CollaborationMode 机制
├── cache.py           # PromptCacheStrategy（provider-aware）
├── prompting.py       # PromptParts / PromptProvider
├── tools.py           # Tool / ToolRegistry / RegistryToolDispatcher
├── factory.py         # create_agent / model_client_from_config
├── context/
│   ├── estimation.py  # 纯启发式 token 估算（dict + 中立双口径）
│   └── compaction.py  # Compactor 协议 + Noop/Summarizing 实现
├── llm/
│   ├── config.py      # LLMConfig + api 别名归一（白名单 2 家）
│   ├── types.py       # LLMRequest/Response/StreamEvent/StopReason/PromptCacheSpec
│   ├── clients.py     # urllib HTTP 客户端 + SSE 解析 + 双 collector
│   ├── openai.py      # 中立↔OpenAI 纯转换器
│   └── anthropic.py   # 中立↔Anthropic 纯转换器（含角色折叠/缓存断点/唯一 id 校验）
└── subagents/
    ├── types.py       # SubagentConfig/AgentNode/AgentHandle/三协议（Store/Mailbox/Runner）
    ├── control.py     # AgentControl 生命周期控制面
    ├── dispatcher.py  # SubagentToolDispatcher（8 个模型可调工具 + JSON 序列化）
    ├── mailbox.py     # InMemoryMailbox（进程内，RLock）
    ├── runners.py     # SynchronousAgentRunner / ThreadPoolAgentRunner
    └── stores.py      # InMemoryAgentStore（deepcopy 快照）
tests/                 # 10 文件 82 个测试，全 fakes/monkeypatch，无网络无 DB
```

### 5.3 核心调用链（路径:行号 + 关键符号）

**链 1：一次完整 ask 轮（无工具）**
`core.py:87-89 Agent.ask` → 追加 `Message.user` → `core.py:95-124 Agent._run`（装配 `AgentLoop`，传入全部注入件）→ `loop.py:122-152 AgentLoop.run`：
1. `loop.py:123` 建 `IterationBudget(max_steps=config.max_steps)`；
2. `loop.py:124 while budget.consume()`——每步先扣预算再干活；
3. `loop.py:127-128` `_check_interrupted()` → `_request_model(step)`；
4. `loop.py:156-182 _request_model`：`_maybe_compact()`(184-189) → `_build_request()`(191-212：system 提取 + 协作模式指令插队为首批消息 + 按模式过滤工具) → `hooks.before_model_request`(161，可整体改写请求) → `_call_model_with_retry`(175) → `hooks.after_model_response`(176) → `token_usage.add`(178) + `cache_strategy.extract_usage`(179-181)；
5. `loop.py:129 _normalize_tool_calls`（362-397：同 id 同参折叠、冲突抛 `ModelCallError`）；
6. 无工具调用 → `loop.py:133-137` 追加 assistant 消息（含 reasoning metadata）→ `_after_turn`（297-300，hooks.after_turn 可改写最终文本）→ `LoopOutcome`；
7. `core.py:113-124` 组装 `TurnResult`（content/messages/cache_usage/tokens/interrupted/waiting）。

**链 2：一次工具调用的分发与回填**
`loop.py:249-259 _execute_tool_calls`（逐个串行）→ `loop.py:261-293 _invoke_tool`：
1. 263-264 从 dispatcher.specs() 查 `ToolSpec.effect`；
2. 265-269 `tool_allowed(name, mode, effect)` 协作模式双维权限——拒绝时返回 `{"ok":false,...}` JSON 而非异常（模型可见）；
3. 271-273 `hooks.before_tool_call` 可改参；275 发 `tool.started` 事件；
4. 277 `tool_dispatcher.dispatch(name, arguments)`（Registry 路径：tools.py:59-73 → `handler(**arguments)` → JSON 信封 `{"ok":true,"tool":name,"result":...}`）；
5. 280-286 异常遏制：`tool_errors_as_messages=True` 时异常→ `{"ok":false,"error":...,"error_type":...}` 工具消息；`WaitingForUserInput` 例外上抛（278-279）→ 254-257 记录 tool_result 并返回 `waiting_for_user_input=True` 的 LoopOutcome；
6. 288-290 `hooks.after_tool_call` 可改果；292 发 `tool.completed`；258 `Message.tool_result(call.id, result)` 回填会话 → 回到预算循环下一轮模型调用。

**链 3：流式响应事件流转**
`loop.py:214-229 _call_model_with_retry`（request.stream 且有回调时走 219-220 流路径）→ `loop.py:231-245 _consume_stream`：消费 `model_client.stream()` 的 `LLMStreamEvent`；`TextDelta` → 缓冲 + `stream_callback("content.delta", {delta})`(238) + 每块后 `_check_interrupted`(239)（流中可中断）；`MessageDone` → final response；无 done 事件兜底拼 buffer(243-244)。客户端侧：`llm/clients.py:57-75 _OpenAIChatCompletionsHTTPClient.stream`（SSE `[DONE]` 断）或 `:92-110 _AnthropicMessagesHTTPClient.stream`（`message_stop` 断）→ `_post_sse`(157-192，逐行解析 event:/data:) → `_OpenAIStreamCollector.push`(228-244，delta.content/reasoning_content/tool_calls 增量合并) 或 `_AnthropicStreamCollector.push`(290-342，content_block_start/delta 按 index 组装 tool_use/thinking/text 块) → `collector.completion()` 还原完整响应 dict → 交给对应 parse 函数归一。

**链 4（补充）：子代理 spawn→run→收结果**
模型发出 `spawn_subagent` 调用 → `subagents/dispatcher.py:48-58 dispatch` 拦截 `_SUBAGENT_TOOL_NAMES` → `:60-110 _dispatch_subagent_tool` 组装 `SubagentConfig` → `subagents/control.py:79-121 AgentControl.spawn`（深度/子数上限校验 85-88 → `_initial_messages` 按 history_policy 造初始上下文(273-281) → `factory(context)` 造 Agent → 存节点 → `run_immediately` 则 `start_run`）→ `control.py:143-156 _submit_run`（状态→RUNNING、发 `subagent.started`、`runner.submit`）→ `runners.py:12-18 _run_agent`（子 agent.ask，异常吞为 ERRORED，waiting→WAITING）→ `control.py:163-181 _complete_run` 按终态发 completed/waiting/failed 事件。

### 5.4 核心算法

**Agent loop 主算法**（loop.py:122-152）：while 每轮先 `budget.consume()`（预扣制，budget.py:23-27）；模型响应无 tool_calls 即终止（finalize 条件 = 模型自停或预算尽），有则串行执行全部工具后进入下一轮。**预算耗尽**：追加系统消息 `BUDGET_EXHAUSTED_INSTRUCTION`（53-55，常量已导出供下游匹配），再发一轮 `allow_tools=False` 的请求强制总结（302-310）——复杂度 O(max_steps×轮成本)。**异常处理矩阵**：`AgentLoopInterrupted`（用户中断→interrupted TurnResult）、`WaitingForUserInput`（HITL→waiting TurnResult）、其他模型异常（退避重试→`ModelCallError`）、工具异常（遏制为消息）。

**重试与退避**（loop.py:214-229）：attempts = max_retries+1；`time.sleep(min(2**attempt * 0.5, 4.0))` —— 0.5s/1s 封顶 4s；`AgentLoopInterrupted`/`WaitingForUserInput` 不重试直接上抛。

**token 估算**（context/estimation.py）：纯字符启发式——`ceil(len(text)/4)` + 每消息 8 overhead（10-11,63-66）；图片扁平 768/张（80）；无 tokenizer 依赖（声明为 rough 估算，compaction 阈值用）。

**压缩算法**（context/compaction.py:90-136）：`should_compact` = 估算 tokens ≥ max×0.7(默认 threshold_ratio)；`compact` = 保留头部连续 system 消息 + 按 tail_token_ratio=0.3 与 min_tail_messages=6 选尾部（172-194，尾部起点不得落在 tool-result 消息上）→ 中段序列化（工具结果截 500 字符预览，215-227）→ 注入 ModelClient 生成摘要 → 重组为 [head, boundary 系统消息, summary 用户消息, tail] → `_sanitize_tool_pairs`(197-212) 删除调用方已被摘要掉的孤儿 tool result → 原地写回 `messages[:]`。

**缓存策略算法**（cache.py）：OpenAI 路径 = 往 `extra` 注入 `prompt_cache_key=session_id`（自动缓存）；Anthropic 路径 = 中立 `PromptCacheSpec`（mark tools+system+滚动断点在最后一条消息，38-49——多步轮次命中前缀缓存），转换器落地为 `cache_control: {type:ephemeral, ttl?}`（anthropic.py:169-199，含角色折叠后断点回退映射）。`extract_usage` 对齐双口径：OpenAI prompt_tokens 已含缓存、Anthropic input_tokens 不含需 +cached+written（51-82）。

**幂等/安全护栏**：重复 tool call 折叠（loop.py:362-397）——网关偶发重复块同 id 同参→合并执行一次，冲突→**在任何副作用发生前**失败；Anthropic 转换器发送前校验 tool_use/tool_result id 唯一（anthropic.py:142-166）。

## 6. 数据与接口

### 6.1 中立数据模型（全部源码证实）

| 类型 | 关键字段 | 证据 |
|---|---|---|
| `Message` | role(system/user/assistant/tool), parts[], hidden, metadata{}；便捷构造 system/user/user_with_images/assistant_text/tool_result/internal | (messages.py:20-73,77-123)[E-022] |
| `TextPart` / `ImagePart` | text / url+data+media_type（URL 或 base64 二选一） | (messages.py:24-41)[E-022] |
| `ToolCallPart` | id, name, **arguments: dict（结构化，永不 JSON 串）**, raw_arguments（字节级保真回放） | (messages.py:44-54)[E-022] |
| `ToolResultPart` | call_id, content, is_error | (messages.py:57-62)[E-022] |
| `LLMRequest` | model, messages, **system 顶层**, tools[ToolSpec], temperature, max_tokens, stream, extra, cache[PromptCacheSpec] | (llm/types.py:36-45)[E-024] |
| `LLMResponse` | parts, stop_reason(6 归一值), usage(TokenUsage), raw, reasoning, reasoning_blocks | (llm/types.py:48-73)[E-024] |
| `LLMStreamEvent` | TextDelta / ToolCallDelta / MessageDone | (llm/types.py:78-101)[E-024] |
| `TurnResult` | content, messages[], cache_usage[], collaboration_mode, proposed_plan, context_usage, waiting_for_user_input, interrupted, interrupt_reason, prompt/completion_tokens | (events.py:31-53)[E-040] |
| `ToolSpec` | name, description, parameters, effect(默认 read_only) | (types.py:17-29)[E-029] |
| `SubagentConfig/AgentNode/...` | 见 §3 子代理节 | (subagents/types.py)[E-035] |

### 6.2 Provider 转换映射表

| 中立概念 | OpenAI wire | Anthropic wire | 证据 |
|---|---|---|---|
| system | 首条 `{"role":"system"}` 消息 | 顶层 `payload["system"]`（块形式支持 cache_control） | (openai.py:79-81)(anthropic.py:98-127,179-183)[E-027][E-028] |
| tool 声明 | `{"type":"function","function":{name,description,parameters}}` | `{"name",description,input_schema}` | (openai.py:16-24)(anthropic.py:21-26)[E-027] |
| 工具调用 | `tool_calls[].function.arguments`（JSON 串） | `tool_use` 块 `input`（对象） | (openai.py:39-52)(anthropic.py:65-66)[E-027][E-028] |
| 工具结果 | 独立 `{"role":"tool","tool_call_id","content"}` | 折入 user 消息的 `tool_result` 块（连续 tool 消息合并为一条 user） | (openai.py:30-35)(anthropic.py:39-50,106-116)[E-027][E-028] |
| 图片 | `image_url`（URL 或 data: base64） | `image.source`（base64/url；data URL 校验 base64 头） | (openai.py:55-74)(anthropic.py:63-64,70-89)[E-023] |
| 停止原因 | stop/tool_calls/length/content_filter → end_turn/tool_use/max_tokens/error | end_turn/tool_use/max_tokens/stop_sequence 直映 | (openai.py:97-102)(anthropic.py:202-207)[E-027] |
| usage | prompt_tokens/completion_tokens | input_tokens/output_tokens（映射到同名字段） | (openai.py:135-139)(anthropic.py:241-245)[E-027] |
| reasoning | `message.reasoning_content`（非标）→ reasoning | thinking/redacted_thinking 块 → reasoning + reasoning_blocks（多轮工具调用时**原文回放含 signature**，anthropic.py:53-58） | (openai.py:140-147)(anthropic.py:210-254)[E-026] |
| max_tokens | 可缺省 | **必填**，缺省补 4096 | (anthropic.py:132-133)[E-028] |

### 6.3 公开 API 矩阵（`__init__.py` 导出 117 符号 [E-005]，按类归组）

- **入口**：`Agent`（ask/continue_turn）、`create_agent`、`model_client_from_config`
- **配置**：`AgentConfig`、`LLMConfig`（api/model/api_key/base_url/timeout_seconds/max_tokens/headers）
- **协议 4**：ModelClient / ToolDispatcher / SystemPromptProvider / CacheStrategy + Noop 默认 3
- **原语**：Tool/ToolRegistry/RegistryToolDispatcher、PromptParts/PromptProvider、PromptCacheStrategy、IterationBudget
- **协作**：CollaborationMode、DEFAULT_COLLABORATION_MODE、normalize/tool_allowed/mode_prompt_message
- **Hooks**：AgentHooks、AgentHookContext、Noop/Composite
- **错误**：AgentLoopInterrupted、WaitingForUserInput、ModelCallError、BUDGET_EXHAUSTED_INSTRUCTION
- **数据**：Message+4 Part、LLMRequest/Response/StreamEvent、TurnResult/ToolEvent/CacheUsageInfo、13 个 STREAM_* 常量、TokenUsage/ToolSpec/ToolCallback
- **上下文**：Compactor、CompactionResult、Noop/SummarizingCompactor、6 个 estimate_*
- **子代理**：AgentControl、SubagentToolDispatcher、8 工具、AgentStatus、Store/Mailbox/Runner 协议+InMemory/同步/线程池实现，共 24 符号

### 6.4 工作流状态机

- 子代理 `AgentStatus`：created → idle → running → (completed | errored | waiting) → closed；closed 为终态（不可再 spawn/run/send）[E-035]。
- 轮次终态：正常完成 / waiting_for_user_input / interrupted / budget-exhausted-after-final-summary [E-014]。
- 重试/幂等：模型调用退避重试；重复工具调用折叠；Anthropic id 唯一性预校验 [E-016][E-020][E-028]。

## 7. AI 能力

- **Provider 接入深度**：2 家（openai-chat-completions、anthropic-messages），api 字符串带别名归一白名单（config.py:11-26）；第三方 OpenAI 兼容网关经 `base_url` 复用（README Quick start 示例即 DeepSeek 式自建 base_url 场景，README.md:19-33）[E-024][E-025]。
- **流式**：双 provider SSE；OpenAI 增量 tool_calls 合并（clients.py:265-281）；Anthropic input_json_delta/thinking_delta/signature_delta 全支持（clients.py:320-333）[E-025]。
- **工具调用**：完整往返（声明→调用→结构化参数→结果回填→多轮）；并行工具调用支持解析（`_distinct_parallel_tool_calls_are_all_executed` 测试）但**执行串行** [E-036]。
- **多模态**：图片输入（URL/base64/data-URL），双 provider 映射 + 9 个专项测试 [E-023]。
- **Reasoning**：OpenAI reasoning_content 捕获、Anthropic thinking 块捕获 + signature 逐轮回放（多轮工具调用合规要求）；redacted_thinking 保留 [E-026]。
- **Prompt caching**：Anthropic 显式 cache_control（tools/system/滚动末条断点 + 5m/1h TTL）与 OpenAI prompt_cache_key，usage 归一为 CacheUsageInfo(hit_ratio) [E-031]。
- **上下文工程**：估算（启发式）+ 阈值压缩（模型摘要中段）[E-034]。
- **多代理**：子代理控制面（spawn/mailbox/8 工具/深度广度上限/历史策略）——机制级，无编排策略 [E-035]。
- **记忆/会话/RAG**：无（明确产品层职责）[E-003]。

## 8. 部署与运维

- **安装**：`pip install agent-runtime`（零依赖纯 Python，py≥3.11，含 py.typed）；无 CLI、无服务进程、无常驻组件 [E-001][E-037]。
- **嵌入形态**：库内嵌于宿主产品进程；下游以精确版本 pin（`agent-runtime==X.Y.Z`），AGENTS.md 立了版本纪律（公共面变更须同 commit 升版+打 tag；pre-1.0 破坏性/新增一律升 minor）[E-010]。
- **升级/回滚**：tag 齐全（v0.1.0→v0.2.6），回滚=换 pin 版本 [E-007]。
- **可观测性**：标准 `logging`（loop.py:48 logger；重复工具调用有 warning 日志）；TurnResult 带 tokens/cache_usage/context_usage 结构化字段；EventSink/StreamEventSink/事件常量供产品接观测管道（events.py:55-73）[E-040]。无 metrics/tracing 内置。
- **硬件要求**：N/A（纯 CPU 库，模型调用在远端）。

## 9. 测试与质量

| 项 | 值 | 证据 |
|---|---|---|
| 测试文件/函数 | 10 文件 / **82 个测试函数** | (grep def test)[E-041] |
| 覆盖面 | loop 8+8（重复调用折叠/冲突失败/并行解析/预算收尾/协作拦截/回调）、wire 7+18（双 provider 形状/并行 tool_result 合并/重复 id 拒绝/roundtrip 语义一致/reasoning+raw_args 全链路）、cache 13、compaction 5、multimodal 9、HTTP 客户端 5（monkeypatch urlopen）、子代理 6、原语 3 | [E-041] |
| 测试纪律 | 无网络/无 DB/无产品 import；HTTP 边界 monkeypatch；FakeModelClient/FakeToolDispatcher | (AGENTS.md:87-95)[E-037] |
| CI | **无任何 CI 配置**（无 .github/） | (ls -a)[E-038] |
| 已知薄弱 | compaction/estimation 测试偏薄（5 个）；子代理并发竞态未测；无覆盖率门；无 lint/type-check 配置（仅 py.typed 标记） | [E-041][E-042 E 推断] |

## 10. 安全

- **边界划分（明确声明）**：库不含沙箱、不含持久化、不含权限系统；工具执行是进程内直调 `handler(**arguments)`（tools.py:67），**工具实现的隔离/沙箱完全在产品层** [E-003][E-029]。
- **敏感数据**：api_key 以明文存于 `LLMConfig` dataclass 字段，经 header 发送（clients.py:195-213）；无日志脱敏（无任何 key 打印点，也无防打印机制）[E-025][E-042 推断]。
- **模型输出防线**：`<system-reminder>` 包裹协作指令（collaboration.py:50-58）；工具结果以 JSON 信封结构化（true/false ok）；工具错误不静默（错误文本模型可见）——注入防线依赖产品层策略，库内无内容过滤 [E-017][E-032]。
- **副作用控制**：ToolEffect 五类分级 + CollaborationMode 双维封锁（名字+effect 类）是权限机制骨架；`agent_control` effect 专用于子代理工具（dispatcher.py:22）[E-029][E-032][E-035]。
- **子代理资源防线**：max_depth=2 / max_children=8 / 根代理不可关闭 / 关闭态全操作拒绝（control.py:48-51,83-88,250-258）[E-035]。

## 11. 优缺点与风险

**优点（证据支撑）**
1. 零依赖 + 标准库 HTTP：嵌入面极小，供应链风险近零，pip 直装 [E-008][E-025]。
2. 协议注入 + Noop 默认：内核可独立单测，产品接线可渐进替换 [E-012]。
3. Provider 中立做得彻底：中立类型/wire 转换器分层，双 provider roundtrip 有「语义一致」专项测试（test_wire.py:151）[E-027][E-041]。
4. 生产关注点齐：重试/错误遏制/HITL/中断/流式/缓存/压缩/预算，全部有对应测试 [E-014][E-041]。
5. 字节级工具参数保真（raw_arguments 回放，防网关重序列化破坏）与重复调用折叠——少见但实用的边界处理 [E-020][E-022]。
6. 版本纪律明确（下游 pin 依赖，tag/commit 同步规则成文）[E-010]。

**缺点与风险**
1. **版本漂移（已证实）**：pyproject/uv.lock=0.2.7、`__version__`=0.2.6、tag 最深 v0.2.6——按其自订版本纪律（AGENTS.md:97-112），v0.2.7 应有 tag 而没有；下游精确 pin 会踩到不一致 [E-001][E-005][E-010]。
2. **单点维护（已证实）**：11 commits 全部一人（sycamore）一个半月窗口，2026-07-23 后零提交——bus factor=1，活跃度存疑 [E-007]。
3. **无 CI（已证实）**：82 个测试只能本地手跑，回归保障靠纪律 [E-038][E-041]。
4. 全同步阻塞 API（已证实）：高并发产品需自建线程/进程编排；异步生态（asyncio）无入口 [E-039]。
5. 串行工具执行（已证实）：同响应多工具调用逐个跑，长工具会拖轮次 [E-036]。
6. 估算精度（已证实设计取舍）：chars/4 启发式对中文/CJK（约 0.6-0.7 token/字）会显著低估，压缩阈值可能失准——CJK 场景需产品自调 [E-043 推断+设计取舍声明 estimation.py:1]。
7. 文档薄（已证实）：无 docs/、无 CHANGELOG、无示例目录；API 靠 README+AGENTS.md+docstring [E-044]。
8. 子代理面成熟度（已证实为 v0.2.0 新增）：Runner 的 wait(timeout=0) 竞态语义、mailbox 触发轮与 root defer 交互等仅有 6 个测试，生产化程度 UNKNOWN [E-035][E-041]。

## 12. 证据登记表

| ID | 主张 | 来源 | 等级 | 状态 |
|---|---|---|---|---|
| E-001 | 包名/版本0.2.7/py≥3.11/零依赖/setuptools | pyproject.toml:2-19 | A | verified |
| E-002 | 定位与 Why | README.md:1-16 | B | verified |
| E-003 | 产品层边界清单（memory/sessions/sandbox/channels/持久化在库外） | README.md:132-143 | B | verified |
| E-004 | Apache-2.0 | LICENSE:1-4（全文 201 行） | A | verified |
| E-005 | `__version__="0.2.6"`、导出 117 符号 | src/agent_runtime/__init__.py:117,119-226 | A | verified |
| E-006 | git 远端 easylink-ai-open/agent-runtime | git remote -v | A | verified |
| E-007 | 11 commits（2026-06-08→07-23）、8 tags、单作者 | git log / rev-list / tag -l | A | verified |
| E-008 | dependencies=[] | pyproject.toml:12 | A | verified |
| E-009 | 50 文件/约 6200 行；uv.lock 仅含本包 | wc -l / uv.lock:1-15 | A | verified |
| E-010 | 版本纪律与下游 pin（samantha-agent、agent-cloud） | AGENTS.md:97-112 | B | verified |
| E-011 | 硬规则：无产品依赖/机制非策略/模块地图/provider 中立 invariant | AGENTS.md:1-119 | B | verified |
| E-012 | 四协议+Noop 默认 | protocols.py:1-95 | A | verified |
| E-013 | Agent 入口 ask/continue_turn/create_agent | core.py:87-93; factory.py:23-77 | A | verified |
| E-014 | loop 主循环/预算/收尾/装配方 | loop.py:122-152; core.py:95-124 | A | verified |
| E-015 | 预算耗尽指令+禁工具末轮 | loop.py:53-55,302-310 | A | verified |
| E-016 | 重试次数默认2/退避 min(2^n*0.5,4) | loop.py:214-229; config.py:17 | A | verified |
| E-017 | 工具异常→JSON 工具消息（可关） | loop.py:280-286; config.py:18 | A | verified |
| E-018 | HITL WaitingForUserInput→优雅返回 | errors.py:16-27; loop.py:254-257 | A | verified |
| E-019 | interrupt_check→interrupted TurnResult | loop.py:347-357,312-316 | A | verified |
| E-020 | 重复工具调用折叠/冲突先失败 | loop.py:362-397 | A | verified |
| E-021 | 流式+无回调回退 complete | loop.py:231-245; README.md:107-109 | A/B | verified |
| E-022 | 中立会话模型与 raw_arguments 保真 | messages.py:20-123 | A | verified |
| E-023 | 多模态双 provider 映射+data URL 校验 | openai.py:55-74; anthropic.py:70-89; tests/test_multimodal.py | A | verified |
| E-024 | 中立 LLM 类型/StopReason 归一/LLMConfig+别名归一 | llm/types.py:16-101; llm/config.py:8-48 | A | verified |
| E-025 | urllib HTTP 客户端/SSE 解析/双 collector/header 组装 | llm/clients.py:20-372 | A | verified |
| E-026 | reasoning 双 provider 支持+signature 回放+redacted | llm/openai.py:140-147; llm/anthropic.py:53-58,210-254; clients.py:306-333 | A | verified |
| E-027 | OpenAI 转换器全映射 | llm/openai.py:16-161 | A | verified |
| E-028 | Anthropic 转换器/角色折叠/max_tokens 4096/id 唯一校验/缓存断点落地 | llm/anthropic.py:21-267 | A | verified |
| E-029 | ToolEffect 五类/ToolRegistry JSON 信封 | tools.py:9-84; types.py:17-29 | A | verified |
| E-030 | PromptParts/PromptProvider 分节拼装 | prompting.py:7-45 | A | verified |
| E-031 | PromptCacheStrategy 双 provider 口径+usage 对齐 | cache.py:16-96 | A | verified |
| E-032 | CollaborationMode 机制/system-reminder 注入 | collaboration.py:16-60 | A | verified |
| E-033 | AgentHooks 6 钩点+Composite 链式 | hooks.py:14-115 | A | verified |
| E-034 | 估算(chars/4,+8,图768)+压缩(0.7/0.3/6,tool-pair 安全) | context/estimation.py:10-96; context/compaction.py:59-227 | A | verified |
| E-035 | 子代理控制面（7 态/8 工具/上限/4 历史策略/InMemory 三件套/双 Runner） | subagents/*.py 全部 | A | verified |
| E-036 | 并行工具调用可解析但执行串行 | loop.py:249-259; tests/test_core_loop.py:134 | A | verified |
| E-037 | 开发流程 uv+pytest/测试纪律 | README.md:145-155; AGENTS.md:87-95 | B | verified |
| E-038 | 无 CI 配置 | 仓库根 ls -a（无 .github 等） | A | verified |
| E-039 | 全同步/唯一并发点 ThreadPoolAgentRunner(4) | subagents/runners.py:43-69 | A | verified |
| E-040 | TurnResult 字段/13 流事件常量/双 Sink | events.py:14-73 | A | verified |
| E-041 | 82 测试函数/覆盖面分布 | tests/*.py grep | A | verified |
| E-042 | 无日志脱敏机制/无 lint 配置 | 全源码通读 | A | partial |
| E-043 | CJK 低估风险（chars/4 对中文偏低） | estimation.py:10,63-66 + 常识推断 | E | unverified |
| E-044 | 无 docs/CHANGELOG/examples | 仓库文件清单 | A | verified |

**覆盖率自评**：src/ 全量精读（26/26 文件），tests/ 全部清单+抽样语义，docs 全量（README/AGENTS/CLAUDE）。GitHub 端外部数据（star/issue/fork 现状）不在本档案口径内（仅本地证据）。
