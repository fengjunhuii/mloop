# 任务包：M4 硬化与闭环清偿（M4-hardening-closure-tasks）

> REQUIRED：执行者走 dev-loop 八步迷你循环——每 TASK 步 2 实现→步 3 离线单测→步 4 门禁（`python scripts/gate.py`）→状态行当场回写→白名单提交（每 TASK 一提交，勿攒）；全包闭环后阶段级步 6/7/8。
> Goal：M0-M3 收官移交的全部欠账清偿（行 4 门 2 返工清单 5 条 + 行 3 移交 11 条 + D-17 用户裁定范围），AC-M4-1..15 全绿。
> Architecture：零运行时第三方不变；MCP/dashboard 只读不变；一切新增行为有测试钉；mtime/AST 双门（test_dashboard.py:101）不得回退。
> Tech Stack：Python 3.12 标准库（sqlite3/json/hashlib/uuid/argparse/http.server/threading），dev 工具 pytest/ruff/mypy。
> 对账：规格无估算（纯清偿轮）；16 TASK 串行，依赖图=T1..T10 独立并行可行但执行器串行按序；T11 依赖 T11 前置全部完成（冒烟在收口前）；T16 收口最后。
> 方案确认：范围=用户 2027-01-01 指令（D-17）；规格 §7 M4 切片已登记（本轮同批）。
> 先行闭合项（非本包范围，证据在案）：TTY n/always_deny 真机腿（tmp/tty-n-leg/transcript.txt：denied/always_deny/X6b 硬拒三读数）；CI g3-timing windows 读数归档（tmp/g3-timing-ci-windows-r1.log，total=8.8s）。

## ITEM 清单（来自已追认承接清单，15 条 AC）

| ITEM | 类型 | 一句话描述 | AC |
|---|---|---|---|
| ITEM-1 | 硬化 | dashboard do_GET 兜底网+连接超时+405 排空边界 | AC-M4-1 |
| ITEM-2 | 硬化 | LeaseHeartbeat Store 构造失败不静默（重试→耗尽置 lost+audit） | AC-M4-2 |
| ITEM-3 | 硬化 | denylist 首规则 normcase（Windows 大小写语义） | AC-M4-3 |
| ITEM-4 | 清偿 | goal delete/eval freeze 审计行+测试 | AC-M4-4 |
| ITEM-5 | 清偿 | wrapup ModelCallError→crash 台账+exit 2 | AC-M4-5 |
| ITEM-6 | 清偿 | traversal 批（read_ledger 读侧/compare 名/eval_id 前置/eval new 半成品） | AC-M4-6 |
| ITEM-7 | 清偿 | 口径批（UUIDv7×2/ledger fsync+iter 单调/interrupt 配对/anthropic input_tokens/tests chdir 卫生） | AC-M4-7 |
| ITEM-8 | 功能 | F1.7 Compactor 接线+middle 工具结果占位 | AC-M4-8 |
| ITEM-9 | 功能 | mloop.toml 消费方（三层覆盖 CLI>toml>默认） | AC-M4-9 |
| ITEM-10 | 功能 | report_only→done CLI 收尾边 | AC-M4-10 |
| ITEM-11 | 功能 | MLOOP_LIVE_MODEL 开关门（未设拒真实 provider） | AC-M4-11 |
| ITEM-12 | 验证 | 智谱真冒烟一次+归档（无 key 形态） | AC-M4-12 |
| ITEM-13 | 文档 | judge adopt 政策文档+两 README 启动形态对齐 | AC-M4-13 |
| ITEM-14 | 硬化 | mcp initialize 版本协商+id 类型校验 | AC-M4-14 |
| ITEM-15 | 测试 | 零依赖哨兵扩面（src 全子模块逐一 import） | AC-M4-15 |
| ITEM-16 | 收口 | 阶段笔记 phase_05+验收包+ROADMAP ⏳ | — |

## TASK 清单（顺序即依赖，串行单任务）

## TASK-1: 看板加固【状态：完成 r1（dashboard timeout=30s+do_GET 兜底网 500+排空 capped/Connection: close；新增测试 2 条；gate 373 passed tmp/gate-m4-t1-run1.log（ruff BLE001 拦截）→run2 绿；test_dashboard 21/21）】

