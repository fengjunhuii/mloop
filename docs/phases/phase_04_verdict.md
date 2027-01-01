# 第 4 行 机器验收初审(run autopilot-20270101-211621,第 1 次)

结论： PASS

AC 总数： 5

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | 本会话亲跑 `python scripts/gate.py`=371 passed+ruff 全绿+mypy 39 文件 clean,内含 tests/test_dashboard.py::test_ast_scan_finds_no_write_calls、test_all_get_endpoints_serve_and_leave_db_mtime_unchanged、test_post_405_survives_late_arriving_body;另亲跑 `python -I scripts/m3_smoke.py`=17/17(7737 真板 9 端点 200+端口释放)；我自建独立探针(仓外临时副本起真板):9 个 GET 全 200+未知 goal 404+非法 id 400+带体 POST 405,mloop.db sha256 与 mtime+size 前后逐位不变；留档旁证 tmp/blackbox-m3-r4-probe.log、tmp/gate-173546-r2-run1/2.log(371×2) | AC-M3-1;-shm 边车文件变动为 dashboard.py docstring 披露的 mode=ro 已知行为，db 本体字节级不写，判据(mloop.db mtime 不变)成立 |
| AC-2 | PASS | tmp/m3-host-leg/run-summary.md+m3-claude-host-smoke-r7.json+r7-result-utf8.txt:插件真安装(validate→marketplace add→plugin install user scope)+真会话冷加载三只读工具各一次返回真实 JSON,/mloop 命令+mloop-loop skill 双可见;integrations/claude-code/ 8 文件在库(tests/test_integrations.py 5 例在 gate 371 内)；我用 stdio 真握手对同一 workspace 独立复现三工具返回，与转录 JSON 逐字节一致 | AC-M3-2;宿主腿由交互会话在用户全自动委托下执行(大纲行 4 人解除记录)；转录内 permission_denials 显示宿主被拒 bash 直查 db 后改走 MCP 工具——真实性旁证；本环境不可重装插件复跑，判据=留档+协议级独立复现一致 |
| AC-3 | PASS | tests/test_mcp.py::test_tool_list_is_exactly_three_readonly(gate 371 内)+冒烟 17/17 内 tools/list 恰 3 断言+tmp/blackbox-m3-r4-probe.log;我的独立探针:`python -m mloop.mcp` 真 stdio tools/list 恰 [should_run, goal_status, ledger_tail] 共 3 个，全部带 inputSchema+description,无任何写工具 | AC-M3-3 |
| AC-4 | PASS | tmp/m3-host-leg/m3-codex-host-smoke-r7.out/.err:`codex exec` 真 session id(01a2d163-…,model gpt-6.3-astra),mloop MCP 服务器不在初始化失败列表(失败仅用户原有 3 个)，goal_status/should_run 两工具 started/completed,真实 JSON 归档；integrations/codex/config-snippet.toml 在库(test_integrations.py::test_codex_snippet_declares_the_same_server 在 gate 内)；我的独立 stdio 复现与该 JSON 逐字段一致(与 Claude 腿构成三源一致) | AC-M3-4;config 并入 ~/.codex(留备份)与 stdin 管道修复均由交互会话执行并归档于 run-summary |
| AC-5 | PASS | tests/test_calibration.py 7 例(含 test_ac_m3_5_five_iteration_run_hit_rate_computable、test_summary_oracle_and_computable_bar、test_crash_iteration_recorded_but_never_scores)+tests/test_m3_wiring.py run payload calibration 手算断言(均在 gate 371 内)；我的独立文件复算:对亲跑冒烟工作区的 calibration.jsonl 逐行解析，8 行全 scoreable、hits=6、rate=0.75、computable=True,与 `mloop run` 上报及 goal_status 输出逐字段一致；tmp/blackbox-m3-r4-probe.log 同读数 0.75 | AC-M3-5;计分口径按实现语义独立复算(realized∈{keep,revert} 才 scoreable),非复述输出 |

## 范围漂移

- 无实质漂移。逐项核查 3aad60d..HEAD(45c4d1d,共 24 提交)：代码面=src 六模块(calibration/cli/dashboard/goals/mcp/projection)+integrations 8 文件+scripts(gate_evidence/m3_smoke)+pyproject 仅 +1 行(mloop-mcp console script,**零新依赖**)+tests 五新文件——全部落在规格 F6.2/F6.3/F4.4 与 D-15/D-16 授权承接项(模板种子三层优先级/compare --last/run payload calibration 字段)内，任务包逐项判定收编。
- docs/specs/mloop.md 窗口内实质变化仅 +7/-3 行(536 行原始 diff 系 CRLF 噪声，`--ignore-cr-at-eol` 复核)：§5.1 补 audit.jsonl(D-7)、D-8 括注据实修正、§8.2 新增 D-14..D-16、§5.3 标题口径(D-14 同批)、§1 现状锚点状态行——均为行 3 门 2 用户追认登记，**§7 验收条目零改写**。
- 其余:profile.json run_smoke/lint 命令更新(收口声明)、.gitignore 补 .venv-mcp/、tmp/ 证据归档为行 1-3 既定惯例。无新增功能越界、无红线冲突改动。

## 返工核对

- 不适用(返工依据=无)。附注：本轮为宿主腿人执行闭合后的初审；AC-2/AC-4 闭合过程见大纲行 4 人解除记录与 tmp/m3-host-leg/run-summary.md,其真实性由本会话独立 stdio 复现(逐字节一致)补强。

## 盲区

- 看板页面 JS 视觉行为无浏览器级断言(library 形态显式披露；端点+payload+同源性已由 gate/冒烟覆盖；是否补浏览器门=验收包 #8④ 待人裁)。
- 宿主腿的「真宿主会话」本身本环境不可重演(装插件/并 config 均动用户级配置)：依赖转录留档+内部真实性佐证(Claude permission_denials、Codex session id 与初始化失败列表)+我的协议级独立复现一致。
- run-summary 引用的 CLI 交叉核对文件名 goal-list-cli-crosscheck.json 与实际归档名 goal-list.json 不一致，且后者内容为第一腿(ws,host-leg-probe)非 r7 的 ws2 goal——三源一致实质已由本会话独立复现补证，属文档瑕疵非证据缺失。
- 大纲行 4 SHA 列(c97745f)落后当前 HEAD(45c4d1d),其间含产品修复 46c00f6(mloop-mcp 入口/测试钉)；树级证据已由本会话按 HEAD 亲验(gate 371×1+冒烟 17/17+24/24+独立探针)补齐。
- 已声明缓办/记债项(非本行 AC):doc_drift exit 1(FastAPI 布局误配单项)、test_dashboard 源码文本断言债、cli.py 体量观察、F5.4 worktree 记债(#8⑤)、F-15 再延(D-16)。

## 红线扫描

- 无。密钥：src/tests/scripts/integrations/docs diff 与 tmp/m3-host-leg 全部转录 grep 零命中(唯一 sk- 命中=M1 存量测试哑值，文档已裁误报)；无真实数据目录被碰(探针均在仓外临时副本，git status 全程 clean);fixtures 为合成(host-leg-probe 工作区由 mloop init/goal new 生成)；无文件删除(diff-filter=D 空)；无 .gitignore 外杂物(.pyc/__pycache__/.venv 等零命中；tmp/ 归档为既定证据惯例)；ps1 留档脚本内容良性(仓内 pip install 与 Defender 排除，均有人授权记录)。
