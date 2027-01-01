# 阶段笔记：M4 硬化与闭环清偿（phase_05）

> 规格锚点：docs/specs/mloop.md §7 AC-M4-1..15 + §8.2 D-6/D-17；任务包 docs/tasks/M4-hardening-closure-tasks.md（16 TASK 串行）；口径以该规格为准。
> 执行轮：run autopilot-20270101-223358（r1，2027-01-01/02 交夜间，完成 TASK-1..10 提交链 f558233→218db0b→1443668→7e436e5→2178a42，TASK-7 状态行由续轮补记）；run autopilot-20270102-001718 r1（2027-01-02 00:57 起，执行超时 2400s 终止于 TASK-11 门禁途中，代码在工作区、门禁日志 pytest 53% 截断）；同 run r2（2027-01-02，本笔记主体：续做 TASK-11..16 全部收口）。

## 1. 目标与范围

本阶段为清偿轮：M0-M3 收官移交的全部欠账（行 4 门 2 返工清单 5 条 + 行 3 移交 11 条 + D-17 用户裁定范围）一次闭环，AC-M4-1..15 全绿。任务包 16 TASK：ITEM-1..15 一一对应 AC-M4-1..15（覆盖对账见任务包末节），TASK-16=阶段收口。先行闭合项（授权前由交互会话完成并入库，不入本包 AC）：TTY n/always_deny 真机腿（tmp/tty-n-leg/）、CI g3 windows 读数归档（tmp/g3-timing-ci-windows-r1.log）。
不做：judge 沙箱层实现（judge-adopt-policy.md 只列设计要点，后续里程碑）、worktree 隔离、规格变更（D-17 范围冻结）。

## 2. 设计决策

1. **MLOOP_LIVE_MODEL 开关门形（AC-M4-11）**：门设在 `_build_model_client` 入口（cli.py:472 起）而非 llm/config.py 工厂——真实 provider 构造只有 CLI 一条路，FakeProvider 测试路径不经此函数天然不受开关影响；未设（非 "1"）即 UsageError，文案指引开关与 D-6 外部凭证纪律。
2. **真冒烟凭证提取选型（AC-M4-12）**：外部凭证文件为 mllm 富格式（providers/api_keys/default_provider 结构），不能直喂 `LLMConfig(**data)`——脚本内提取 zhipu 段（default_provider=zhipu 核验）构造 LLMConfig 直调 ConfiguredHTTPClient；key 仅进程内存，任何文件/日志/归档零落盘（偏离 B1 字面「MLOOP_LLM_CONFIG 指外部凭证文件」的原因与去向如实记录于任务包状态行）。
3. **mloop.toml 消费方键语义（AC-M4-9）**：五键（预算两键/单步超时/双熔断）三层覆盖 CLI>toml>5.4 默认；goal 级模板声明压全局默认（规格 5.4「goal 级可再覆盖」语义，D-15 同构）；未知键忽略（用户手写配置向前兼容选型，严格拒绝会破坏既有 init 产物）。
4. **report_only 收尾边形态（AC-M4-10）**：lifecycle 子命令扩展 `mloop goal done <goal_id>`（与既有 lifecycle 动作同构，goal_done audit 行自动入账）——非 report_only 状态 UsageError 退 2。
5. **mcp 版本协商集（AC-M4-14）**：支持集=("2024-11-05","2025-06-18") 写明于常量；集外/缺省/非字符串→回服务器最新支持版 2025-06-18（MCP 协商语义=客户端拿服务器版自行决定，不逐字回显垃圾值）；id 校验 string/int/float 三型放行、bool 显式排除（Python bool 是 int 子类）、null=通知语义放行；非法 id → -32600 且响应 id=null（非法 id 不可回显）。
6. **denylist normcase 选型（AC-M4-3）**：os.path.normcase 语义（Windows 小写+原分隔符、POSIX 恒等）+分隔符折返 "/" 的 `_normcase` 助手——编码各平台原生大小写敏感性；fnmatch 内部本走 normcase 故通配行为天然不回退（mutation 2 复证：恒等变异下精确模式测试仍绿=fnmatch 深度防御，裸目录测试红=首规则 normcase 正是测试钉的点）。
7. **零依赖哨兵扩面口径（AC-M4-15）**：pkgutil.iter_modules 手工栈遍历全部子模块（35 叶子+子包）逐一 importlib.import_module；fresh subprocess+env 全替换（仅 PYTHONPATH+PYTHONUTF8）——继承环境跑会混入 user-site .pth 启动钩子注入的四个环境层模块（pywin32_bootstrap/pywin32_system32/_distutils_hack/__editable___finder），全净 env 下不出现；过滤 stdlib_module_names+__main__ 排除口径不变。
8. **F1.7 压缩接线（AC-M4-8）**：AgentLoop 每工作轮前 should_compact（LoopConfig.compact_trigger_tokens 默认 200000=规格 5.4 budget_tokens 口径，0.7 因子）→compact 后继续；CONTEXT_COMPACTED 新增为第 14 个内核事件（test_b7 计数钉 13→14 同步）。
9. **judge adopt 政策（AC-M4-13）**：七项执行语义声明表（缺一不接）+沙箱六分项列为后续里程碑设计输入，本包只出政策文档不实现沙箱；接入一句话判据=只读文档与 eval 声明的人能回答七问且全部可核。
10. **wrapup 容错口径（AC-M4-5）**：X1「crash 记台账退出 2」一致化——收尾轮 ModelCallError→crash 台账行（iter 收尾形态）+wrapup_crash audit+exit 2，不再裸 traceback 逃逸 cli.main；收尾轮零工具零写故无需 journal revert。
11. **审计行补齐最小形（AC-M4-4）**：goal_delete/eval_freeze 两动作各一行（eval_freeze 含 freeze_digest），D-7 四类动作集闭合；句柄 with 关闭口径（approvals.py 先例）。
12. **traversal 防御单源（AC-M4-6）**：read_ledger 读侧镜像 append 侧双检查；eval_id 校验单源=Eval 构造器常量（EVAL_ID_PATTERN，测试 import 不复制）；eval new 校验前置（非法 id 零残留）。