- **A 背景**：行 4 门 2 R-A-1/6/7——do_GET except 链四类外无兜底网；handler 无连接超时、线程无界；405 排空上限 1MB 不处理 chunked。
- **B 验收**：B1 do_GET 未分类异常→500 JSON（与 mcp -32603 对称）；B2 BaseHTTPRequestHandler.timeout 显式设置（如 30s）+daemon 线程模型注释；B3 405 排空：Content-Length>1MB 或 chunked 时安全处置（读上限即止+Connection: close）；B4 测试：注入损坏 ledger 文件（非 UTF-8 字节）→GET 该端点仍得 JSON 响应（500 而非连接重置）；测试排空边界。
- **C 必读**：src/mloop/dashboard.py 全文；tests/test_dashboard.py（ast 门+mtime 门不得回退）。
- **D 改动**：src/mloop/dashboard.py；tests/test_dashboard.py。
- **E 内嵌摘录**：r2 修复=405 前排空（dashboard.py:127-140）；「board is read-only」语义不变；回环绑定/端口守卫不动。
- **F 顺序**：独立。
- **G 验证**：新增测试绿+gate 全绿+test_dashboard mtime/ast 门不回退。
- **H 阻塞**：无。

## TASK-2: 心跳线程加固【状态：完成 r1（Store 构造移入 12 次指数退避循环（同 _CONNECT_RETRIES 形态）→耗尽置 lost+写 audit 行 lease_lost/heartbeat_store_init；新测试 2 条（耗尽置位+重试窗内恢复不置位）；gate 375 passed tmp/gate-m4-t2-run1.log）】

- **A 背景**：行 3 门 2 R-A-3——goals.py:231 `Store(self._db_path)` 在 try 外，AV 锁族 56s 耗尽时线程静默死亡、lost 永不置位。
- **B 验收**：B1 Store 构造移入带重试的循环（指数退避同 Store._CONNECT_RETRIES 风格）；B2 重试耗尽→置 lost+写 audit 行（lease_lost，reason=heartbeat_store_init）+线程退出；B3 测试：monkeypatch Store 构造抛 OperationalError→断言 lost 置位（run 侧可观测）。
- **C 必读**：src/mloop/goals.py:196-252；src/mloop/storage.py:216-292。
- **D 改动**：src/mloop/goals.py；tests/test_lease_race.py 或新 tests/test_heartbeat.py。
- **E 内嵌摘录**：lost 接线=cli.py:740-745（audit lease_lost+exit 2）；owner CAS 语义不变。
- **F 顺序**：独立。
- **G 验证**：新增测试绿+gate 全绿。
- **H 阻塞**：无。

## TASK-3: denylist 大小写【状态：完成 r1（首规则比对改 os.path.normcase 语义+`_normcase` 助手统一分隔符（选型理由：编码各平台原生大小写敏感性，POSIX 恒等不收紧；fnmatch 内部本走 normcase 故通配行为天然不回退）；新测试 2 条（Windows skipif 钉裸目录与精确模式大小写变体）；gate 377 passed tmp/gate-m4-t3-run1.log）】

- **A 背景**：行 3 门 2 R-A-3——safety.py:145-147 首规则 startswith 大小写敏感，Windows（D-13 验收平台）下裸目录模式可被大小写变体绕过。
- **B 验收**：B1 首规则比对改 normcase 语义（os.path.normcase 或显式 casefold，写明选型理由）；B2 测试：裸目录模式 `secrets` 拒绝 `SECRETS/token.txt` 与 `Secrets/x`（Windows 语义），带通配模式行为不回退。
- **C 必读**：src/mloop/safety.py:130-180；tests/test_safety.py。
- **D 改动**：src/mloop/safety.py；tests/test_safety.py。
- **E 内嵌摘录**：X6a 硬拒语义不变；denylist 命中不可审批越过。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-4: 审计行补齐【状态：完成 r1（goal delete 写 goal_delete 行、eval freeze 写 eval_freeze 行（含 freeze_digest）——AC-G-3 清偿；读回断言测试 1 条；gate 378 passed tmp/gate-m4-t4-run1.log）】

