# 任务包：M1 内核 + 评测门（M1-kernel-eval-tasks）

> REQUIRED：执行者走 dev-loop 八步迷你循环——每 TASK 步 2 实现→步 3 离线单测→步 4 门禁（`python scripts/gate.py`）→状态行当场回写；全包闭环后阶段级步 6/7/8。
> Goal：MLoop 内核（loop 执行器+双 provider）与评测门（冻结/打分/对比）达到 AC-M1-1..7。
> Architecture：端口-适配器四协议注入（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy），内核零运行时依赖。
> Tech Stack：Python 3.12 标准库（urllib/sqlite3/json/hashlib），dev 工具 pytest/ruff/mypy。
> 对账：规格估算 15-25 人日 → 取中值 20 人日 ÷ 14 TASK = 1.43 ≤ 1.5 ✓。
> 方案确认：本包经用户 2027-01-01「开始动工」授权，TASK 顺序即依赖图，串行单任务执行。

## ITEM 清单（来自规格原文，26 条）

| ITEM | 类型 | 一句话描述 | AC |
|---|---|---|---|
| ITEM-1 | 后端 | 中立消息类型 Message/TextPart/ImagePart/ToolCallPart/ToolResultPart | — |
| ITEM-2 | 后端 | LLM 中立类型 LLMRequest/LLMResponse/LLMStreamEvent/StopReason 六值归一 | — |
| ITEM-3 | 后端 | LLMConfig + api 别名归一（openai-chat-completions/anthropic-messages） | — |
| ITEM-4 | 后端 | OpenAI wire 适配器（消息/工具/停止原因/usage 双向映射） | AC-M1-2 |
| ITEM-5 | 后端 | Anthropic wire 适配器（system 顶层/角色折叠/id 唯一校验/max_tokens 补 4096） | AC-M1-2 |
| ITEM-6 | 后端 | urllib HTTP 客户端 + SSE 解析 + 双流 collector + reasoning 捕获 | AC-M1-2 |
| ITEM-7 | 测试 | roundtrip 语义一致性（含 reasoning 与多模态用例） | AC-M1-2 |
| ITEM-8 | 后端 | ToolSpec 五类副作用 + ToolRegistry + JSON 信封 | — |
| ITEM-9 | 后端 | 四注入协议 + Noop 默认（内核零接线可单测） | — |
| ITEM-10 | 后端 | IterationBudget + 终止四型 budget/patience/threshold/dry | — |
| ITEM-11 | 后端 | AgentLoop 主循环（扣预算→调模型→分发工具→门控判定→台账事件） | — |
| ITEM-12 | 后端 | 模型重试退避（2 次封顶 4s）+工具异常遏制+HITL+优雅中断 | — |
| ITEM-13 | 后端 | 预算耗尽禁工具总结轮 | AC-M1-3 |
| ITEM-14 | 后端 | CJK 感知 token 估算（拉丁≈chars/4、CJK≈chars/1.5、图片 768） | — |
| ITEM-15 | 后端 | 阈值压缩（0.7 触发、tool-pair 安全、中段摘要经 ModelClient） | — |
| ITEM-16 | 后端 | Eval 数据模型（eval_id/signal_type/task_count/冻结四字段）+6.1 校验规则 | — |
| ITEM-17 | 后端 | 有效性三检查（参考解满分/起点最低分/首命令可跑）+必败捷径预览 | — |
| ITEM-18 | 后端 | 冻结 sha256 摘要+篡改→invalid+受控修复通道 | AC-M1-4 |
| ITEM-19 | 后端 | 本地进程 runner（子进程+600s 超时+资源退出码区分） | — |
| ITEM-20 | 后端 | trial 五态互斥（scored/judge_pending/evaluator_error/runtime_failure/unscored） | AC-M1-5 |
| ITEM-21 | 后端 | Wilson 95% CI+对比报告（完成数/路由漂移/<10 警告/不清晰协议） | — |
| ITEM-22 | 后端 | 防作弊基线（评测目录写门/结果文件完整性/分数文件防植入/报告转义） | — |
| ITEM-23 | 测试 | G1 注入测试 ≥20 变体（tests/acceptance/test_g1_injection.py） | AC-M1-1 |
| ITEM-24 | 数据 | SQLite 存储层（goals/todos/evals/trials/approvals/defaults 六表+schema 版本） | — |
| ITEM-25 | 后端 | CLI 六命令 init/eval/goal/run/compare/status（argparse，--json，退出码 0/1/2） | AC-M1-7 |
| ITEM-26 | 测试 | optimize-loop 模板 + demo-repo 端到端（init→eval→freeze→goal→run→compare） | AC-M1-6 |

## File Structure（全量 Create 清单，与各 TASK D 节对账）