## 3. 接口变更

- CLI 新增：`mloop goal done <goal_id>`（report_only 收尾边，AC-M4-10）。
- CLI 行为变更：真实 provider 构造需 MLOOP_LIVE_MODEL=1+MLOOP_LLM_CONFIG（AC-M4-11，无 key 时原先静默走 env key 路径，现在无开关直接拒）。
- mloop.toml 模板补 [runner] 段；load_run_defaults 五键消费（AC-M4-9）；ConfigError→UsageError 退 2。
- MCP initialize：protocolVersion 支持集协商（原为逐字回显）；JSON-RPC id 类型校验（AC-M4-14）。契约文档 docs/api_contract.md §2 方法行与 `.mloop/` 寻址行同步修正（寻址行原文「向上找」与 find_mloop_dir 实现不符——实现只查启动 cwd，TASK-13 B4 复扫发现并修正）。
- 内核事件：CONTEXT_COMPACTED 第 14 个（计数钉同步 13→14）。
- 新增只读文档：docs/judge-adopt-policy.md。

## 4. 数据结构与存储

- audit.jsonl 新增动作值：goal_delete、eval_freeze（含 freeze_digest 字段）、wrapup_crash、lease_lost（reason=heartbeat_store_init，T2 耗尽分支）——D-7 四类动作集闭合。
- ledger.jsonl：append flush+fsync+iter 单调校验（违反→StorageError）；trial_id/approval_id 改 UUIDv7（new_uuid_v7，规格 5.2；存量不迁移新行生效）。
- goals 表：goal new 预算种子与 budget_tokens 落库（T9）；heartbeat 耗尽置 lost（run 侧可观测）。
- transcript：_summarize 对 middle 工具结果写占位行 `[tool result omitted: {name|call_id}]`（原始 body 不进 transcript，T8）。
- 新资产：tmp/m4_live_smoke.py+tmp/m4-live-smoke-r1.log（AC-M4-12 归档）。

## 5. 关键实现