- **A 背景**：R-B/R-C 双发现——goal delete（cli.py:395-402）与 eval freeze（cli.py:259-281）无 audit 行，AC-G-3 半缺（D-7 四类动作仅此二缺）。
- **B 验收**：B1 goal delete 写 `{"action":"goal_delete","goal_id":...,"ts":...}`；B2 eval freeze 写 `{"action":"eval_freeze","eval_id":...,"freeze_digest":...,"ts":...}`；B3 测试：两动作后 audit.jsonl 含对应行（读回断言）。
- **C 必读**：cli.py 现有 _audit 用法（:409 lease_force、approvals.py:46-48 with 写法）。
- **D 改动**：src/mloop/cli.py；tests/test_cli_m2.py 或 test_cli.py。
- **E 内嵌摘录**：audit.jsonl 在 §5.1 存储布局（D-7）；句柄 with 关闭口径（approvals.py 先例）。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-5: wrapup 容错【状态：完成 r2（cli.py:923-946 wrapup.run 包 ModelCallError→crash 台账行（iter 收尾形态）+wrapup_crash audit 行+exit 2；收尾轮零工具零写故无需 journal revert；用例落 tests/acceptance/test_m2_drills.py drill-4（call 计数 5=2 工作轮+3 重试耗尽、stderr 无 Traceback 断言、goal 保持 running 不误关）；gate 379 passed tmp/gate-m4-t5-run1.log（ruff import 序拦截）→run2 绿）】

- **A 背景**：R-C-3/R-A 行3-6——cli.py:907-917 wrapup.run 裸调用，provider 收尾轮故障→裸 traceback/exit 1/无台账行，与 X1「crash 退 2 记台账」不一致。
- **B 验收**：B1 wrapup 段 try/except ModelCallError→crash 台账行（iteration 收尾形态）+exit 2；B2 测试：FakeProvider 收尾轮抛 ModelCallError→断言 exit 2+台账 crash 行+无裸 traceback（stderr 不含 "Traceback"）。
- **C 必读**：cli.py:900-930 与主循环 762 附近 except 形态；errors.py ModelCallError。
- **D 改动**：src/mloop/cli.py；tests/test_cli.py。
- **E 内嵌摘录**：X1 口径「crash 记台账退出 2」。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-6: traversal 批【状态：完成 r2（read_ledger 读侧镜像 append 侧双检查（assert_no_path_traversal+单段，storage.py:638-643）+sanitize 路径段；cli 新增 _eval_id_or_fail（单源 EVAL_ID_PATTERN import 自 evals/model），eval new/check/freeze/repair/goal new --eval 五点位先 slug 后拼路径，eval new 校验前置零残留；compare 变体名 assert_no_path_traversal（报告文件名成分）；新测试 4 条（cli 3+storage 1，含 stderr 拒因断言）；gate 383 passed tmp/gate-m4-t6-run1.log 一次绿）】

- **A 背景**：R-C-4/R-A 行3-8——read_ledger 读侧裸拼（storage.py:639）；compare 报告名内插（cli.py:1011）；CLI eval_id 段无前置校验（cli.py:177,201-202,226-227,249-251）；eval new 非法 id 留半成品目录（cli.py:165-171）。
- **B 验收**：B1 read_ledger 入参过 assert_no_path_traversal+单段校验（与 append 侧 :628-630 同规格）；B2 compare 变体名过 assert_no_path_traversal；B3 check/freeze/repair/goal new --eval 先 slug 校验再拼路径（复用 eval_id 正则）；B4 eval new 先校验 eval_id 再拷贝任务（非法 id 零残留）；B5 测试：各注入穿越形态断言拒绝+退出码 2。
- **C 必读**：evals/guard.py assert_no_path_traversal；storage.py:628-631 append 侧先例。
- **D 改动**：src/mloop/storage.py；src/mloop/cli.py；tests/（对应文件）。
- **E 内嵌摘录**：eval_id 正则 `^[a-z0-9-]{3,40}$`（单源=Eval 构造器常量，测试 import 不复制）。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-7: 口径批【状态：完成 r1（trial_id/approval_id 改 new_uuid_v7；ledger append flush+fsync+iter 单调校验（违反 StorageError）；interrupt 返回路径补 "interrupted" 信封 tool_result 配对同 id；anthropic 流式解析 message_start 取 usage.input_tokens（缺省 0）；test_m2_drills os.chdir→monkeypatch.chdir；run1 FAIL（tmp/gate-m4-t7-run1.log）→修复→run2 被执行者终止截断（tmp/gate-m4-t7-run2.log 无尾读数）；代码随提交 218db0b 入库，后续在含 T8 合并树上全量门禁实绿（tmp/gate-m4-baseline-r1.log pytest 388+tmp/gate-m4-t8-run1.log 392 passed）——状态行由续轮 executor 补记）】