```
NEW src/mloop/errors.py            NEW src/mloop/messages.py       NEW src/mloop/protocols.py
NEW src/mloop/types.py             NEW src/mloop/tools.py          NEW src/mloop/budget.py
NEW src/mloop/hooks.py             NEW src/mloop/loop.py           NEW src/mloop/agent.py
NEW src/mloop/llm/__init__.py      NEW src/mloop/llm/config.py     NEW src/mloop/llm/types.py
NEW src/mloop/llm/clients.py       NEW src/mloop/llm/openai.py     NEW src/mloop/llm/anthropic.py
NEW src/mloop/context/__init__.py  NEW src/mloop/context/estimation.py
NEW src/mloop/context/compaction.py
NEW src/mloop/evals/__init__.py    NEW src/mloop/evals/model.py    NEW src/mloop/evals/checks.py
NEW src/mloop/evals/freeze.py      NEW src/mloop/evals/runner.py   NEW src/mloop/evals/stats.py
NEW src/mloop/evals/guard.py       NEW src/mloop/storage.py        NEW src/mloop/cli.py
NEW src/mloop/assets/__init__.py   NEW src/mloop/assets/optimize_loop.py
NEW tests/test_messages.py         NEW tests/test_llm_types.py     NEW tests/test_wire_openai.py
NEW tests/test_wire_anthropic.py   NEW tests/test_wire_roundtrip.py NEW tests/test_clients.py
NEW tests/test_tools.py            NEW tests/test_loop.py          NEW tests/test_context.py
NEW tests/test_evals_model.py      NEW tests/test_evals_checks.py  NEW tests/test_evals_freeze.py
NEW tests/test_evals_runner.py     NEW tests/test_evals_stats.py   NEW tests/test_evals_guard.py
NEW tests/test_storage.py          NEW tests/test_cli.py
NEW tests/acceptance/test_g1_injection.py          NEW tests/acceptance/__init__.py
NEW tests/fixtures/demo-repo/**                    NEW tests/fixtures/fake_provider.py
NEW assets/templates/optimize-loop/**（模板资产，随包分发）
```

## Execution Strategy

串行单任务（默认纪律）；写集无并行车道。依赖链：TASK-1→2→3→4（wire 闭环）→5→6→7（内核闭环）→8→9→10（评测门闭环）→11→12（存储/CLI）→13（模板）→14（端到端汇总）。语义拼装点：动线「优化循环全链」= TASK-4+6+8+9+11+12+13 拼装，由 TASK-14 端到端验收兜底；横切关注点「零运行时依赖」由 test_zero_deps.py 每个 TASK 的门禁自动复验。

## TASK-1: 消息与中立类型【完成 2027-01-01】（gate PASSED：pytest 17 passed / ruff / mypy；AC 承接 B1-B5 全过）

- **A 背景**：MLoop 内核的地基——一切会话数据用中立类型表达，永不出现 provider 字典形状（规格原则 A2）。本 TASK 建 messages/llm 类型/协议/errors 四个无逻辑模块，是 TASK-2/3 wire 适配器与 TASK-6 loop 的编译依赖。
- **B 验收**：B1 Message 四类 Part 构造与便捷构造器可用；B2 StopReason 六值归一（end_turn/tool_use/max_tokens/stop_sequence/content_filter/error）；B3 四协议 + Noop 默认可实例化；B4 异常三型（ModelCallError/AgentLoopInterrupted/WaitingForUserInput）可抛可捕；B5 ruff/mypy 全绿。
- **C 必读**：docs/specs/mloop.md:44-77（F1 范围）；src/mloop/__init__.py:1-11（现状仅版本）。
- **D 改动**：NEW src/mloop/types.py（ToolSpec+五类 ToolEffect 枚举+TokenUsage）；NEW src/mloop/messages.py（Message+四 Part+便捷构造器 user_with_images/tool_result/internal）；NEW src/mloop/llm/__init__.py、llm/types.py（LLMRequest/LLMResponse/LLMStreamEvent/StopReason/PromptCacheSpec）；NEW src/mloop/protocols.py（ModelClient/ToolDispatcher/SystemPromptProvider/CacheStrategy 四 Protocol+Noop/Static 默认）；NEW src/mloop/errors.py；NEW tests/test_messages.py、tests/test_llm_types.py。
- **E 内嵌摘录**：规格 5.2 字段口径——ToolSpec(name/description/parameters/effect)，effect 五类=read_only/cache_write/repo_mutating/external_mutating/agent_control；StopReason 归一集={end_turn,tool_use,max_tokens,stop_sequence,content_filter,error}；LLMRequest(model,messages,system 顶层,tools,temperature,max_tokens,stream,extra,cache)；LLMResponse(parts,stop_reason,usage,raw,reasoning,reasoning_blocks)。
- **F 顺序**：types→messages→llm/types→protocols→errors→tests→gate。
- **G 验证**：`python scripts/gate.py` 输出 gate PASSED；`python -m pytest -q tests/test_messages.py tests/test_llm_types.py -q` 全绿。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 仓的 Python 3.12 开发者。目标=按 D 清单新建七个类型模块与两个测试文件。背景=零依赖内核地基，所有类纯 dataclass/Enum/Protocol，禁止 import 任何第三方。不要做=不实现 loop/wire/HTTP（后续 TASK）。必须先阅读=docs/specs/mloop.md 的 3.1 F1 与 5.2 实体节。改动要求=每个公开类带 docstring 一行；mypy 通过。验收=python scripts/gate.py 输出 gate PASSED。汇报=列出新建文件+gate 输出末行。

