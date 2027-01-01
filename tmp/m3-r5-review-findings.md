# M3 独立评审发现（r5）

评审人：独立代码评审者（未参与实现；未读 phase_04_notes.md / M3-board-host-tasks.md）。
事实源：docs/specs/mloop.md §3.1 F6.2/F6.3/F4.4、§7 AC-M3-1..5、§8.2 D-4/D-11/D-15/D-16；docs/api_contract.md；本次工作区 diff；dev-loop 发现格式 / 反模式清单 / dev-test-strategy 测试纪律。
验证手段：聚焦测试 5 个文件全量跑（37 passed）、直接函数探针、真实 stdio 端到端 subprocess 复现、AST 门合成探针、tmp/ 下实现者 mutation 日志旁证（红绿两态齐全）。

## 1. 发现清单

### F-1 MCP stdio 未强制 UTF-8：非 GBK 字符杀死 server；GBK 中文产出乱码字节 【已证实 · 高】
- 位置：`src/mloop/mcp.py:174-193`（serve() 的 `for line in sys.stdin` 迭代与 `sys.stdout.write`，均在编码兜底之外）
- 现象（五要素-现象）：goal 标题含 emoji 或任何 GBK 外字符时，一次 `goal_status` 工具调用使 server 以 `UnicodeEncodeError: 'gbk' codec can't encode character '\U0001f600'` 退出——exit 1、**零响应字节**；GBK 可表示的中文标题则正常退出但 stdout 字节为 GBK 编码，按 MCP 约定期待 UTF-8 的宿主 JSON 解析直接失败（UnicodeDecodeError）。
- 根因：serve() 依赖管道默认 locale 编码（本机实测 piped stdio = `gbk`/cp936，见探针 stderr `stdin enc: gbk stdout enc: gbk`），未 reconfigure/未走 `sys.stdout.buffer` 写 UTF-8；-32603 兜底 try 只包 `handle_message`，不包 stdout 写。
- 影响：本项目验收环境即中文 Windows（D-1/D-13），任何非 ASCII goal 数据经 MCP 三工具（should_run/goal_status/ledger_tail 的 payload 均含 title/change 文本）即触发；直接违反契约 §2「服务端未预期异常 → -32603（id 回显，**进程不退出**）」与 MCP stdio UTF-8 约定；AC-M3-2/AC-M3-4 的宿主可用性在真实（中文）数据下不成立。测试全绿只因 fixtures 全 ASCII。
- 建议：serve() 入口 `sys.stdin.reconfigure(encoding="utf-8", errors="replace")`、`sys.stdout.reconfigure(encoding="utf-8")`（或经 buffer 写字节）；把响应写出纳入失败降级（写失败时改 `ensure_ascii=True` 重试），并补两条失败形态测试（emoji 标题 / 纯中文标题）。
- 证据：两轮端到端 subprocess 复现——emoji 标题：`mcp exit: 1`、`stdout byte count: 0`、stderr 末行 UnicodeEncodeError；中文标题：`mcp exit: 0`、stdout UTF-8 解码失败、GBK 解码成功且 title 字段还原为中文（字节确为 GBK）。
- 归属：本次引入（mcp.py 为 M3 新增）。

### F-2 ledger_tail n≤0 返回全量台账，契约的 100 行上限被绕过 【已证实 · 中】
- 位置：`src/mloop/projection.py:265-268`（`clamped = max(0, min(n, 100))` 后 `rows[-clamped:]`）
- 现象：`n=0` 或负数时 `rows[-0:]` 等价 `rows[0:]` → 返回**全部**台账行（探针实测 5 行 fixture 全回；n=101 正确截到 5 行即上限生效）。
- 根因：Python 负切片的 -0 语义；clamp 只处理了上界，下界压到 0 后切片反而放开。
- 影响：MCP 宿主传 `{"n": 0}`（schema 声明 1-100，服务端未拒）即拿到未截断台账——数据本身可读故非越权，但违背契约 §2.1「上限 100」与最小返回原则；大台账下响应体与内存无界放大。
- 建议：`clamped == 0` 时返回空 `rows`；或 n<1 直接报工具级错误（isError），与 schema 声明一致。
- 证据：直接执行复现（n=10→5、n=0→5、n=-3→5、n=100→5、n=101→5）。旁证：实现者的 tailclamp mutation 日志（tmp/mutation-m3-r4-m2-tailclamp-red.log）只钉住上界（`assert 500 == 100` 红），下界无任何测试。
- 归属：本次引入。