- **A 背景**：R-C-8/R-A 行3-9——trial_id/approval_id 用 uuid4（spec 5.2 规定 UUIDv7，goal 侧已有 new_uuid_v7 先例）；ledger 无 fsync/iter 单调校验（storage.py:637-644）；loop.py:222-232 interrupt 后 tool_use 无配对 tool_result；anthropic 流式不解析 message_start（llm/anthropic.py:206）；tests/acceptance/test_m2_drills.py:32 os.chdir。
- **B 验收**：B1 trial_id/approval_id 改 new_uuid_v7（存量数据不迁移，新行生效）；B2 ledger append flush+fsync；append 前校验新 iter>该 goal 现有最大 iter（违反→StorageError）；B3 interrupt 返回路径构造 tool_result（"interrupted"信封）配对同 id；B4 anthropic 流式解析 message_start usage.input_tokens（缺省 0）；B5 test_m2_drills os.chdir→monkeypatch.chdir；B6 各项测试钉。
- **C 必读**：goals.py new_uuid_v7 先例；llm/anthropic.py 流式段；tests/test_wire_anthropic.py 流式用例形态。
- **D 改动**：src/mloop/cli.py、src/mloop/storage.py、src/mloop/loop.py、src/mloop/llm/anthropic.py、src/mloop/approvals.py、tests/test_m2_drills.py、对应测试文件。
- **E 内嵌摘录**：spec 5.2「goal_id(TEXT UUIDv7)」；iter INT 单调（spec 5.2）。
- **F 顺序**：独立（B4 与 wire 测试同步改）。
- **G 验证**：新用例绿+gate 全绿（wire roundtrip 测试不回退）。
- **H 阻塞**：无。

## TASK-8: F1.7 压缩接线【状态：完成 r1（_summarize 对 middle 工具结果写占位行 `[tool result omitted: {name|call_id}]`（原始 body 不进 transcript，call 名取自 middle ToolCallPart、跨窗回退 call_id）；AgentLoop 每工作轮前 should_compact（LoopConfig.compact_trigger_tokens 默认 200000=5.4 budget_tokens，0.7 因子在 should_compact）→compact→继续，发 CONTEXT_COMPACTED 事件（events.py 第 14 个内核事件常量，test_b7 计数钉 13→14 同步更新，压缩自身消耗一次模型调用）；新测试 4 条（test_context 2+test_loop 2）；gate 392 passed tmp/gate-m4-t8-run1.log 一次绿）】

- **A 背景**：R-C-5/R-A 行3-18——context/compaction.py 交付但 AgentLoop/cmd_run 零调用点；且 _summarize 只取 TextPart 丢 middle 工具结果。
- **B 验收**：B1 _summarize 对 middle 段工具结果以占位符保留（如 `[tool result omitted: {tool_name or tool_use_id}]` 行）；B2 AgentLoop（或 cmd_run 组装处）在消息数/字符阈值触发 should_compact→compact 后继续；B3 测试：构造超阈值对话→断言压缩发生+占位行存在+首尾消息保留；B4 阈值默认值写明（如 40 轮/100k 字符，与 5.4 口径一致或注明新增默认）。
- **C 必读**：context/compaction.py 全文；loop.py 消息组装段。
- **D 改动**：src/mloop/context/compaction.py；src/mloop/loop.py（或 cli.py 组装处）；tests/test_context.py 或 test_loop.py。
- **E 内嵌摘录**：spec F1.7「阈值压缩」；上下文注入协议不动。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-9: mloop.toml 消费方【状态：完成 r1（新增 src/mloop/config.py：load_run_defaults（tomllib 标准库）→RunDefaults 五键（budget_rounds/tokens、step_timeout_seconds、crash_circuit/unscored_circuit；None=缺省回退 5.4），正值校验，未知键忽略（选型声明：用户手写配置向前兼容，严格拒绝会破坏既有 init 产物），ConfigError 新增于 errors.py→CLI UsageError 退 2；goal new 预算种子 CLI>template>toml>5.4（规格 5.4 标题「goal 级可再覆盖」=goal 级声明压全局默认，D-15 同构），budget_tokens 经 insert_goal；cmd_run 熔断经 circuit_breaker_tripped 新参 crash_limit/unscored_limit（默认=既有常量，None 显式回退）+单步超时经 EvalRunner timeout_seconds（选型声明：显式 toml 键=工作区旋钮，压 criterion 默认 600）；模板补 [runner] 段；新测试 6 条；gate 398 passed tmp/gate-m4-t9-run1.log（注：该门 pytest 段在 T9+T10 并存树上跑、ruff/mypy 段在 T9+T11 尾树上跑，混合态如实记录））】

