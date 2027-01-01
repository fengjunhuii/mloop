# MLoop API 契约（CLI / 看板投影 / MCP 工具）

状态:已确认实现口径 · 日期:2027-01-01（M3 TASK-1 新建；M2 收口预告的契约文件评估在此承接）
事实源:docs/specs/mloop.md §5.2/§5.3（CLI 14 命令与实体字段，唯一依据）+ §3.1 F6.2/F6.3（M3 投影面）+ PRD §6.3 端点清单（叙事参考，冲突以规格为准）
范围:本文登记 **M3 新增的用户面契约**（`mloop board` 命令、看板只读投影端点、MCP 三只读工具）与既有 CLI 面的指针。14 命令的逐条契约以规格 §5.3 表为准，不在本文复制。

## 0. 全局约定

- 退出码:0=成功 / 1=有发现或警告 / 2=用法或环境错误（全部 CLI 命令）；
- `--json` 全覆盖:同一 payload 两种渲染（AC-G-2）；
- 运行时零第三方依赖:本文全部端点/工具由 stdlib（http.server/sqlite3/json）承载（AC-M0-4/AC-G-1）；
- 写路径纪律（A5）:看板与 MCP 全部只读；写仅经 CLI 与审批门。

## 1. `mloop board` — 本地看板（F6.2，M3）

```
mloop board [--port N]
```

| 项 | 契约 |
|---|---|
| 绑定 | 仅回环 127.0.0.1（硬编码，拒绝 0.0.0.0）；默认端口 7737（D-4） |
| 认证 | 无 token（仅回环，D-4） |
| 写路径 | **零**：服务代码无任何写库/写文件调用（AC-M3-1 ast 门）；数据经只读 SQLite（`file:...?mode=ro`）与 ledger/reports 文件读取 |
| 阻塞行为 | 前台运行直到 Ctrl+C；启动即打印监听地址（`--json` 时先打 startup payload JSON 再进入服务循环） |
| 环境错误 | 无 `.mloop/` → exit 2（UsageError）；端口被占/不可用 → **先绑定后输出**：UsageError 转译 OSError → exit 2 带原因（不做 SO_REUSEADDR 静默双绑，第二个实例必须显式失败） |
| startup payload | `{"root": <mloop_dir 路径>, "url": "http://127.0.0.1:<port>/", "port": <int>}` |

### 1.1 投影端点（全 GET；404=资源不存在，400=路径参数非法）