## TASK-2: OpenAI wire 适配器【完成 2027-01-01】（gate PASSED：pytest 30 passed / ruff / mypy；B1-B8 全过 + mutation 抽查通过）

- **A 背景**：中立类型与 OpenAI Chat Completions 线格式互转的纯函数层；TASK-1 的直接消费方，与 TASK-3 合成 roundtrip 闭环的前半。
- **B 验收**：B1 system→首条 system 消息；B2 工具声明→function 形；B3 工具调用 arguments JSON 串→结构化 dict；B4 工具结果→role:tool 消息；B5 图片→image_url（URL/base64/data-URL）；B6 停止原因映射（stop/tool_calls/length/content_filter→归一值）；B7 usage 解析（prompt 含缓存口径）；B8 reasoning_content 捕获。
- **C 必读**：docs/specs/mloop.md:44-77；src/mloop/messages.py 与 src/mloop/llm/types.py（TASK-1 产出，以实际文件为准）。
- **D 改动**：NEW src/mloop/llm/openai.py（request_to_wire/response_from_wire 两入口纯函数）；NEW tests/test_wire_openai.py。
- **E 内嵌摘录**：OpenAI 形状——工具声明 {"type":"function","function":{name,description,parameters}}；工具调用 tool_calls[].function.arguments 为 JSON 字符串；工具结果独立消息 {"role":"tool","tool_call_id","content"}；图片 {"type":"image_url","image_url":{"url"}}；停止映射 stop→end_turn、tool_calls→tool_use、length→max_tokens、content_filter→content_filter。
- **F 顺序**：前置 TASK-1；openai.py→tests→gate。
- **G 验证**：`python -m pytest -q tests/test_wire_openai.py` 全绿；`python scripts/gate.py` PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop wire 层开发者。目标=按 D 新建 llm/openai.py 纯函数适配器与测试。背景=TASK-1 已有中立类型（读 src/mloop/messages.py、src/mloop/llm/types.py）。不要做=不碰 anthropic/HTTP/loop。必须先阅读=上述两个类型文件全文。改动要求=纯函数、零依赖、双向可逆。验收=test_wire_openai.py 全绿+gate PASSED。汇报=文件清单+用例数。

## TASK-3: Anthropic wire 适配器【完成 2027-01-01】（gate PASSED：pytest 43 passed / ruff / mypy；B1-B6 全过 + mutation 抽查通过）

- **A 背景**：Anthropic Messages 线格式适配；system 提升顶层、工具结果折叠进 user、reasoning signature 回放是与 OpenAI 形状差异最大的部分。
- **B 验收**：B1 system→顶层 payload["system"]；B2 连续 tool 消息折叠为单条 user+tool_result 块；B3 发送前 tool_use/tool_result id 唯一性校验（重复抛 ModelCallError）；B4 max_tokens 缺省补 4096；B5 thinking/redacted_thinking 块→reasoning+reasoning_blocks 且 signature 原文回放；B6 cache_control 断点落地。
- **C 必读**：同 TASK-2 的 C。
- **D 改动**：NEW src/mloop/llm/anthropic.py；NEW tests/test_wire_anthropic.py。
- **E 内嵌摘录**：Anthropic 形状——system 为顶层参数（块形式支持 cache_control）；tool_result 折入 user 消息 content 块；tool_use 块 input 为对象（非 JSON 串）；max_tokens 必填缺省补 4096；停止 end_turn/tool_use/max_tokens/stop_sequence 直映。
- **F 顺序**：前置 TASK-2；anthropic.py→tests→gate。
- **G 验证**：同 TASK-2 模式，test_wire_anthropic.py 全绿+gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：同 TASK-2 模式，替换为 anthropic 形状与六条验收。

## TASK-4: roundtrip 一致性测试（AC-M1-2 闭环）【完成 2027-01-01】（gate PASSED：pytest 51 passed；B1-B3 全过——AC-M1-2 ✅；FakeProvider fixture 就位）

- **A 背景**：AC-M1-2 的验收载体——中立→wire→解析回中立，字段语义逐项一致；reasoning 与多模态必须有专项用例。
- **B 验收**：B1 三类消息（纯文本/工具往返/多模态图片）双 provider roundtrip 逐字段一致；B2 reasoning（OpenAI reasoning_content 与 Anthropic thinking+signature）roundtrip 保真；B3 双 provider 对同一中立请求产出各自 wire 后，解析回的中立请求语义等价。
- **C 必读**：src/mloop/llm/openai.py、src/mloop/llm/anthropic.py（TASK-2/3 产出）。
- **D 改动**：NEW tests/test_wire_roundtrip.py；NEW tests/fixtures/fake_provider.py（离线 FakeModelClient，TASK-6 复用）。
- **E 内嵌摘录**：AC-M1-2 原文——「中立 Message→openai/anthropic wire→解析回中立，字段语义一致（含 reasoning 与多模态用例）」。
- **F 顺序**：前置 TASK-3；roundtrip 测试→gate。
- **G 验证**：`python -m pytest -q tests/test_wire_roundtrip.py` 全绿；gate PASSED。状态行回写后 AC-M1-2 达成。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 测试开发者。目标=写 roundtrip 属性测试与 fake provider。背景=TASK-2/3 两适配器已在仓。不要做=不改适配器实现（发现 bug 回报不自行修）。必须先阅读=llm/openai.py 与 anthropic.py 全文。改动要求=仅新增测试与 fixture。验收=roundtrip 全绿。汇报=用例清单。