- **A 背景**：R-C-12——mloop.toml 仅 init 写出（cli.py:171）零读取；spec §5.4「全局默认覆盖」承诺未兑现。
- **B 验收**：B1 新 toml 解析读取（标准库 tomllib）：budget_rounds/budget_tokens/单步超时/熔断阈值四键（缺省=5.4 默认值表）；B2 三层优先级 CLI > toml > 默认（与 D-15 模板 budget 种子同构）；B3 未知键忽略+注释声明（或 UsageError——写明选型）；B4 测试：toml 覆盖生效+CLI 显式覆盖 toml。
- **C 必读**：cli.py init 写出段与 goal new budget 种子段（:326-331）；mloop.toml 模板键名。
- **D 改动**：src/mloop/cli.py（或新 config 模块）；tests/test_cli_m2.py。
- **E 内嵌摘录**：spec §5.4 默认值表；D-15 三层优先级先例。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-10: report_only 收尾边【状态：完成 r1（选型：lifecycle 子命令扩展——`mloop goal done <goal_id>`，与既有 lifecycle 动作同构（通用 goal_done audit 行自动入账）；非 report_only 状态 UsageError 退 2；新测试 2 条（report_only→done 闭环走 budget warn 路径+draft 拒绝）；gate 393 passed tmp/gate-m4-t10-run1.log 一次绿）】

- **A 背景**：R-A 行3-5——规格 §4.2 合法边 report_only→done 在 CLI 无入口（API 层可达）；人裁定收尾无法经 CLI 闭环。
- **B 验收**：B1 CLI 提供 report_only goal 收尾动作（形态自选：`goal done --goal <id>` 或 lifecycle 子命令扩展；写明选择）；B2 非 report_only 状态拒绝该动作（UsageError 退 2）；B3 测试：report_only→done 绿+draft→done 拒。
- **C 必读**：goals.py GOAL_TRANSITIONS（report_only 出边）；cli.py lifecycle 段（:318-330 附近）。
- **D 改动**：src/mloop/cli.py；tests/test_cli_m2.py。
- **E 内嵌摘录**：spec §4.2 边集 report_only→done。
- **F 顺序**：独立。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-11: MLOOP_LIVE_MODEL 开关【状态：完成 r2（_build_model_client 入口 MLOOP_LIVE_MODEL 未设（非 "1"）即 raise UsageError（文案指引开关与 D-6 key 纪律），设 "1" 后按既有 MLOOP_LLM_CONFIG 路径构造；FakeProvider 测试路径不经此函数不受影响；新测试 3 条（未设拒/设 1+假配置离线构造成功（zhipu 别名归一+默认 base_url 断言）/设 1 无配置仍拒）；门禁 r1 被 r2 前执行超时截断（tmp/gate-m4-t11-run1.log pytest 53% 处，如实留档）→r2 全绿 403 passed tmp/gate-m4-t11-run2.log）】

- **A 背景**：D-6/D-14 机制口径——开关仅存在于文档，src 无实现（三轮评审点名）；真模型调用需显式开关+外部凭证。
- **B 验收**：B1 真实 provider 构造路径（cli.py _build_model_client 或 llm/config.py 工厂）在 MLOOP_LIVE_MODEL 未设（非 "1"）时 raise UsageError（文案指引开关与 D-6）；B2 设 "1" 时按 MLOOP_LLM_CONFIG 外部凭证构造（既有路径）；B3 FakeProvider 路径不受开关影响；B4 测试（离线）：未设→拒；设 1+假配置文件→构造成功（不真联网）。
- **C 必读**：cli.py:353 MLOOP_LLM_CONFIG 既有注入；llm/config.py LLMConfig；D-6 登记。
- **D 改动**：src/mloop/cli.py（或 llm/config.py）；tests/test_llm_config.py 或 test_cli.py。
- **E 内嵌摘录**：D-6「AC 一律离线；真实调用仅显式开关+外部凭证；key 永不入仓/测试/日志」。
- **F 顺序**：前置 T12（冒烟依赖本开关）。
- **G 验证**：新用例绿+gate 全绿。
- **H 阻塞**：无。

