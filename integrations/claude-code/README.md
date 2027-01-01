# MLoop Claude Code 插件（F6.3，M3）

`/mloop` 命令 + `mloop-loop` skill + MCP 三只读工具（`should_run` / `goal_status` / `ledger_tail`）。

## 安装

1. 先在目标 Python 环境装好 mloop 本体：`pip install -e <本仓路径>`（MCP server 以 `mloop-mcp` 启动——装完即出现在 PATH 的包装器，解释器自带正确环境；plugin.json 即此形态）；
2. 在 Claude Code 中注册插件目录（插件市场可用后可直接指向本目录）：
   ```
   claude plugin add <本仓路径>/integrations/claude-code
   ```
   或手工把本目录登记进 `~/.claude/plugins`（版本差异以 Claude Code 文档为准）；
3. 重启 Claude Code 会话后：
   - `/mloop` 入口出现（commands/mloop.md）；
   - skill 面板出现 `mloop-loop`（skills/mloop-loop/SKILL.md）；
   - MCP server `mloop` 连接成功（mcpServers 声明在本插件 plugin.json 与 .mcp.json 双处一致）。

## 验收对照（AC-M3-2）

- 插件安装后 `/mloop` 入口、skills 分发、三只读工具可用——**宿主内冒烟记录**（在已安装插件的 Claude Code 会话里执行 `/mloop` 并调用三工具各一次留档）。
- 本仓自带协议级冒烟：`python -I scripts/m3_smoke.py`（stdio 握手 + tools/list 恰 3 工具 + tools/call 真数据）。
- 宿主会话腿需真实宿主环境（装插件=改用户环境，超无人值守授权）→ 由人/交互会话补做并归档。

## 写路径纪律

三工具与看板全部只读；一切写经 CLI（`mloop ...`）。MCP server 只查启动 cwd 的 `.mloop/`（不向上递归，与 find_mloop_dir 实现一致）——**在含 `.mloop/` 的目录启动宿主**。

## 环境注（2027-01-01 宿主腿实测）

MCP server 有两种启动形态：
- **`mloop-mcp`**（推荐）：`pip install -e .` 后 PATH 上出现的包装器 exe，解释器自带正确环境，免疫 `-I` 隔离模式不加载用户级 site-packages 的坑（用户区安装时 `python -I -m mloop.mcp` 会 ModuleNotFoundError）。plugin.json 实装即此形态（本仓 D-1 单机环境为绝对路径；其他机器改为各自环境的 `mloop-mcp` 或其绝对路径）。
- **`python -I -m mloop.mcp`**（原文档形态）：仅当 mloop 装进该 python 的**系统级** site-packages 时可用。