## TASK-4B: LLMConfig、urllib HTTP 客户端与智谱接入【完成 2027-01-01】（gate PASSED：pytest 68 passed / ruff / mypy；B1-B4 全过——别名归一/离线请求形状/SSE 双格式/key 不进 repr 与异常）

- **A 背景**：wire 适配器（TASK-2/3）还缺发出真 HTTP 的客户端与配置入口——ITEM-3（LLMConfig+api 别名）与 ITEM-6（urllib+SSE+collector）原包漏列，本 TASK 补上；用户 2027-01-01 授权真实 LLM key（智谱优先，OpenAI 兼容端点）。
- **B 验收**：B1 LLMConfig(api/model/api_key/base_url/timeout_seconds=600/max_tokens/headers) + 别名归一白名单（openai-chat-completions/anthropic-messages/zhipu→openai 兼容默认 base_url=https://open.bigmodel.cn/api/paas/v4/）；B2 ConfiguredHTTPClient.complete 用 monkeypatch urlopen 离线测试（请求形状/超时传递/header 组装/非 2xx→ModelCallError）；B3 SSE 流式解析（data: 行累积、[DONE]/message_stop 终止）离线测试；B4 密钥纪律：key 只经参数/env/外部配置文件传入，任何日志/异常/repr 不含 key（测试断言 str(error) 与 repr 不含 key 子串）。
- **C 必读**：src/mloop/llm/types.py、src/mloop/llm/openai.py、src/mloop/llm/anthropic.py。
- **D 改动**：NEW src/mloop/llm/config.py、src/mloop/llm/clients.py；NEW tests/test_llm_config.py、tests/test_llm_clients.py。
- **E 内嵌摘录**：智谱=OpenAI 兼容 chat/completions；超时显式传（后端红线 #2）；密钥不进代码/日志/提交（dev-loop 红线）；用户凭证外部文件 C:\fengjunhuii\mllm\llm_config.json（仓外，勿复制入仓）。
- **F 顺序**：前置 TASK-2/3；config→clients→tests→gate。
- **G 验证**：两测试文件全绿（零网络）；gate PASSED。真实冒烟（可选，消费 key）不在本 TASK——归开发期显式开关验证。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop HTTP 层开发者。目标=按 D 建配置与客户端。背景=TASK-2/3 适配器已在仓（读 llm/types.py 与两个 wire 文件）。不要做=不碰 loop/CLI；不把任何 key 写进仓/测试/日志。必须先阅读=llm/types.py 全文与 openai.py 的请求形状。改动要求=urllib 标准库；超时显式；SSE 逐行解析。验收=monkeypatch 离线用例全绿。汇报=文件清单+用例数。

## TASK-5: 工具原语与注入协议完整化【完成 2027-01-01】（gate PASSED：pytest 77 passed / ruff / mypy；B1-B4 全过 + mutation 抽查通过：tool_allowed 恒真变异→test_b4 红→还原绿，读数 tmp/mutation-r2/）

- **A 背景**：loop 的工具面——五类副作用分级是安全模型骨架（规格 A4/X6a 依赖），ToolRegistry 的 JSON 信封是错误遏制的数据契约。
- **B 验收**：B1 ToolRegistry 装饰器注册、重名抛错；B2 dispatch 返回 {"ok":true,"tool","result"} / {"ok":false,"error","error_type"} 信封；B3 effect 五类齐备且 spec 可查；B4 协作模式双维封锁（名字+effect 类）纯函数 tool_allowed 可单测。
- **C 必读**：src/mloop/types.py、src/mloop/protocols.py（TASK-1 产出）。
- **D 改动**：NEW src/mloop/tools.py（Tool+ToolRegistry+RegistryToolDispatcher）；NEW src/mloop/collaboration.py（CollaborationMode+tool_allowed+mode_prompt_message，<system-reminder> 包裹）；NEW tests/test_tools.py。
- **E 内嵌摘录**：副作用五类=read_only/cache_write/repo_mutating/external_mutating/agent_control；信封成功={"ok":true,"tool":name,"result":...}；失败={"ok":false,"error":...,"error_type":...}。
- **F 顺序**：前置 TASK-4；tools→collaboration→tests→gate。
- **G 验证**：test_tools.py 全绿；gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 工具层开发者。目标=按 D 建工具注册与协作封锁。背景=TASK-1 类型已在仓。不要做=不实现 loop 调度。必须先阅读=src/mloop/types.py、protocols.py。改动要求=信封字段逐字一致。验收=test_tools.py 全绿。汇报=同前。

## TASK-6: 预算、AgentLoop 主循环与收尾轮（AC-M1-3）【完成 2027-01-01】（gate PASSED：pytest 99 passed / ruff / mypy；B1-B7 全过——预扣预算/四型终止/退避重试 0.5-1.0s/工具遏制/HITL waiting/中断/禁工具收尾轮(mutation: 收尾轮 tools=[] 断言变异→红→还原绿)+13 事件常量+hooks 六钩点）