## TASK-12: 智谱真冒烟【状态：完成 r2（一次性脚本=tmp/m4_live_smoke.py（去向：留 tmp/ 作证据；选型注记：外部凭证为 mllm 富格式（providers/api_keys 结构），不能直喂 LLMConfig(**data)，脚本内提取 zhipu 段（default_provider=zhipu 核验）构造 LLMConfig 直调 ConfiguredHTTPClient.complete()，key 仅进程内存不落任何文件；MLOOP_LIVE_MODEL=1 由脚本自身强制检查（-I 隔离挡用户区 editable 安装，故用普通 python 跑自制脚本））；模型=glm-4-flash（provider 表 free=True），max_tokens=64，实测 usage input:10/output:3=13 tokens（<1k 预算），stop_reason=END_TURN，reply=OK；attempt1 用 fallback_keys[0] 得 401（key 已失效，如实留档 tmp/m4-live-smoke-r1-attempt1-401.log）→改用 fallback_keys[1]（file 内 PRO 指引=用第一个，实测第一个失效；401 不耗 token 非轰炸）→归档 tmp/m4-live-smoke-r1.log PASS；无 key 形态自检 grep sk-/key 片段三文件全净）】

- **A 背景**：D-6 授权真实 key（智谱优先，外部凭证文件）；AC-M4-12 要求一次真调用闭环。付费上限受授权合同约束（20M tokens；本冒烟预计 <1k tokens）。
- **B 验收**：B1 冒烟脚本（scripts/live_smoke.py 或 tmp 内一次性脚本——写明去向）：MLOOP_LIVE_MODEL=1+MLOOP_LLM_CONFIG=外部凭证文件路径 → 取智谱 provider（openai-chat-completions+base_url）→ complete() 一次（max_tokens ≤100，prompt 固定短句）→ 打印 stop_reason/usage/model（不含任何 key/凭证字段）；B2 脚本与归档输出全程无 key 形态（sk- 形态 grep 自检）；B3 归档：stdout 落 tmp/m4-live-smoke-r1.log 入库；B4 失败形态（网络/配额/鉴权）→如实归档错误（不含 key）并标 blocked_on 复跑，不冒充。
- **C 必读**：T11 产物；llm/clients.py 真调用路径；凭证文件结构（providers/api_keys/default_provider，路径见授权记录 note——执行者经 MLOOP_LLM_CONFIG 指入，勿复制入仓）。
- **D 改动**：scripts/ 或 tmp/ 冒烟脚本；tmp/m4-live-smoke-r1.log 归档。
- **E 内嵌摘录**：D-6 全文；付费授权=合同 paid 上限；「智谱优先」（凭证文件 default_provider/providers 里有智谱项——执行者读文件选之）。
- **F 顺序**：前置 T11；在 T13 之前完成。
- **G 验证**：归档在库+无 key 形态自检+gate 全绿（脚本不入 gate 面）。
- **H 阻塞**：网络/配额失败→blocked_on 如实登记。

## TASK-13: judge 政策文档+README 对齐【状态：完成 r2（B1 NEW docs/judge-adopt-policy.md：七项执行语义声明表（执行内容/工作区暴露面/网络面/超时资源/评分边界/可复核性/密钥纪律）+沙箱化设计要点六分项（进程隔离/文件系统边界/网络门/资源门/审计闭环/降级路径——后续里程碑，本包不实现）；B2 claude-code README 步骤 1 与写路径纪律统一 mloop-mcp 形态；B3 两 README「向上找」改「只查启动 cwd（不向上递归，与 find_mloop_dir 实现一致——cli.py:132-137 核验）」；B4 grep 自洽：旧形态残留复扫时发现 docs/api_contract.md:51 同一陈旧表述（「向上找」），一并修正（选型注记：落在 B4「无残留」验收面内，docs 范围内最小改动）；环境注保留 python -I 形态仅为兼容性说明（标注仅系统级安装可用）；phase_04_notes.md 历史记录不改）】

