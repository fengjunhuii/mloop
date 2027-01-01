# M3 宿主会话腿证据（AC-M3-2 / AC-M3-4）— 2027-01-01，交互会话执行（用户全自动委托）

## AC-M3-2 Claude Code 腿：**PASS**

- 插件安装：`claude plugin validate` 通过 → `marketplace add`(mloop-local) → `plugin install mloop@mloop-local`（user scope，安装副本 ~/.claude/plugins/cache/mloop-local/mloop/0.0.1/）。
- 真宿主会话冒烟（无头 `claude -p`，cwd=带 .mloop 的工作区 ws2，新会话冷加载）：**三只读 MCP 工具各调用一次并返回真实 JSON**（r7 转录 m3-claude-host-smoke-r7.json / r7-result-utf8.txt）：
  - should_run → `{"should_run": false, "reason": "goal has no eval bound...（保持硬门）", "status": "draft", "budget_state": "ok"}`（确定性门正确判定 draft+无 eval 不可跑）
  - goal_status → 完整 goal 行（draft/8轮/200k tokens/lease null/kill_flag 0/calibration 计数）
  - ledger_tail → `{"n": 2, "rows": []}`（draft 0 迭代空账本，语义正确）
  - 会话额外自证：空 goal_id 被 schema 校验拒绝后自行从 mloop.db 找到真实 id 重试成功（真实性旁证）
- `/mloop:mloop` 命令 + `mloop:mloop-loop` skill 双可见（会话自报 + plugin details 结构面）。
- 同源一致：goal_status 各字段与 CLI `mloop --json goal list`（goal-list-cli-crosscheck.json）逐字段一致。

## AC-M3-4 Codex 腿：接入 PASS，会话腿待配额窗口复跑

- `config-snippet.toml` 并入 `~/.codex/config.toml`（备份 config.toml.bak-20270101-mloop-hostleg）。
- `codex exec` 会话启动成功（session id 01a2d134…，model gpt-6.3-astra，workdir ws2）；**mloop MCP 服务器不在初始化失败列表**（失败者仅用户原有 web-reader/zread/web-search-prime 三者——与宿主无关的存量问题）→ 接入层 PASS。
- 工具调用腿被 ChatGPT 套餐配额挡住（"usage limit… try again at 9:12 PM"）→ 21:12 后复跑归档。

## 过程中的产品修复（提交同批）

- `mloop-mcp` console-script 入口（pyproject + mcp.py main()）：根治 `python -I -m` 在用户区安装下 ModuleNotFoundError 的部署坑（实测复现→修复→真会话验证）。
- plugin.json/.mcp.json/config-snippet.toml 命令改 `mloop-mcp` 可移植形态 + 测试钉同步（test_integrations 2 处）。
- `.claude-plugin/marketplace.json`（本地 marketplace 清单，标准安装流可用）；两份 README 环境注。
- 门禁全绿（39 src files）；协议级冒烟 17/17（.venv-mcp python）。
