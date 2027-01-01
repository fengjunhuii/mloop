# M3 看板+宿主 独立代码评审（phase_04_review）

评审者上下文：独立代码评审者，未参与实现、未读实现者的 phase_04_notes.md 与任务包 docs/tasks/M3-board-host-tasks.md（独立性原则：只拿规格验收标准+diff+契约）。评审发生轮：run autopilot-20270101-151506 r5（2027-01-01）。事实源：docs/specs/mloop.md §3.1 F6.2/F6.3/F4.4、§7 AC-M3-1..5、§8.2 D-4/D-11/D-15/D-16；docs/api_contract.md；评审时工作区 diff；dev-loop 发现格式 / 代码反模式清单 / dev-test-strategy 测试纪律。验证手段：聚焦测试 5 文件全量跑（37 passed）、直接函数探针、真实 stdio 端到端 subprocess 复现、AST 门合成探针、实现者 mutation 日志旁证。**发现全文（五要素逐条）=tmp/m3-r5-review-findings.md（已随 commit dee23a8 入库），本文件为正式记录+处置对照。**

## 一、发现清单（三态摘要；全文见 tmp/m3-r5-review-findings.md §1）

| # | 严重度 | 一句话 | 三态 |
|---|---|---|---|
| F-1 | 高 | MCP stdio 未强制 UTF-8：非 GBK 字符（emoji）杀死 server（exit 1 零响应）；GBK 中文产出非 UTF-8 字节宿主解析失败——违反契约「-32603 进程不退出」与 stdio UTF-8 约定；测试全绿只因夹具全 ASCII | 已证实（两轮端到端 subprocess 复现） |
| F-2 | 中 | ledger_tail n≤0 时 `rows[-0:]` 返回全量台账，100 行上限被绕过（-0 切片语义；钳制只处理上界） | 已证实（直接执行复现：n=0/-3→全量） |
| F-3 | 中低 | AC-M3-1 静态门不设防属性式 `Path(p).open("w")` 写打开（opens 只收 ast.Name 形态、WRITE_CALL_NAMES 不含 open）——门完整性洞（现有代码无违规） | 已证实（合成 AST 探针） |
| F-4 | 低 | 契约承诺的 -32700/-32603 分支零测试覆盖（恰是 F-1 证明「进程不退出」不成立的分支无失败形态测试能红） | 已证实（grep 零命中+源码走读） |
| F-5 | 低 | 契约 `GET /api/reports/{goal_id}` 返回缺 `goal_id` 字段记载（实现多返回；文档-实现偏差） | 已证实（逐字对照） |
| F-6 | 低 | `report_for_variant` 对损坏报告静默跳过返回更旧一份，与列表端点标 `unreadable` 的行为不一致（弱吞错形态） | 已证实（代码路径走读） |
| F-7 | 低 | `mloop run` 结束 payload 的 `calibration` 字段无直接断言（契约 §3 明文字段；回归可静默删改） | 已证实（grep+测试走读） |
| F-8 | — | should_run Protocol 收窄改变既有行为？ | 已排除（两调用点+签名逐字匹配+逻辑零改动） |
| F-9 | — | best_from_ledger 方向感知/metric 回退错误？ | 已排除（探针 up/down/空表/非数值+双 `_metric_direction` 逐字同） |
| F-10 | — | 看板 HTTP 面路径穿越/注入？ | 已排除（白名单正则+`.`/`..` 显式拒+不 percent-decode+无字符串拼 SQL+esc 转义；open_ro 重试=文档化 AV 锁族） |
| F-11 | — | SQLite ro 连接是否真零写？ | 已排除（唯一 connect=mode=ro+execute 全内联 SELECT 被 AST 门断言+无 Store 实例化+mtime 腿实测；-wal/-shm 边车已在 docstring 披露） |
| F-12 | — | 端口守卫顺序/双绑/占用报错形态？ | 已排除（守卫先于 bind+allow_reuse_address=False+占用 exit 2；D-4 三要素全钉） |

## 二、对照结果（全文见 tmp/m3-r5-review-findings.md §2/§3/§4）

- 代码反模式清单八条：吞错**边缘命中 1 处**（=F-6 弱吞错）；巨文件**边缘观察**（cli.py ~1424 行再 +130，板本体/投影已独立成模块，建议后续 run 主环拆分时评估）；其余零命中（逐条对照记录在全文 §2）。
- 测试纪律九禁令：**边缘命中 1 条**（#5 不读源码当断言：test_dashboard.py:105-107 对 dashboard.py 源码文本存在性断言；缓解=DEFAULT_PORT 真常量断言+回环行为全走实连，建议改行为断言）；其余零命中（期望值具体且手算，mutation 日志吻合，全文 §3）。
- 契约安全三问：13 端点/工具逐条核对完毕，除 F-1/F-2/F-5 三处外全部一致（全文 §4）。