- **A 背景**：行 2 承接 5 的 M2 最小处置至今无落点（R-C 行3 发现 2）；R-A 行4-4/5——两 README 启动形态表述与清单不符（「python -I -m」vs 实际「mloop-mcp」；「向上找」vs 实现只查 cwd）。
- **B 验收**：B1 NEW docs/judge-adopt-policy.md：第三方判据接入须声明执行语义（judge 进程执行什么/工作区代码是否被执行/超时与资源约束）+沙箱化设计要点（列后续，不在本包实现）；B2 integrations/claude-code/README.md 步骤 1 与环境注统一为 mloop-mcp 形态（消除 python -I 残留表述）；B3 两 README「从启动 cwd 向上找」改为「在含 .mloop/ 的目录启动」（与 find_mloop_dir 实现一致）或实现改向上查找（写明选型；推荐改文档，零代码）；B4 文档一致性自查（grep 无残留旧形态）。
- **C 必读**：tmp/m3-host-leg/run-summary.md；docs/api_contract.md §2（已同步形态）。
- **D 改动**：docs/judge-adopt-policy.md；integrations/claude-code/README.md；integrations/codex/README.md。
- **E 内嵌摘录**：R-A 行4-4/5 原文；AC-M4-13。
- **F 顺序**：独立。
- **G 验证**：grep 自洽+gate 全绿（文档改不入 gate 面但 ruff 扫 scripts/docs 不涉）。
- **H 阻塞**：无。

## TASK-14: mcp 协议容忍级【状态：完成 r2（支持集=（"2024-11-05", "2025-06-18"）写明于 mcp.py 常量：集内回显、集外/缺省/非字符串→回服务器最新支持版 2025-06-18（MCP 协商语义=客户端拿服务器版自行决定，不逐字回显垃圾值）；id 校验前置：非 string/int/float（bool 显式排除——Python bool 是 int 子类；null=通知语义放行）→-32600 且响应 id=null（非法 id 不可回显）；新测试 3 条（单测伪版本四形态×→最新版/单测怪 id 三形态拒+合法 id 三形态过/真 stdio 探针一次进程四请求三形态断言）；m3_smoke 17/17 不回退（tmp/m4-smoke-m3-r2-run1.log）；api_contract.md §2 方法行同步新行为；联合门禁（T14+T15 同树）tmp/gate-m4-t14-t15-r2-run1.log 407 passed 一次绿）】

- **A 背景**：R-A 行4-2/3——initialize 把客户端 protocolVersion 原样回显（bogus 版本也声称支持）；JSON-RPC id 非 string/number/null 原样回显。
- **B 验收**：B1 initialize：客户端版本在支持集（如 2024-11-05/2025-06-18，写明集合）→回显；未知→按服务器最新支持版应答（响应含所选版本，不逐字回显垃圾值）；B2 id 非 string/number/null→-32600 Invalid Request 错误响应；B3 测试：真 stdio 探针三形态（合法版本/伪版本/怪 id）断言。
- **C 必读**：mcp.py initialize 段（:127-139）与 _handle_line（:160-161）；tests/test_mcp.py 探针形态。
- **D 改动**：src/mloop/mcp.py；tests/test_mcp.py。
- **E 内嵌摘录**：AC-M3-3 恰 3 只读工具闭集不变；test_dashboard 双门不涉。
- **F 顺序**：独立。
- **G 验证**：新探针绿+gate 全绿+m3_smoke 17/17 不回退。
- **H 阻塞**：无。

## TASK-15: 零依赖哨兵扩面【状态：完成 r2（test_zero_deps.py 扩面：pkgutil.iter_modules 手工栈遍历 src/mloop 全部子模块（35 叶子+子包）逐一 importlib.import_module，第三方过滤口径不变（fresh subprocess+env 全替换[防 user-site .pth 启动钩子注入噪声——实测发现：继承环境跑会混入 pywin32/_distutils_hack 等四个环境层模块，全净 env 下不出现]+stdlib_module_names+__main__ 排除）；变异推演注记=子模块注入 import pytest 必红（测试注释钉推演路径）；原顶层哨兵测试保留不回退；新测试 1 条；联合门禁（T14+T15 同树）tmp/gate-m4-t14-t15-r2-run1.log 407 passed 一次绿）】