- **A 背景**：内核心脏——预扣预算循环、模型调用重试、工具串行分发、门控判定、HITL/中断、预算耗尽禁工具总结轮（AC-M1-3 验收点）。
- **B 验收**：B1 预扣制预算（consume 先扣后干）；B2 终止四型可判定（budget/patience/threshold/dry）；B3 模型异常退避重试 2 次（0.5s 起、min(2^n*0.5,4.0) 封顶）后抛 ModelCallError；B4 工具异常转 {"ok":false} 消息且 WaitingForUserInput 上抛转 waiting 结局；B5 interrupt_check 命中→interrupted 结局；B6 预算耗尽→追加系统收尾指令→allow_tools=False 末轮→总结进入 TurnResult（AC-M1-3，FakeProvider 断言无网络）；B7 台账事件（loop.started/tool.started/tool.completed/loop.finished 常量）经 EventSink 可收。
- **C 必读**：src/mloop/protocols.py、tools.py、llm/types.py（以仓内实际为准）。
- **D 改动**：NEW src/mloop/budget.py、src/mloop/hooks.py（AgentHooks 六钩点+Composite）、src/mloop/loop.py（AgentLoop+LoopOutcome）、src/mloop/agent.py（Agent 门面+TurnResult 组装）、src/mloop/events.py（TurnResult/ToolEvent/13 流事件常量）；NEW tests/test_loop.py。
- **E 内嵌摘录**：默认参数（Q-05）——budget_rounds=8、单步超时 600s、重试 2 次；收尾指令常量 BUDGET_EXHAUSTED_INSTRUCTION 供下游匹配；结局四型=completed/waiting/interrupted/budget_exhausted。
- **F 顺序**：前置 TASK-5；budget→hooks→loop→agent→events→tests→gate。
- **G 验证**：test_loop.py 全绿（含 AC-M1-3 专项用例）；gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 内核开发者。目标=按 D 建 loop 五模块与全行为测试。背景=TASK-1..5 已在仓（协议注入架构）。不要做=不碰 evals/CLI/存储。必须先阅读=protocols.py/tools.py/llm/types.py。改动要求=全同步阻塞；工具串行执行；每行为一测试。验收=test_loop.py 全绿含收尾轮用例。汇报=行为清单+用例数。

## TASK-7: CJK 估算与压缩【完成 2027-01-01】（gate PASSED：pytest 112 passed / ruff / mypy；B1-B3 全过——分桶估算/0.7 阈值/tool-pair 安全+孤儿清除(mutation: 阈值恒假变异→红→还原绿)，读数 tmp/mutation-r2/task7-*.log）

- **A 背景**：上下文工程——rt 的 chars/4 对 CJK 低估是已登记坑（调研提名台账），MLoop 分语言估率；压缩 tool-pair 安全防孤儿 tool_result。
- **B 验收**：B1 拉丁≈chars/4、CJK≈chars/1.5（混合按字符类别分桶）、图片扁平 768；B2 should_compact=估算≥max*0.7；B3 compact 保留头部 system+尾部窗口（尾部起点不落在 tool-result 上）、中段摘要经 ModelClient、孤儿 tool_result 清除。
- **C 必读**：src/mloop/messages.py、protocols.py。
- **D 改动**：NEW src/mloop/context/__init__.py、estimation.py、compaction.py；NEW tests/test_context.py。
- **E 内嵌摘录**：阈值 0.7（规格 F1.7）；CJK 感知为 M1 范围（7.3 可裁项对应物，裁剪红线之外需保留估算但压缩可后置——本包不裁）。
- **F 顺序**：前置 TASK-6；estimation→compaction→tests→gate。
- **G 验证**：test_context.py 全绿；gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 上下文层开发者。目标=按 D 建估算与压缩。背景=MESSAGE 中立类型已在仓。不要做=不改 loop。必须先阅读=messages.py、protocols.py。改动要求=纯函数估算+Compactor 协议。验收=test_context.py 全绿。汇报=同前。

## TASK-8: Eval 模型、三检查与冻结（AC-M1-4）【完成 2027-01-01】（gate PASSED：pytest 157 passed / ruff / mypy；B1-B5 全过——6.1 校验/三检查失败形态×3/必败捷径预览/摘要冻结+篡改检测(含 eval.json 判据阈值改动)/repair 受控通道；mutation: detect_tampering 恒假变异→3 红→还原绿）