## 三、收尾两行（评审者原文）

已验证：聚焦套件 5 文件全量跑（37 passed，134s，离线，端口 0）；ledger_tail n 边界、best_from_ledger 方向、AST 门洞（合成探针）、MCP stdio 编码（emoji 与纯中文两轮端到端 subprocess 复现）、管道默认编码探针（gbk）均亲手执行复现；Protocol 签名/调用方、双 _metric_direction、端口守卫路径、契约逐字段为走读核对；实现者 mutation 红绿日志（tmp/mutation-m3-r4-*.log）旁证关键断言敏感。
未验证：AC-M3-2/AC-M3-4 的宿主会话人腿（装真插件/接真 Codex 的冒烟记录，diff 内不可见）；7737 端口真机冒烟（m3_smoke.py，按评审纪律未运行以免占用授权端口）；除 5 个聚焦文件外的其余既有测试文件未跑。

## 四、处置记录（修复轮+复验轮）

**修复轮（run 151506 r6，2027-01-01）**：F-1..F-7 全部按评审建议修复，随半成品由交互会话代为落盘（commit dee23a8）：

| # | 处置 | 落点 |
|---|---|---|
| F-1 | serve() 入口 `_force_utf8_stdio()`（stdin/stdout reconfigure utf-8 + errors=replace）；失败形态测试 `test_stdio_subprocess_utf8_roundtrip`（emoji 标题真 stdio 往返，断言 UTF-8 解码正确非 gbk mojibake、exit 0） | src/mloop/mcp.py:169-178；tests/test_mcp.py:161 |
| F-2 | 下界显式化：`tail = rows[-clamped:] if clamped > 0 else []`（n≤0 → 空集）；测试钉 0/-3 → n==0 且 rows==[]；契约 §2.1 注记「n≤0 → 空集，评审 F-2」 | src/mloop/projection.py:281；tests/test_mcp.py:89-97；docs/api_contract.md:61 |
| F-3 | AST 门补属性式：opens 检查纳入 `ast.Attribute` 且 `func.attr=="open"`（mode 一律断言读默认）；合成逃逸形态入测试 | tests/test_dashboard.py:60-94,137 |
| F-4 | -32700 腿=`test_stdio_parse_error_answers_then_survives`（坏 JSON 行后接 ping，断言两响应且存活）；-32603 腿=`test_unexpected_tool_exception_is_32603_with_id_echo`（monkeypatch 注入异常，断言 id 回显+进程存活） | tests/test_mcp.py:202,223 |
| F-5 | 契约补 `goal_id` 字段记载（文档对齐方向——多余字段向后兼容，实现不动） | docs/api_contract.md:40 |
| F-6 | `report_for_variant` 损坏文件计入并附 `unreadable_skipped:[文件名]` 披露（与列表端点同形）；契约注记 | src/mloop/projection.py:212-237；docs/api_contract.md:41 |
| F-7 | run payload 直接断言：`payload["calibration"]["scoreable"]==3`、`hits==2`（手算值） | tests/test_m3_wiring.py:73-78 |

**复验轮（run autopilot-20270101-173546 r1，2027-01-01，本 run）**：修复后树（=HEAD dee23a8，零改动复验）——
- 门禁两连绿：tmp/gate-173546-r1-run1.log、tmp/gate-173546-r1-run2.log（各 370 passed + ruff 全绿 + mypy 39 文件 clean；较修复前 354 增 16 条=修复新增测试全量在跑）；
- 冒烟：m3 看板+MCP stdio 17/17（tmp/m3-smoke-173546-console-r1.log，7737 端口验后释放）+ M2 命令面回归 24/24（tmp/m2-smoke-173546-console-r1.log）；
- mutation 三连（新断言抽查=F-2 下界）：基线绿 tmp/mutation-173546-taillow-baseline.log → 变异红（还原缺陷形态 `rows[-clamped:]`，恰 F-2 断言 `rows==[]` 挂）tmp/mutation-173546-taillow-red.log → 还原绿 tmp/mutation-173546-taillow-restored.log；
- 凭证：.harness/gate-logs/gate.json + smoke.json（GREEN，gate_evidence verify --require ×2 exit 0）。

已验证（复验轮）：上述四组读数全部本 run 实跑产出；修复后聚焦 49 passed 先行 sanity（五 M3 测试文件）。
未验证（复验轮）：同评审者 §三 未验证两项——宿主会话人腿（留人，见笔记 §8.1 与验收包 #8）；此项不因复验闭环。