- **看板加固（T1）**：do_GET 兜底网 500 JSON（与 mcp -32603 对称）+BaseHTTPRequestHandler.timeout=30s+daemon 线程注释+405 排空 capped/Connection: close（>1MB 与 chunked 安全处置）。
- **心跳线程（T2）**：Store 构造移入 12 次指数退避重试（Store._CONNECT_RETRIES 形态）→耗尽置 lost+audit 行后线程退出——修复行 3 R-A-3「线程静默死亡、lost 永不置位」。
- **interrupt 配对（T7）**：interrupt 返回路径构造 "interrupted" 信封 tool_result 配对同 id——修复 assistant tool_use 无配对的 wire 断言形态；anthropic message_start 取 usage.input_tokens（缺省 0）。
- **熔断/超时注入（T9）**：cmd_run 熔断阈值经 circuit_breaker_tripped 新参+单步超时经 EvalRunner timeout_seconds 注入——toml 旋钮落到运行点，非只读配置。
- **mcp id/版本（T14）**：handle_message 提前校验 id 类型再分发；initialize 集内回显/集外最新版。

## 6. 测试策略

- 每 TASK 离线测试钉（FakeProvider/monkeypatch/tmp_path），新测试合计 30 条：T1 +2、T2 +2、T3 +2（skipif=nt）、T4 +1、T5 drill-4 用例、T6 +4、T7 口径批各项、T8 +4、T9 +6、T10 +2、T11 +3、T14 +3、T15 +1。
- 门禁读数链（全绿）：T1 373（tmp/gate-m4-t1-run1.log run1 ruff BLE001 拦截留痕→run2 绿）→T2 375→T3 377→T4 378→T5 379（run1 import 序拦截→run2 绿）→T6 383→T7 388（baseline-r1 合并树）→T8 392→T9 398→T10 393→T11 403（tmp/gate-m4-t11-run2.log；run1 被 r1 执行超时截断于 pytest 53%，如实留档 tmp/gate-m4-t11-run1.log）→T14+T15 联合 407（tmp/gate-m4-t14-t15-r2-run1.log，一次绿；403+3+1 精确对账）→收口双门禁同轮同树 407×2（tmp/gate-m4-t16-final-r2-run1.log 407 passed 398.04s+tmp/gate-m4-t16-final-r2-run3.log）；两连之间一次后台时限截断尝试如实留档（tmp/gate-m4-t16-final-r2-run2-killed-partial.log，pytest 35% 处被杀，树零变化）→r5 返工复跑同树全绿（tmp/m4-r5-gate-run2.log，tests os.chdir 全量清偿树）。
- 冒烟：m3 17/17（tmp/m4-smoke-m3-r2-run1.log，端口 7737 真打+MCP stdio 真握手——T14 协议变更后不回退）+m2 24/24（tmp/m4-smoke-m2-r2-run1.log）；r5 返工复跑双绿留档（tmp/m4-r5-smoke-m3-run1.log 17/17+tmp/m4-r5-smoke-m2-run1.log 24/24）。
- 变异抽查 ×2（三连读数绿/红/绿）：
  - 心跳 lost 置位恒假（goals.py:262 `if False and store is None`）：test_lease_race 6 passed（baseline）→1 failed 恰好 test_heartbeat_store_init_failure_sets_lost_and_writes_audit（red）→6 passed（restored）——tmp/mutation-m4-t16-hblost-{baseline,red,restored}.log。
  - denylist normcase 恒等（safety.py `_normcase` return value）：test_safety 18 passed→1 failed 恰好 test_bare_directory_pattern_catches_case_variants_windows（精确模式测试经 fnmatch 内建 normcase 深度防御仍绿，与本表 §2.6 选型注记互证）→18 passed——tmp/mutation-m4-t16-normcase-{baseline,red,restored}.log。
- 付费真冒烟（AC-M4-12）：MLOOP_LIVE_MODEL=1+凭证提取（glm-4-flash=provider 表 free=True）→complete() max_tokens=64→实测 input:10/output:3=13 tokens（预算 <1k，远低于付费上限 20M）、stop_reason=END_TURN、reply=OK；无 key 形态自检 grep（sk-/49 位 key 片段/env 名）三归档文件全净；失败形态如实留档（attempt1 fallback_keys[0]→HTTP 401 该 key 已失效，tmp/m4-live-smoke-r1-attempt1-401.log；换 [1] 后成功——PRO 指引「用第一个」与实况不符，如实记录）。
- 未测/披露：judge 沙箱层无实现无测试（政策文档显式声明后续里程碑）；mloop.toml 消费方的 goal 级模板压全局路径混合态（T9 状态行如实注记：该门 pytest 段在 T9+T10 并存树、ruff/mypy 段在 T9+T11 尾树）；stdio 探针依赖真子进程（test_mcp 三形态一次进程四请求）。