### F-3 AC-M3-1 静态门对属性式 `.open("w"/"a")` 写打开不设防 【已证实 · 中低（门完整性洞）】
- 位置：`tests/test_dashboard.py:79-85`（opens 列表只收集 `ast.Name` 形态的 `open`；`WRITE_CALL_NAMES` 集合不含 `"open"`）
- 现象：合成 AST 探针证实 `Path(p).open("w")` 形态的写打开**完全绕过**静态门——裸 `open(p,"w")` 被捕获 1 处，属性式逃逸（call_names 含 "open" 但不在 WRITE_CALL_NAMES，mode 检查只看 bare-open）。
- 根因：门的两条腿（写调用名集合 + bare-open mode 检查）均不覆盖 `attr.open(mode)`。
- 影响：现有 projection/dashboard 代码无违规（当前只有 `path.open("r", ...)` 读），但模块 docstring 承诺的 "no file-write calls" 静态保障有洞，未来改动可静默滑过 AC-M3-1 静态腿。
- 建议：opens 检查纳入 `ast.Attribute` 且 `func.attr == "open"` 的调用（mode 一律断言 "r"）；execute 白名单化路径已示范了同样做法。
- 证据：AST 探针输出（bare-open 命中 1、write-call hits 为空、"escaped the gate: True"）。
- 归属：本次引入（该门为本 diff 新增）。

### F-4 契约承诺的 -32603 / -32700 分支零测试覆盖 【已证实 · 低】
- 位置：`src/mloop/mcp.py:182`（-32700 parse error）、`src/mloop/mcp.py:188-190`（-32603 internal error）；tests/ 目录 grep `32603|32700|parse error|internal error` 零命中
- 现象：契约 §2 声明的两个错误形态（畸形 JSON 行→-32700；未预期异常→-32603 且进程不退出）没有任何测试钉住。
- 影响：恰恰是「进程不退出」这一性质被 F-1 证明不成立，而它没有失败形态测试能红——失败形态清单里的「残缺结构」形态在 MCP 面缺失。
- 建议：补两条 stdio 子进程用例：坏 JSON 行后跟正常 ping（断言 -32700 后仍存活）；monkeypatch 或注入一个会抛异常的 tools/call（断言 -32603 id 回显且进程存活）。
- 证据：grep 无命中 + serve() 源码走读。
- 归属：本次引入。

### F-5 契约文档与实现偏差：`GET /api/reports/{goal_id}` 多返回 `goal_id` 字段 【已证实 · 低（文档对齐）】
- 位置：`docs/api_contract.md:40` vs `src/mloop/projection.py:209`
- 现象：契约写返回 `{"reports":[{file, payload}]}`；实现返回 `{"goal_id": ..., "reports": [...]}`。
- 影响：仅文档-实现不同步（多余字段向后兼容，看板按 `data.reports` 消费不受影响）；契约是 M3 演进单元闭包的事实源，偏差应收口。
- 建议：契约补注 `goal_id` 字段（或实现去掉该字段），二选一。
- 证据：两处逐字对照。
- 归属：本次引入。

### F-6 `report_for_variant` 对损坏报告静默跳过，与列表端点的标记行为不一致 【已证实 · 低】
- 位置：`src/mloop/projection.py:217-221`（`except json.JSONDecodeError: continue`）
- 现象：按 variant 取「最近一份参与报告」时，最新报告若损坏则被静默跳过、返回更旧的一份（200、无任何标记）；同一文件在 `reports_payload`（:206-207）会被标 `{"unreadable": true}`。
- 影响：宿主/用户拿到的是看似权威的旧报告，与 `mloop compare` 最新产物可能不一致；可诊断性降级（轻微吞错形态）。
- 建议：与列表端点同形——损坏文件计入并标 unreadable，或返回 5xx 语义。
- 证据：代码路径走读（两处 except 分支对照）。
- 归属：本次引入。