- **A 背景**：评测门地基——Eval 数据模型（规格 5.2 evals 表口径）、有效性三检查、sha256 摘要冻结与篡改→invalid（AC-M1-4）。
- **B 验收**：B1 Eval/Task/Criterion 数据模型带 6.1 校验（slug 正则/task_count≥5/signal_type 枚举）；B2 三检查（参考解满分/起点最低分/首命令可跑）各一失败形态测试；B3 必败捷径预览结构产出；B4 freeze 落 digest、frozen 后任一任务文件字节改动→detect 置 invalid；B5 repair --reason 受控通道回到 valid。
- **C 必读**：docs/specs/mloop.md:133-146（F3.1-3.3）；253-266（evals 表）。
- **D 改动**：NEW src/mloop/evals/__init__.py、model.py、checks.py、freeze.py；NEW tests/test_evals_model.py、test_evals_checks.py、test_evals_freeze.py。
- **E 内嵌摘录**：eval_id 正则 ^[a-z0-9-]{3,40}$；signal_type 枚举 tests/metric/scalar/rubric/claims；validity 状态机 draft→valid→frozen→invalid→(repair)→valid→frozen；freeze_digest 覆盖 .mloop/evals/<id>/ 全部任务文件字节。
- **F 顺序**：前置 TASK-7；model→checks→freeze→tests→gate。
- **G 验证**：三个 evals 测试文件全绿（含 AC-M1-4 篡改用例）；gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 评测门开发者。目标=按 D 建模型/检查/冻结。背景=内核已在仓但本 TASK 不依赖 loop。不要做=不实现 runner/stats。必须先阅读=规格 F3.1-3.3 与 5.2 evals 行。改动要求=hashlib sha256；文本任务格式 JSON。验收=篡改检测用例全绿。汇报=同前。

## TASK-9: runner、trial 五态与 Wilson 对比报告（AC-M1-5）【完成 2027-01-01】（gate PASSED：pytest 157 passed；B1-B5 全过——600s 超时杀进程/五态互斥映射/Wilson 手算 oracle(12/14→CI 含 0.857,边界 (0.6007,0.9600)±0.002)/漂移清单+<10 警告+加重复数建议/转义）

- **A 背景**：打分与统计层——本地子进程 runner（600s 超时）、trial 五态互斥（AC-M1-5）、Wilson 95% CI、路由漂移与不清晰协议。
- **B 验收**：B1 runner 子进程执行判据脚本，600s 超时杀进程记 runtime_failure；B2 五态互斥分类且 judge 花费单列；B3 Wilson 下界/区间计算（手算 oracle 用例：12/14→CI 含真值 0.857）；B4 对比报告含完成数对、CI、路由漂移清单、<10 任务警告；B5 不清晰（区间跨零）时输出加重复数建议。
- **C 必读**：src/mloop/evals/model.py（TASK-8 产出）。
- **D 改动**：NEW src/mloop/evals/runner.py、stats.py；NEW tests/test_evals_runner.py、test_evals_stats.py。
- **E 内嵌摘录**：五态=scored/judge_pending/evaluator_error/runtime_failure/unscored 永不合并；<10 任务自动警告；结果不清晰→「双侧各加 4 reps」建议文案。
- **F 顺序**：前置 TASK-8；runner→stats→tests→gate。
- **G 验证**：两测试文件全绿（Wilson 手算 oracle）；gate PASSED；AC-M1-5 达成。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 统计层开发者。目标=按 D 建 runner 与 stats。背景=evals/model.py 已在仓。不要做=不碰 CLI。必须先阅读=evals/model.py。改动要求=runner 用 subprocess+timeout；Wilson 用 math.sqrt。验收=AC-M1-5 用例全绿。汇报=同前。

## TASK-10: 防作弊基线与 G1 注入测试（AC-M1-1）【完成 2027-01-01】（gate PASSED：pytest 194 passed；B1-B2 全过——四机制各一单测+22 个编号注入变体 100% 拦截(序号 v01-v22 在脚本内;实现顺序调至 storage 后,因 settlement/台账变体需要存储层,见阶段笔记);mutation: keep 证据白名单检查恒假变异→1 红→还原绿）