## 7. 踩坑记录

1. **r1 执行超时截断门禁（run 001718 r1，2400s）**：TASK-11 门禁跑到 pytest 53% 被终止，代码留在工作区、日志半截。续轮处置=证据纪律（截断日志改不改名都留档，重跑用新文件名 run2）+checkpoint 恢复（r1 死前已把断点写清「T11 已实现、待重放门禁」）。教训：全量门禁单跑约 7-10 分钟，40 分钟预算内单步安全，但「实现+门禁+提交」链要一次性做完再落 checkpoint，不留半截状态。
2. **`python -I` 与用户区 editable 安装冲突（T12/T15 双命中）**：mloop 装在用户区（pip 默认 --user），`-I` 隔离模式不加载 user site → ModuleNotFoundError。T12 冒烟脚本改用普通 python（自制脚本无不可信内容）；T15 哨兵反向利用同机制：子进程 env 全替换（无 USERPROFILE）→user site 不进 sys.path→.pth 启动钩子（pywin32_bootstrap 等四个环境层模块）不注入——继承环境跑会把环境噪声误报为第三方导入。**坑的通用形**：user-site 安装环境下，-I 是「加载不到」，继承 env 是「加载太多」，哨兵类测试必须显式控制加载面。
3. **外部凭证文件结构假设失配（T12）**：任务包 B1 假设 MLOOP_LLM_CONFIG 直指外部文件即可（隐含 {api,model,api_key} 简单结构），实际是 mllm 富格式——直喂 LLMConfig(**data) 会 TypeError（意外键）。处置=脚本内提取+偏离声明（§2.2）；**教训**：授权记录说「凭证文件结构 providers/api_keys/default_provider」时就该对照 B1 字面流程提前发现失配，开工前读一遍真文件结构（脱敏）能省一轮返工。
4. **凭证 PRO 指引与实况不符（T12）**：文件内 PRO 注记指「用第一个」fallback key，实测 fallback_keys[0] 401（key 已失效）、[1] 才有效。处置=按实况用 [1]+如实归档 401（tmp/m4-live-smoke-r1-attempt1-401.log）+任务包注记。教训：凭证文件内的指引文本可能过期，401 时按序探测（每 key 至多一次，非轰炸）并归档每次读数。
5. **api_contract.md:51 陈旧表述（T13 B4 复扫发现）**：两 README 修正后 grep 复扫发现契约文档同一句「向上找」残留——find_mloop_dir 实现只查启动 cwd（cli.py:132-137，错误消息文案「at or above」倒是误导性残留）。处置=契约文档一行修正；源码 docstring 文案未动（T13 范围=文档）。教训：「无残留」验收要扫全部文档面，不只改过的文件。
6. **LLMRequest.model 必填（T12 脚本首跑 TypeError 前修复）**：构造真请求时 model 是必填字段（tests/test_wire_openai.py 形态=base dict 带 model）——对照测试文件构造形态再写脚本，避免一次失败循环。
7. **Edit replace_all 批量删行的吞换行陷阱（r5 返工实测）**：用「\n+缩进行」形态的 old_string 配 replace_all 删行，10 处替换中 6 处（被删行下一行直接是代码、中间无空行者）连行尾换行一起被吞，下一行被并到上一行行尾成语法损伤（`cli.main([...])    assert …`）；仅被删行后跟空行的 4 处无损。**安全形**：old_string 带前一行尾部片段作锚（两行整体替换），或删行后立即 ruff/编译快检再进门禁——本轮靠 ruff 快检当场拦下，未浪费一轮全量门禁。

## 8. 遗留与下一步

- **遗留（无阻塞）**：①judge 沙箱层=后续里程碑（政策文档 §沙箱化设计要点六分项即设计输入）；②T9 混合态门禁读数（pytest 段与 ruff/mypy 段不在同树）已被收口双门禁 407×2 全同树读数覆盖，不再是缺口；③AV 抖动台账族判据第 3 版继续有效（本阶段门禁/冒烟全程未挂）。
- **unverified 清单**：无（AC-M4-1..15 全部有测试/归档证据；AC-M4-12 付费冒烟已实跑归档）。
- **下一步**：行 5 保持 ⏳ 待人追认（机器初审+人门 2 由 runner/人执行，本模式不翻 ✅）；大纲后续行按 ROADMAP 顺序推进。
- **交接注记**：本阶段后 mloop 全部 15 里程碑 AC（M0-M4）实现完毕；spec §8.2 决策登记 D-1..D-17 无新增（本轮选型均为实现级，记录于本文 §2）。