### F-7 `mloop run` 结束 payload 的 `calibration` 字段无直接断言 【已证实 · 低（测试缺口）】
- 位置：`src/mloop/cli.py:941`（payload["calibration"]）vs tests（test_m3_wiring 只断言 outcome/iterations；test_calibration 直接读文件不读 payload）
- 现象：契约 §3 明文「hit-rate … `mloop run` 结束 payload 的 `calibration` 字段、看板与 goal_status 同源输出」；该字段没有任何测试钉住（看板与 goal_status 两侧均有直接断言，唯独 run payload 侧缺失）。
- 影响：回归时该字段可被静默删改而测试不红（「收集了不消费」的测试面版本）。
- 建议：在任一 run 集成测试加一行 `assert payload["calibration"]["scoreable"] == <手算值>`。
- 证据：grep + 全部相关测试走读，确认无直接断言。
- 归属：本次引入。

### F-8 goals.py `should_run` Protocol 收窄改变既有行为？ 【已排除】
查了什么：should_run 全仓仅两处调用（`cli.py:586` 传 Store；`projection.py:240` 传 ReadOnlyGate）；`Store.get_global_flag(key: str) -> str | None`（storage.py:337）与 `pending_approval_count(goal_id: str | None = None) -> int`（storage.py:424）与 GateReader Protocol 逐字匹配；门逻辑体一字未改（同两查询同序）。纯结构性类型收窄，零行为变化；聚焦套件全绿。

### F-9 projection.best_from_ledger 方向感知 / metric 方向回退错误？ 【已排除】
查了什么：直接执行探针——`direction="up"` 取最大（0.5）、`"down"` 取最小（0.2）、非数值 signal_value 行跳过、空表返回 None、方向参数默认 up；与 cli `_resume_state` 的 keep 方向语义一致。两处 `_metric_direction`（cli.py:530 与 projection.py:97）逻辑逐字相同（TemplateError→"up" 回退，metric 角色信号优先）。无回退方向错误。

### F-10 看板 HTTP 面路径穿越 / 注入？ 【已排除】
查了什么：`_require_id` 白名单正则 `^[A-Za-z0-9._-]{1,120}$` + `.`/`..` 显式拒绝；`urlparse` 后按 `/` 切段且**不做 percent-decode**（`%2e%2e` 不展开、含 `%` 即被正则拒）；reports 两段 id 同样过 `_require_id`；`/api/goals/../ledger` 实测 400（test_error_paths 亦钉）；SQL 全部内联 SELECT 字面量（AST 门逐条断言），无字符串拼 SQL；页面渲染全部经 `esc()` HTML 转义（含 preview_payload 截 80 字符后转义），`rateCell` 只插数值。资源面：ThreadingHTTPServer daemon 线程 + 回环限定 + 每请求短命 ro 连接，open_ro 锁重试上界约 64s 有文档化触发条件（AV 锁族），本地威胁模型下可接受。

### F-11 零写路径承诺（SQLite ro 连接是否真的零写）？ 【已排除】
查了什么：`open_ro` 是全模块唯一 connect（URI `mode=ro`，缺文件先 `is_file()` fail-fast）；projection 全部 execute 为内联 SELECT 字面量且被 AST 门逐条断言 SELECT 开头；无 Store 实例化（AST 门断言）；`read_calibration`/`_read_jsonl` 均只读打开；cmd_status 富化同样只读。mtime 运行时腿实测钉住 db 本体（-wal/-shm 边车副作用已在 dashboard.py docstring 披露，与 AC-M3-1 字面口径一致）。37 个聚焦测试全绿佐证。

### F-12 端口守卫顺序 / 双绑 / 占用报错形态？ 【已排除】
查了什么：cmd_board 顺序=find_mloop_dir → 端口域检查（99999→exit 2 于 bind 前，测试钉）→ bind（OSError→UsageError→exit 2，测试钉）→ announce；`allow_reuse_address=False` 防静默双绑（测试钉：同端口二次 bind 抛 OSError）；普通 socket 占用→exit 2 且 stderr 含 "bind"（测试钉）。契约 §1「先绑定后输出」逐字落地。D-4（7737/回环/无 token）三要素全钉。

## 2. 反模式清单对照结果