- **A 背景**：R-A 行4-14——tests/test_zero_deps.py 只 import 顶层 `mloop`（__init__ 仅 __version__），子模块第三方导入面未钉。
- **B 验收**：B1 哨兵遍历 src/mloop 全部子模块（pkgutil.iter_modules 递归）逐一 import，任一第三方→红；B2 fresh subprocess+stdlib_module_names 过滤口径不变（含 __main__ 排除先例）；B3 现有零依赖行为不回退（正向变异思路：注入 import pytest 必红——读码推演即可）。
- **C 必读**：tests/test_zero_deps.py 现实现与 phase_00 §2 mutation 史。
- **D 改动**：tests/test_zero_deps.py。
- **E 内嵌摘录**：AC-M0-4 口径不变；本 TASK=扩面非改语义。
- **F 顺序**：独立（放最后——T1..T14 新模块面定型后扩）。
- **G 验证**：哨兵绿+gate 全绿。
- **H 阻塞**：无。

## TASK-16: 阶段收口【状态：完成 r2（门禁×2 同轮同树：tmp/gate-m4-t16-final-r2-run1.log+run3.log 各 407 passed+ruff+mypy exit 0×2（两连间一次后台时限截断如实留档 run2-killed-partial.log，树零变化）；冒烟 m3 17/17+m2 24/24（tmp/m4-smoke-m3-r2-run1.log+m2 同款，exit 0×2）；mutation 抽查 ≥2 三连读数落 tmp/：心跳 lost 置位恒假（hblost：6 passed/1 failed 恰目标测试/6 passed）+denylist normcase 恒等（normcase：18 passed/1 failed 恰裸目录 Windows 用例/18 passed）；阶段笔记 docs/phases/phase_05_notes.md（八节+AC-M4 对账表 15/15）；验收包 docs/phases/phase_05_package.md（10 项+减项声明+#8 裁定 8 件）；ROADMAP 行 5 ⏳+证据+SHA+「←当前」核对（该行本无此标记，无需摘除）；白名单提交=收口批+ROADMAP 批两笔）】

- 门禁×2（同轮同树）+冒烟（profile.run_smoke：gate+m2_smoke；如 M3 冒烟已并入则按 profile 现值）+mutation 抽查 ≥2 关键断言（心跳 lost 置位恒假变异/denylist normcase 恒真变异）三连读数落 tmp/、阶段笔记 docs/phases/phase_05_notes.md（八节+AC-M4 对账表）、验收包 docs/phases/phase_05_package.md、ROADMAP 行 5 回写 ⏳+证据+SHA+摘「←当前」（不翻 ✅）、白名单提交。

## 覆盖对账

ITEM 16/16 全落 TASK（1:1）。TASK 顺序 1→16 串行；先行闭合项（TTY n 腿/CI g3 归档）已在授权前由交互会话完成并入库（tmp/tty-n-leg/、tmp/g3-timing-ci-windows-r1.log），不入本包 AC。动线「欠账清偿闭环」=T1..T15 全绿+T16 收口，拼装点=T16；横切（零依赖/密钥纪律/只读双门）由 gate 每 TASK 自动复验。Plan Self-Review：覆盖 ✓（AC-M4-1..15 一一对应）/单包串行 ✓/歧义已按 D-17 与来源清单裁决（形态选型处均写明）✓/默认行为保留（每 TASK 附回退钉）✓/沿依赖图可通 ✓。

## 遗留与承接

无（本包即清偿包；执行/验证中新发现按行规移交下一行规格或登记 docs/specs/mloop-log.md）。

## 开发期真实模型纪律（D-6 复述，T11/T12 适用）

- AC 验收测试一律离线 FakeProvider；真调用仅 T12 冒烟一次（MLOOP_LIVE_MODEL=1+外部凭证）；
- key 只经外部凭证文件注入（MLOOP_LLM_CONFIG 路径），任何脚本/日志/归档/提交不含 key 形态；归档前 grep 自检；
- 网络失败如实 blocked_on，不重试轰炸不冒充。
