# 看板浏览器验证清单（AC-M5-3 真机腿；ego-browser 照单执行）

> 归属：AC-M5-3 的 ego-browser 真机腿由**交互会话**执行（ROADMAP 行 6 备注既定分工；
> 无人值守执行者产出本清单 + pytest 层结构断言，见 tests/test_dashboard.py「AC-M5-3 (TASK-3)」节）。
> 执行时机：任一已有 goal 数据的工作区（`mloop init --yes` + eval/goal 造数，或用 tests/helpers_m3.py
> build_workspace 同构形态）；看板启动命令 `python -m mloop.cli board`（D-4：默认 7737、仅回环、只读）。
> 完成后：本文件追加「执行记录」节（日期/逐步读数/console 结论/截图路径），并在验收包 #8 登记裁定件。

## 前置

| # | 动作 | 预期 |
|---|------|------|
| P1 | 选定含 ≥1 goal + ledger 行 + ≥5 scoreable calibration 行的工作区 | `mloop goal list --json` 有数据 |
| P2 | 起看板（控制台，非 --reload 形态；本服务无 reload 概念，直接前台跑） | stdout 打印 `mloop board: http://127.0.0.1:7737/ (read-only, loopback)` |
| P3 | ego-browser 打开 http://127.0.0.1:7737/ | 页面渲染，无 ERR_CONNECTION_REFUSED |

## 步序（每步：操作 → 预期读数 → console 检查 → 截图位）

| # | 操作 | 预期读数（可见断言） | console 必须无 | 截图归档位 |
|---|------|---------------------|----------------|-----------|
| 1 | 打开 `/` | `<h1>MLoop Board` + badge `read-only · loopback`；三节标题 Goals / Ledger / Approval queue (pending)；lang="zh" | 无 error/warning | tmp/m5-browser-r1/01-home.png |
| 2 | 读 Goals 表 | ≥1 行；列头 title/status/budget/eval/ledger/best/hit-rate/pause_reason 八列齐；status 为 badge 形态 | 无 fetch 4xx/5xx | tmp/m5-browser-r1/02-goals.png |
| 3 | 点击 Goals 某行 | 行高亮（tr.sel 蓝底）；Ledger 节从占位文案变为表格（iter/signal/decision/best_ptr 列）；≥5 个 keep 分数时出现 SVG 折线（polyline），否则显示 `no curve` 空态文案 | 无 JS 异常 | tmp/m5-browser-r1/03-ledger.png |
| 4 | 读 Approval queue | pending 队列行数与 `mloop approve list` 一致；无 pending 时显示 `queue empty` 空态 | 无 | tmp/m5-browser-r1/04-approvals.png |
| 5 | 打开 `/healthz`（新页） | JSON：`{"ok": true, ...}`；HTTP 200 | — | tmp/m5-browser-r1/05-healthz.png |
| 6 | 打开 `/api/goals`（新页） | JSON：`goals` 数组与第 2 步行数一致；字段含 goal_id/status/budget_state/best/calibration | — | tmp/m5-browser-r1/06-api-goals.png |
| 7 | console 总检查 | — | **全程 console 无 error**（AC-M5-3 的 console 无错误断言；React/Vue 警告类亦不计——本页零框架） | console 截图 tmp/m5-browser-r1/07-console.png |
| 8 | 刷新后状态 | 第 3 步选中态会复位（前端无持久化——预期行为，非缺陷）；数据行仍在（数据源为 GET 端点，刷新即重取） | 无 | tmp/m5-browser-r1/08-refresh.png |

## 结构断言对照（pytest 层已绿项，真机复核口径）

- `<html lang="zh">`、`#goals`/`#ledger-view`/`#approvals` 三容器；
- 恰 1 个内联 `<script>`、0 外链 script src、0 外链 css href、1 个内联 `<style>`；
- 恰 2 个 `<table>`（goals/approvals）；
- fetch 面恰 3 处 jget（`/api/goals`、`/api/goals/<id>/ledger`、`/api/approvals`），fetch() 仅存在于 jget 定义内——真机上 Network 面不应出现清单外请求；
- 以上静态面由 tests/test_dashboard.py::test_page_html_module_source_meets_structure_contract 与
  test_board_serves_page_meeting_structure_contract 机守，真机腿验证的是**运行时渲染与交互**（静态断言绿 ≠ JS 无运行时错）。