| # | 反模式 | 结果 |
|---|---|---|
| 1 | 吞错 | **边缘命中 1 处**：F-6（report_for_variant 对损坏报告静默 continue，无留痕；列表端点同场景有标记，属不一致的弱吞错）。mcp serve 的兜底 except Exception 有 noqa+行内理由+转为 -32603 响应（合规，非吞错）；dashboard do_GET 的各 except 均转显式状态码（合规）。 |
| 2 | 脚本批改源码 | 零命中（diff 无成批脚本改码）。 |
| 3 | 说不出触发条件的防御 | 零命中（open_ro 重试=文档化的 AV 锁族；`params or {}`=JSON-RPC params 可省略语义；`value or default` 类无）。 |
| 4 | 压掉检查不写理由 | 零命中（`# noqa: BLE001` 处带行内理由「deliberately the last-resort net…」。 |
| 5 | 无信息量注释 | 零命中（新增注释均为 why 型并引用 D-15/AC/评审编号）。 |
| 6 | 绕开类型系统 | 零命中（Protocol 结构化收窄正用；无 any/as-unknown 断言）。 |
| 7 | 巨文件持续承载新功能 | **边缘观察（未判命中）**：cli.py ~1424 行本次再 +130，但板本体/投影独立成 dashboard.py+projection.py，cli 增量属命令层接线（board 为薄壳），校准钩子位于 run 主环职责内。建议后续 run 主环继续拆分时一并评估。 |
| 8 | 收集了不消费 | 零命中（best/calibration 在看板列与 MCP 载荷均有真实消费点；测试面缺口单列为 F-7）。 |

## 3. 测试纪律对照结果

| # | 禁令 | 结果 |
|---|---|---|
| 1 | 不弱化测试 | 已逐条对照，无命中（新测试无 skip/xfail/放宽容差/注释断言）。 |
| 2 | 不碰真环境 | 已逐条对照，无命中（tmp_path 隔离、端口 0、FakeProvider、无网络；MCP/看板用本地真进程+回环属正当冒烟层；m3_smoke 的 7737 为授权验证端口且脚本自述，本次评审未运行它）。 |
| 3 | 不等真实时间 | 已逐条对照，无命中（测试无 sleep；m3_smoke 的 /healthz deadline 轮询属冒烟脚本层）。 |
| 4 | 不写变化探测器 | 已逐条对照，无命中（恰 3 工具/插件 args 等断言均为 AC 与契约原文钉死，非内部实现探测）。 |
| 5 | 不读源码当断言 | **边缘命中 1 条**：`tests/test_dashboard.py:105-107` `test_board_bind_contract_is_loopback_default_7737` 对 dashboard.py 源码做文本存在性断言（`"127.0.0.1"` in source）。缓解：DEFAULT_PORT==7737 是真常量断言、回环行为另有全部测试经 http://127.0.0.1 实连的行为证据、且代码无 --host 参数使 0.0.0.0 不可达。建议改为行为断言（如显式断言 BoardServer 内部 address 元组），降文本脆断。test_ast_scan 属架构守护例外（读的是调用/import 结构），合规。 |
| 6 | 不给单测加超时/重试 | 已逐条对照，无命中（subprocess timeout= 是子进程上限非测试重试）。 |
| 7 | 跳过要追查 | 已逐条对照，无命中（无跳过）。 |
| 8 | 不用失真替身 | 已逐条对照，无命中（FakeModelClient 边界在 CLI provider 入口；MCP 另有真 stdio 子进程真实冒烟腿）。 |
| 9 | 不写从不失败的测试 | 已逐条对照，无命中（期望值具体且手算：校准 oracle 6/9 与独立复算一致——baseline 3/4 + candidate 3/5；best 1.0000；退出码；恰 3 工具。实现者 mutation 日志 m1/m2 红+还原绿与 tmp/ 日志吻合；我的 F-2/F-3 探针亦证明关键断言真实存在）。 |

卫生规则：测试产物不活过测试（board fixture teardown shutdown+server_close、tmp_path）✓；无循环内声明测试 ✓。

## 4. 契约安全三问逐端点核对