## 9. AC-M4 对账表（15/15）

| AC | 项 | 证据 | 状态 |
|---|---|---|---|
| AC-M4-1 | 看板加固 | TASK-1 提交 d27889e；test_dashboard 21/21（双门不回退）；损坏 ledger JSON 响应+排空边界测试 | ✅ |
| AC-M4-2 | 心跳线程加固 | TASK-2 提交 135e93f；test_heartbeat_store_init_failure_sets_lost_and_writes_audit+重试窗恢复用例；mutation 三连红（hblost）证测试有效 | ✅ |
| AC-M4-3 | denylist 大小写 | TASK-3 提交 1193715；Windows skipif 用例 ×2；mutation 三连红（normcase）证测试有效 | ✅ |
| AC-M4-4 | 审计行补齐 | TASK-4 提交 24486b8；goal_delete/eval_freeze 读回断言用例 | ✅ |
| AC-M4-5 | wrapup 容错 | TASK-5 提交 c7ed621；drill-4（exit 2+台账 crash 行+无裸 traceback+goal 不误关） | ✅ |
| AC-M4-6 | traversal 批 | TASK-6 提交 05106c3；read_ledger 读侧守卫+五点位 slug 校验+零残留+compare 变体名拒穿越；新测试 4 条 | ✅ |
| AC-M4-7 | 口径批 | TASK-7 提交 218db0b；UUIDv7×2/fsync+iter 单调/interrupt 配对/message_start input_tokens；tests os.chdir 全量改 monkeypatch.chdir——r4 版仅 test_m2_drills 单文件转换，机器初审 FAIL；r5 返工全量清偿：6 文件 48 处 os.chdir→monkeypatch.chdir（test_cli 24/test_resume 8/test_dashboard 6/test_cli_m2 4/test_lease_race 4/test_doctor 2，口径同 test_m2_drills 先例=helper 加 monkeypatch 参数+用例内裸 chdir 对改 monkeypatch.chdir 自动还原），grep tests/ 归零读数 tmp/m4-r5-grep-chdir-zero.log，返工后门禁+冒烟复跑双绿（tmp/m4-r5-gate-run2.log/smoke-m3/smoke-m2） | ✅ |
| AC-M4-8 | F1.7 接线 | TASK-8 提交 1443668；压缩触发+占位行+首尾保留测试 ×4；CONTEXT_COMPACTED 第 14 事件 | ✅ |
| AC-M4-9 | mloop.toml 消费方 | TASK-9 提交 7e436e5；load_run_defaults 五键三层覆盖+goal new 种子+熔断/超时注入；新测试 6 条 | ✅ |
| AC-M4-10 | report_only 收尾边 | TASK-10 提交 2178a42；`mloop goal done` lifecycle 同构+draft 拒绝+budget warn 路径闭环测试 ×2 | ✅ |
| AC-M4-11 | MLOOP_LIVE_MODEL 开关 | TASK-11 提交 3677210；未设拒/设 1+假配置离线构造/设 1 无配置仍拒测试 ×3（全离线） | ✅ |
| AC-M4-12 | 智谱真冒烟 | TASK-12 提交 4dd98c9；tmp/m4-live-smoke-r1.log（13 tokens/END_TURN/reply=OK）+401 如实留档+无 key 形态 grep 自检净 | ✅ |
| AC-M4-13 | judge 政策文档+README | TASK-13 提交 45e1a71；docs/judge-adopt-policy.md（七项声明+沙箱六分项）+两 README 对齐+api_contract:51 同修；grep 残留净 | ✅ |
| AC-M4-14 | mcp 协议容忍级 | TASK-14 提交 2de7dd6；版本协商支持集+id 三型校验；单测 ×2+真 stdio 探针三形态；m3_smoke 17/17 不回退 | ✅ |
| AC-M4-15 | 零依赖哨兵扩面 | TASK-15 提交 768f21c；35 叶子全 import 断言；407 passed 含本条 | ✅ |

> 状态列 ✅ 指「本执行侧证据齐、自验全绿」；行收口按授权仅写 ⏳，翻 ✅ 待人。
