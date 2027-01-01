# MLoop × Codex CLI 接入（F6.3，M3）

## 接入

1. 目标 Python 环境 `pip install -e <本仓路径>`；
2. 把 [`config-snippet.toml`](config-snippet.toml) 的 `[mcp_servers.mloop]` 一节并入
   `~/.codex/config.toml`（用户配置文件，由人操作；本仓不代写用户环境）；
3. 在含 `.mloop/` 的目录启动 Codex 会话——MCP server 只查启动 cwd 的 `.mloop/`（不向上递归，与 find_mloop_dir 实现一致）。

## 验收对照（AC-M3-4）

- `goal_status` 查询与 `should_run` 决策在 Codex 会话内可用——**冒烟记录**：在接入后的
  Codex 会话里让 agent 调用两工具各一次（goal_status 返回 goal 行；should_run 返回
  确定性门决策），留档会话输出。
- 协议级腿本仓自带：`python -I scripts/m3_smoke.py`（stdio 握手 + tools/list 恰 3 工具
  + tools/call 三工具真数据）——宿主工具无关，Codex/Claude Code 共用同一 server。
- 宿主会话腿需改用户 Codex 配置并起真实会话（超无人值守授权）→ 由人/交互会话补做并归档。

## 纪律

MCP 三工具只读；一切写经 `mloop` CLI。Codex 侧无写工具（AC-M3-3 恰 3 工具断言覆盖）。

## 环境注（2027-01-01 宿主腿实测）

同 Claude Code 腿：`config-snippet.toml` 的 `command` 建议改为已安装环境的 `mloop-mcp`（或其绝对路径）——`python -I -m mloop.mcp` 形态在用户区安装（pip 默认 --user）+ `-I` 隔离模式下连不上（实测复现）。本机实测并入 `~/.codex/config.toml` 后 mloop 服务器成功接入（未出现在 MCP 初始化失败列表）。