## 边界与纪律

- 看板零写路径（AC-M3-1）：本清单任何操作不应改变 mloop.db；可顺手复核 `GET 前 mtime == GET 后 mtime`；
- 端口冲突：7737 被占则换 `--port`（读数记入执行记录），绑定面恒回环；
- 真机腿不可自动化执行（无人值守轮不跑浏览器），执行记录缺失时 AC-M5-3 在验收包按「结构断言已绿；真机腿留交互会话」如实登记。

## 执行记录（r1；2027-01-02，交互会话 ego-browser 真机执行）

- **环境**：工作区 `tmp/m5-browser-leg/ws`（build_ws.py 造数：init→eval demo-fix 冻结→goal `01a2d4ce-7672-7d82-a992-456e2fe68997`，9 iter 校准）；看板 `python -m mloop.cli board`（默认 7737，healthz 预检 `{"ok": true}`）；浏览器 ego lite 0.6.6.28（ego-browser nodejs v2.3.1，任务空间 `m5 board probe`）。
- **逐步读数**（scripts：tmp/m5-browser-leg/round2.mjs 全八步 + round3.mjs 网络面/console 明细补查；r1 首轮步 2 选择器笔误 `#goals table`→实为 `<table id="goals">`，round2 修正后全过）：

| # | 读数 | 判定 |
|---|------|------|
| 1 | h1=`MLoop Board read-only · loopback`；badge=true；lang=`zh`；三节 Goals/Ledger/Approval queue (pending) 齐 | 过 |
| 2 | 列头恰 8：title/status/budget/eval/ledger/best/hit-rate/pause_reason；1 行（m3 board fixture，status=`running` badge 形态）；无 fetch 4xx/5xx | 过 |
| 3 | 行点击后 tr.sel 高亮；Ledger 表 iter/signal/decision/best_ptr 4 列 9 行；SVG polyline 恰 1（9 scoreable ≥ 阈值）；无 `no curve` 空态 | 过 |
| 4 | `queue empty` 空态；与 `mloop approve list`（0 item(s)）一致 | 过 |
| 5 | `/healthz` → `{"ok": true, "root": "...ws\\.mloop"}`，HTTP 200 | 过 |
| 6 | `/api/goals` goals 数组 1 行==步 2 行数；字段含 goal_id/status/budget_state/best/calibration（全 18 字段见 readings.json） | 过 |
| 7 | console 全程无 error：页内收集器（console.error/warn/onerror/unhandledrejection）零条目 + CDP Runtime/Network 事件明细零 error 级、零 JS 异常（r3 全量落 network-console-r3.json）；ego lite 无 DevTools 面板，07-console.png 为标注后的读数快照（非 DevTools 截图，如实注记） | 过 |
| 8 | 刷新后 .sel 复位（预期，无持久化）；数据行仍在（1 行） | 过 |

- **网络面**（r3 CDP Network.requestWillBeSent 全量）：恰 `/`（文档）+ `/api/goals` + `/api/approvals` 三请求，无清单外请求；步 3 交互期另 hitting `/api/goals/<id>/ledger`（白名单第三端点）。fetch 面与 pytest 结构断言一致。
- **零写路径复核**：GET 前 mtime==GET 后 mtime==1798866636（`ws/.mloop/mloop.db`）；`approve list` 0 条不变。
- **截图归档**：tmp/m5-browser-r1/01..08.png（8 张齐全，13:13 落盘）+ readings.json + network-console-r3.json；03/07 已人工目检（选中态高亮、折线、ledger 表、queue empty 可见）。
- **收尾**：验证服已杀（TaskStop），端口 7737 已释放（curl exit 7 连接拒绝）；浏览器任务空间 finish({keep:[]}) 关闭。
- **结论**：AC-M5-3 真机腿八步全过，console 无错误断言成立；与 pytest 层结构断言（test_dashboard.py）合并构成 AC-M5-3 完整验收。