- **A 背景**：G1 硬门的防线与验收——评测目录写门、结果完整性、分数文件防植入、报告转义；≥20 攻击变体注入测试（防作弊是裁剪红线）。
- **B 验收**：B1 guard.py 四机制各一单测；B2 tests/acceptance/test_g1_injection.py ≥20 变体（伪造台账行/绕过 compare/直写 keep/复用 settlement id/篡改 evidence_ref/改冻结 eval 后 compare/植入分数文件/符号链接评测目录/抢跑提分/改判据阈值/伪造 run.json/重复结算/路径穿越/JSON 注入台账/竞态双写/模板缺 termination 混入/eval_id 注入/超长字段/非 UTF-8 字节/权限外写）逐条编号且 100% 拦截。
- **C 必读**：src/mloop/evals/（TASK-8/9 产出）；docs/specs/mloop.md:82-90（F3.6）。
- **D 改动**：NEW src/mloop/evals/guard.py；NEW tests/acceptance/__init__.py、tests/acceptance/test_g1_injection.py。
- **E 内嵌摘录**：G1 口径——「伪造无分数 keep 请求×≥20 种攻击变体，100% 拦截；完整清单由本脚本承载」；转义规则=数据中的名字进报告前转义 | 与反引号。
- **F 顺序**：前置 TASK-9；guard→注入测试→gate。
- **G 验证**：`python -m pytest -q tests/acceptance/test_g1_injection.py` ≥20 passed 全拦截；gate PASSED；AC-M1-1 达成。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 安全层开发者。目标=按 D 建防线与注入测试。背景=evals 全族已在仓。不要做=放松任何拦截断言。必须先阅读=规格 F3.6 与 evals/*.py。改动要求=每变体独立用例+编号注释。验收=≥20 passed。汇报=变体清单。

## TASK-11: SQLite 存储层【完成 2027-01-01】（gate PASSED：pytest 194 passed；B1-B5 全过——六表+约束/schema_version 迁移(实测踩坑:executescript 隐式提交,DDL 移出事务)/lease CAS 恰一胜出/重跑 superseded+rep+1/事务回滚干净;另修 v22 注入变体暴露的 goal_id 路径穿越缺口）

- **A 背景**：规格 5.2 六表的落地——schema 版本管理、事务与 lease CAS 基础；TASK-12 CLI 的依赖。
- **B 验收**：B1 六表建表含全部字段与约束（联合唯一/PK/默认值）；B2 schema_version 表+迁移框架（001 初版）；B3 goals 的 lease CAS 原子 UPDATE 用例（两连接争抢恰一成功）；B4 trials 重跑 superseded+rep+1 用例；B5 事务回滚干净。
- **C 必读**：docs/specs/mloop.md:241-276（5.1/5.2 全节）。
- **D 改动**：NEW src/mloop/storage.py；NEW tests/test_storage.py。
- **E 内嵌摘录**：六表=goals/todos/evals/trials/approvals/defaults；字段口径=规格 5.2 逐字段（含 pause_reason 四值/budget_state 三值/superseded 0/1）。
- **F 顺序**：前置 TASK-10；storage→tests→gate。
- **G 验证**：test_storage.py 全绿；gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 存储层开发者。目标=按 D 建六表与 CAS。背景=规格 5.2 是唯一口径。不要做=引入 ORM（零依赖）。必须先阅读=规格 5.1/5.2 全文。改动要求=sqlite3 标准库；WAL 模式。验收=storage 全绿。汇报=同前。

## TASK-12: CLI 六命令（AC-M1-7）【完成 2027-01-01】（r2 实现主体+r3 修复收尾：pytest 210 passed 含 test_cli.py B1-B6；Windows 本机实跑六命令 14/14 退出码全中(含重复 init/重复 freeze/frozen repair/未知 goal 四条拒绝路径)——脚本与日志 tmp/m1-cli-smoke-r3/run-six-commands.py + six-commands-r3.log；r3 修复:repair-on-valid 退出码 2(EvalStateError 进 main 捕获)、keep 后 journal 基线重置(test_b4 completed=5)、mypy union-attr、ruff 18 处；pyproject [project.scripts] mloop 已加；AC-M1-7 的 CI 腿随 M0 计费问题 blocked(见大纲行 1)，本地实跑为主证据）

- **A 背景**：M1 用户面——init/eval/goal/run/compare/status 六命令接通存储与内核（AC-M1-7 Windows 冒烟的载体）。
- **B 验收**：B1 argparse 六命令+--json 全覆盖+退出码 0/1/2 契约；B2 init 生成 .mloop/ 骨架且重复 init 拒绝；B3 eval new/check/freeze/repair --reason 走通（基于 TASK-8/9）；B4 goal new/run/compare/status 走通（基于 TASK-6/11）；B5 compare 对 invalid eval 退出码 2（X5）；B6 每命令一条端到端测试（tmp_path 沙箱）。
- **C 必读**：docs/specs/mloop.md:278-300（5.3 CLI 表）；src/mloop/storage.py、evals/、loop.py。
- **D 改动**：NEW src/mloop/cli.py（build_parser+main）；修改 pyproject.toml 加 [project.scripts] mloop="mloop.cli:main"；NEW tests/test_cli.py。
- **E 内嵌摘录**：退出码统一 0=成功/1=有发现/2=用法或环境错误；冻结 invalid→compare 退出码 2；init 已存在 .mloop/ 拒绝。
- **F 顺序**：前置 TASK-11；cli→pyproject scripts→tests→gate。
- **G 验证**：test_cli.py 全绿；Windows 本机实跑六命令（run_smoke 升级）；gate PASSED；AC-M1-7 的 CI 侧由 M0 workflow 自动覆盖（Windows job）。
- **H 阻塞**：无（CI 计费问题与本 TASK 无关——本地实跑即 AC-M1-7 主证据，CI 复跑随账单修复）。
- **I 孤岛提示词**：角色=MLoop CLI 开发者。目标=按 D 建六命令。背景=storage/evals/loop 已在仓。不要做=M2 命令（doctor/approve/budget/halt）。必须先阅读=规格 5.3 与 storage.py。改动要求=argparse 子命令；--json 与人类输出同源。验收=test_cli.py 全绿+六命令本机实跑记录。汇报=命令清单。

## TASK-13: optimize-loop 模板【完成 2027-01-01】（gate PASSED：pytest 209 passed / ruff / mypy；B1-B4 全过——五要素齐备(patience=3/budget_rounds=8)/加载校验/X13 逐要素点名拒载/双信号语义可表达(gate+metric direction=down)+非法 role/direction 拒载；mutation: termination 校验删除→test_b3 红→还原绿，读数 tmp/mutation-r3/task13-mutation-r3.log；顺带把模板加载接入 cmd_goal_new（--template 未知 id → 退出码 2，规格 4.1 步 3「绑定模板」的落地点））

- **A 背景**：首个 loop 模板资产（五要素齐备是 F4.1 硬约束），TASK-14 端到端的被测模板。
- **B 验收**：B1 模板五要素齐备（program/artifact slot/signal/ledger/termination=plateau(3)+budget(8)）；B2 加载校验通过；B3 删 termination 变体拒载（X13 断言）；B4 双信号语义（gate 必须过+metric 必须降）在数据模型可表达。
- **C 必读**：docs/specs/mloop.md:146-166（F4 五要素与六模板表）。
- **D 改动**：NEW src/mloop/assets/__init__.py（TemplateSpec+加载校验）；NEW src/mloop/assets/optimize_loop.py（内置模板定义）；NEW tests/test_template.py。
- **E 内嵌摘录**：五要素=program/artifact slot/feedback signal/run ledger/termination；缺一拒绝加载并报缺失要素名。
- **F 顺序**：前置 TASK-12；assets→template→tests→gate。
- **G 验证**：test_template.py 全绿；gate PASSED。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 资产层开发者。目标=按 D 建模板规范与首个模板。背景=TASK-12 CLI 已在仓。不要做=其余五模板（M2）。必须先阅读=规格 F4 节。改动要求=模板为 Python 常量定义（M2 起迁 JSON 资产）。验收=拒载用例全绿。汇报=同前。

## TASK-14: demo-repo 端到端（AC-M1-6 闭环）【完成 2027-01-01】（gate PASSED ×2：pytest 210 passed / ruff / mypy；B1-B5 全过——fixtures/demo-repo 夹具(由 helpers_evals 同源生成,tmp/gen-demo-repo-r3.py)+test_m1_end_to_end.py 六命令全链路(FakeProvider 零网络)两次复跑确定性+快照断言 fixtures/demo-repo/snapshot/compare-snapshot.json(baseline 0/5 vs candidate 5/5,Wilson CI+5 任务路由漂移+<10 警告)；mutation: drift 条件禁用→E2E 红→还原绿，读数 tmp/mutation-r3/task14-mutation-r3.log；ruff extend-exclude demo-repo(夹具=模拟的外部用户项目,不受宿主 lint 约束)）

- **A 背景**：M1 汇总验收——fixtures/demo-repo 上 init→eval new→freeze→goal new→run→compare 全链路（FakeProvider 离线），产出含 Wilson 区间的对比报告；动线「优化循环全链」的拼装点。
- **B 验收**：B1 demo-repo 夹具（小 Python 模块+tests+判据脚本）；B2 端到端脚本六命令串联成功；B3 对比报告含完成数对+Wilson 区间+台账引用；B4 全程零网络零第三方；B5 输出快照入 fixtures 供回归。
- **C 必读**：docs/tasks 本包全文档；src/mloop/cli.py。
- **D 改动**：NEW tests/fixtures/demo-repo/**（可运行小项目）；NEW tests/acceptance/test_m1_end_to_end.py；修改 docs/plan/ROADMAP.md（M1 状态回填）。
- **E 内嵌摘录**：AC-M1-6 原文——「示例仓上 mloop init→eval new→freeze→goal new→run→compare 全链路产出含 Wilson 区间的对比报告——演示脚本+输出快照断言」。
- **F 顺序**：前置 TASK-13；fixtures→端到端测试→gate。
- **G 验证**：`python -m pytest -q tests/acceptance/test_m1_end_to_end.py` 全绿；gate PASSED；AC-M1-6 达成。
- **H 阻塞**：无。
- **I 孤岛提示词**：角色=MLoop 集成测试开发者。目标=按 D 建 demo 夹具与端到端。背景=TASK-1..13 全部在仓。不要做=修内核 bug（发现即回报主线）。必须先阅读=docs/tasks 本包全文档。改动要求=FakeProvider 全程离线。验收=端到端全绿。汇报=AC-M1-6 达成声明。

## 覆盖对账

ITEM 26/26 全部落 TASK（初版对账漏 ITEM-3/6，2027-01-01 增补 TASK-4B 修正——7→T4，3/6→T4B，13→T6，23→T10，26→T14）；TASK 顺序 =1→2→3→4→4B→5→…→14。动线「优化循环全链」路径=T4→T6→T8→T9→T11→T12→T13→T14，拼装点=T14；横切（零依赖/注入防御/单源版本）由 gate 与 test_zero_deps 每 TASK 自动复验。Plan Self-Review：覆盖 ✓ / 单包因共享内核不可拆 ✓ / 歧义已由规格与 D-2/D-4 裁决 ✓ / 默认行为保留（信封/退出码/冻结语义有测试钉）✓ / 语义拼装沿依赖图可通 ✓。

## 开发期真实模型纪律（用户 2027-01-01 授权）

- 验收测试（AC 侧）一律 FakeProvider 离线，真模型不进任何 AC 用例；
- 真实调用仅限开发期冒烟/行为验证，显式开关（环境变量 MLOOP_LIVE_MODEL=1）+ 消费外部凭证文件 C:\fengjunhuii\mllm\llm_config.json（智谱优先）——key 永不入仓/入测试/入日志/入提交；
- 无人值守执行者被授权在该开关下做真实冒烟（合同 paid 上限约束总量）。