| 端点 | 返回 | 数据源 |
|---|---|---|
| `GET /` | 单文件 HTML（内联 CSS/JS，vanilla fetch 渲染 Goals/台账曲线/审批队列/校准四个视图） | — |
| `GET /healthz` | `{"ok": true, "root": ...}` | 存在性检查 |
| `GET /api/goals` | `{"root":..., "goals":[goal 行 + ledger_rows 计数 + best（best_pointer/分数快照）+ calibration（hit-rate 摘要）]}`（与 `mloop status --json` 同源同形，两侧同 enrichment） | mloop.db(ro) + ledgers/*.jsonl + calibration.jsonl |
| `GET /api/goals/{goal_id}` | goal 行 + `ledger`（全量行）+ `calibration`（hit-rate 摘要，见 §3）+ `best`（best_pointer 快照） | db(ro) + ledger + calibration.jsonl |
| `GET /api/goals/{goal_id}/ledger` | `{"goal_id":..., "rows":[台账全量行]}` | ledgers/<id>/ledger.jsonl |
| `GET /api/goals/{goal_id}/calibration` | `{"goal_id":..., "rows":[校准行], "summary":{...}}` | ledgers/<id>/calibration.jsonl |
| `GET /api/approvals`（`?all=1` 含已裁决） | `{"approvals":[行]}`（默认仅 pending） | mloop.db(ro) |
| `GET /api/reports/{goal_id}` | `{"goal_id":..., "reports":[{file, payload}]}`（对比报告存档列表；损坏文件照列并标 `{"unreadable": true}`） | reports/<goal_id>/*.json |
| `GET /api/reports/{goal_id}/{variant}` | 该 variant 最近**可读**的一份报告 `{file, payload}`（404=无报告）；若有损坏文件被跳过，附 `unreadable_skipped:[文件名]` 披露（评审 F-6） | 同上 |

安全三问（投影面）：①谁有权调用=仅本机回环进程/浏览器（无认证是 D-4 已确认口径）；②最坏泄露=本地仓库的 goal/台账/审批/报告明文（不上网、不监听外卡）；③滥用路径=无写路径 → 攻击面收敛为读（AC-M3-1 双门为证）。

## 2. MCP server — `mloop-mcp`（F6.3，M3；console-script 入口，`pip install -e .` 后 PATH 可解析；兼容形态 `python -I -m mloop.mcp` 需系统级安装，见 integrations README 环境注）

| 项 | 契约 |
|---|---|
| 传输 | stdio，换行分隔 **UTF-8** JSON-RPC 2.0（MCP stdio 传输；消息内禁换行；server 强制两端 UTF-8，Windows 管道默认 locale 编码不依赖，评审 F-1） |
| 方法 | `initialize`（protocolVersion 在支持集 {`2024-11-05`, `2025-06-18`} 内原样回显，集外/缺省/非字符串 → 回服务器最新支持版 `2025-06-18`（AC-M4-14，不逐字回显垃圾值）；capabilities=`{"tools":{}}`；serverInfo=`{"name":"mloop","version":<包版本>}`）、`notifications/initialized`（通知，无响应）、`tools/list`、`tools/call`、`ping`；未知方法 → `-32601`；`id` 非 string/number/null → `-32600`（响应 id=null，AC-M4-14）；`params` 非 object（合法 JSON、非法 JSON-RPC 形态）→ `-32602`（id 回显）；服务端未预期异常 → `-32603`（id 回显，进程不退出） |
| `.mloop/` 寻址 | 只查 server 进程启动 cwd 的 `.mloop/`（不向上递归，与 CLI `find_mloop_dir` 实现一致——宿主须在含 `.mloop/` 的目录启动）；**找不到 → 启动即打 `-32000` 错误并退出（fail-fast，偏安全侧）**，后续请求无响应——宿主按启动失败处理 |
| 工具结果形态 | `{"content":[{"type":"text","text":<JSON 字符串>}], "isError": bool}`；工具级错误（未知 goal/非法参数/**存储不可读**）→ `isError:true` + 原因文本，不断连接 |
| 工具数 | **恰好 3 个只读工具**（AC-M3-3 列表断言；无任何写工具） |

### 2.1 工具契约

| 工具 | 入参 | 返回（text JSON） | 读路径 |
|---|---|---|---|
| `should_run` | `goal_id` (string, 必填) | `{"goal_id", "should_run", "reason", "status", "budget_state", "eval_id"}`——确定性门决策（F2.3 零 LLM；逻辑单源=goals.should_run，经 ReadOnlyGate 适配） | db(ro) |
| `goal_status` | `goal_id` (string, 必填) | goal 行 + `iterations`（台账行数）+ `best`（keep 行 best_pointer/分数快照）+ `calibration` 摘要 | db(ro) + ledger + calibration.jsonl |
| `ledger_tail` | `goal_id` (string, 必填)；`n` (integer, 可选, 默认 10；钳制 [0,100]——n≤0 → 空集，评审 F-2) | `{"goal_id", "n", "rows":[最后 n 行]}` | ledger.jsonl |

错误：未知 goal_id / 非法参数 → `isError:true` + 原因文本（工具级错误，不断连接）。

## 3. 校准台账（F4.4，AC-M3-5）

- 文件:`.mloop/ledgers/<goal_id>/calibration.jsonl`，append-only，一行一迭代；
- 行:`{"iter": int, "predicted": "improve"|"not_improve", "realized": "keep"|"revert"|"crash"|"unscored", "hit": 1|0|null, "signal_value": str, "prev_best": str|null, "ts": int}`;
- 预测源:确定性评审器（工作轮有文件改动 → improve，否则 not_improve；机制级移植 als「predicted-vs-realized」，可插拔）；
- 计分:realized ∈ {keep, revert} 才 scoreable；hit = (predicted==realized 映射)；crash/unscored 记录但不计分；
- hit-rate:`hits/scoreable`，`mloop run` 结束 payload 的 `calibration` 字段、看板与 `goal_status` 同源输出。

## 4. 演进单元闭包（本行范围基准）

契约（本文）+ 前端消费（dashboard 页面 + 两宿主产物 integrations/**）+ 能力面（cli/projection/dashboard/mcp/calibration 五模块）——同一提交序列更新；不涉及 AI 层（闭包=契约+投影面两单元）。