| 端点/工具 | ①谁有权调 | ②最坏泄露 | ③滥用路径 | 实现落地核对 |
|---|---|---|---|---|
| `GET /` | 本机回环进程/浏览器（D-4 无 token） | 页面骨架，无数据 | 无写 | 单文件 HTML 内联 CSS/JS ✓ |
| `GET /healthz` | 同上 | 本地 root 路径明文 | 无写 | `{"ok":true,"root"}` ✓ |
| `GET /api/goals` | 同上 | goal 全行+台账计数+best+校准明文（契约已声明） | 无写 | 与 `status --json` 同源同形（等值测试钉）✓ |
| `GET /api/goals/{id}` | 同上 | goal 行+全量台账+校准+best | 无写 | 未知 404 ✓ |
| `GET /api/goals/{id}/ledger` | 同上 | 台账明文 | 无写 | 未知 404 ✓ |
| `GET /api/goals/{id}/calibration` | 同上 | 校准行明文 | 无写 | `{"goal_id","rows","summary"}` ✓ |
| `GET /api/approvals[?all=1]` | 同上 | 审批 preview 明文 | 无写 | 默认仅 pending ✓ |
| `GET /api/reports/{id}[/{variant}]` | 同上 | 对比报告明文 | 无写 | 404 语义 ✓；字段偏差见 F-5；损坏静默跳过见 F-6 |
| POST/PUT/DELETE/PATCH | — | — | 写路径 | 一律 405 + "board is read-only" ✓（HEAD 等未定义方法走 501 默认，无写面） |
| MCP `should_run` | 同宿主进程 | 门决策+goal 状态明文 | 无写（只读门逻辑单源 goals.should_run） | 未知 goal→isError ✓；逻辑单源经 ReadOnlyGate ✓ |
| MCP `goal_status` | 同上 | goal 行+iterations+best+校准 | 无写 | ✓；非 ASCII 数据下触发 F-1 |
| MCP `ledger_tail` | 同上 | 台账尾行 | 无写 | 默认 10/上限 100 ✓；n≤0 绕过上界见 F-2 |
| MCP 方法面 | 同上 | 错误文本 | 无写 | initialize 回显/notifications 静默/ping/-32601/-32602/-32000 fail-fast 均落地且有测试；-32603 承诺「进程不退出」被 F-1 打破且无测试（F-4） |

方法面与错误码逐条与 api_contract.md §1.1/§2 对拍完毕；除 F-1/F-2/F-5 三处外全部一致。

## 5. AC 对照补记

- AC-M3-1：静态腿+运行时 mtime 腿均在，但静态腿有 F-3 门洞（属性式写打开逃逸）。
- AC-M3-2 / AC-M3-4：机器腿（结构断言+协议级 stdio 冒烟）已证实；「宿主内冒烟记录」人腿在两份 integrations README 中明示由人补做并归档——**该人腿在 diff 内不可见，待人执行**（非代码缺陷，姿态已披露）。
- AC-M3-3：恰 3 只读工具，单测+真 stdio 双钉 ✓。
- AC-M3-5：台账 append-only、crash/unscored 记录不计分、≥5 复算（computable bar）均落地；手算 oracle 独立复算一致 ✓。
- D-15：termination 运行期接线落地（CLI 旗标 > 模板声明 > 规格 5.4 默认），goal_new 预算种子与 run 三参数种子各有测试钉（含显式覆盖与坏模板回退两形态）✓。
- D-16：F-16（compare --last）已收编并有 pinned-equivalence 测试；F-15（init 四问引导）未收编——D-16 允许逐项判定，合规。
- D-11：pause_reason 逐字渲染 + projection docstring 披露不可达边 ✓。
- D-4：7737/回环/无 token 全钉 ✓。

## 6. 收尾两行

已验证：聚焦套件 5 文件全量跑（37 passed，134s，离线，端口 0）；ledger_tail n 边界、best_from_ledger 方向、AST 门洞（合成探针）、MCP stdio 编码（emoji 与纯中文两轮端到端 subprocess 复现）、管道默认编码探针（gbk）均亲手执行复现；Protocol 签名/调用方、双 _metric_direction、端口守卫路径、契约逐字段为走读核对；实现者 mutation 红绿日志（tmp/mutation-m3-r4-*.log）旁证关键断言敏感。
未验证：AC-M3-2/AC-M3-4 的宿主会话人腿（装真插件/接真 Codex 的冒烟记录，diff 内不可见）；7737 端口真机冒烟（m3_smoke.py，按评审纪律未运行以免占用授权端口）；除 5 个聚焦文件外的其余既有测试文件未跑。
