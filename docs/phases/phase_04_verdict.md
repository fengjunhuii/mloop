所有验证完成。汇总结论：AC-1/3/5 本人实跑全绿(门禁 371+冒烟 17/17+24/24+文件复算 0.75 一致);AC-2/4 宿主会话腿(装插件后 /mloop、Codex 会话内工具调用)无任何冒烟记录存在，执行者自评亦标 ⏳ 留人——证据不足以判，按规则 BLOCKED→结论 FAIL。

# 第 4 行 机器验收初审(run autopilot-20270101-194238,第 1 次)

结论: FAIL

AC 总数: 5

## 逐条验收

表中 AC-1..AC-5 对应规格 AC-M3-1..5;全部证据均为本人本轮实跑或本人打开核对。

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | tests/test_dashboard.py::test_ast_scan_finds_no_write_calls(写调用名单+写 SQL 字面量+禁 Store+唯一 connect=mode=ro+execute 全 SELECT)与 open 写形态参数化 4 例、test_all_get_endpoints_serve_and_leave_db_mtime_unchanged(mloop.db mtime 前后逐位相同)——均在本人实跑 gate(371 passed+ruff+mypy 全绿，exit 0)内；本人实跑 m3 冒烟 17/17(7737 九端点真打+验后端口释放)；黑盒留档 tmp/blackbox-m3-r4-probe.log(mtime+size 逐位不变)；源码走读 dashboard.py(仅回环 ("127.0.0.1",port) 硬绑定、GET-only、POST/PUT/DELETE/PATCH 排空后 405)+projection.py(open_ro mode=ro) | 静态+运行时双门成立；-wal/-shm 边车已披露(只及缓存文件不及 db 本体) |
| AC-2 | BLOCKED | 可自动化腿全绿：tests/test_integrations.py 5 例(plugin.json 与 .mcp.json 同源、commands/mloop.md+SKILL.md frontmatter 与三工具引用，本人 gate 实跑内)+本人实跑 m3 冒烟 MCP 真 stdio 握手三工具真数据；但规格验证方式「宿主内冒烟记录」(装插件后 /mloop 入口、skills 分发、三工具在真 Claude Code 会话可用)零留档存在——integrations/claude-code/README.md 明文该腿由人执行，验收包 #6①/#8① 亦列 unverified 留人 | 服务器侧(协议+数据)已证，宿主会话行为未证；装插件=改用户级宿主配置，验收者不可代做；证据不足不许猜 → BLOCKED |
| AC-3 | PASS | 本人实跑 m3 冒烟真 stdio 子进程断言「tools/list is exactly 3 read-only tools :: goal_status,ledger_tail,should_run」+三工具 tools/call 真数据+未知工具 isError 文本点名恰 3;src/mloop/mcp.py SUPPORTED_TOOLS 恰 3 条目(should_run/goal_status/ledger_tail)走读；tests/test_mcp.py 协议级断言在本人 gate 实跑内 | 无任何写工具；ledger_tail n 钳制行为冒烟内亦验 |
| AC-4 | BLOCKED | 可自动化腿全绿：tests/test_integrations.py::test_codex_snippet_declares_the_same_server(config-snippet.toml 与插件 manifest 同一 server 命令行 python -I -m mloop.mcp,本人 gate 实跑内)；但规格验证方式「goal_status 查询与 should_run 决策在 Codex 会话内可用——冒烟记录」零留档存在——integrations/codex/README.md 明文该腿由人执行(需并入 ~/.codex/config.toml 用户配置+真 Codex 会话)，验收包 #6①/#8① 亦列 unverified 留人 | 与 AC-3 同一进程面已证，Codex 会话内行为未证 → BLOCKED |
| AC-5 | PASS | 本人实跑 m3 冒烟：run 结束 payload calibration 字段={iterations_recorded:8, scoreable:8, hits:6, rate:0.75, computable:true};本人对夹具 calibration.jsonl 独立逐行复算=8 行全 scoreable、hits=6/8→0.75、computable=True,与上报逐字段一致(本人手核 hit 映射 improve-keep=1/improve-revert=0/not_improve-keep=0 与规格映射一致)；tests/test_calibration.py oracle 手算单测(含 computable@5 边界与 crash/unscored 不计分)+test_m3_wiring.py ≥5 轮集成在本人 gate 实跑内；黑盒留档 tmp/blackbox-m3-r4-probe.log 0.75 双侧一致 | ≥5 轮可复算成立 |

## 范围漂移

- 提交面 dee23a8^..HEAD 共 5 提交：M3 主体(dee23a8)、证据链入库(2d5aa8a)、两次大纲回写(d0a8daa/c28ae9a,各仅改 ROADMAP)、r2 返工修复(c97745f,仅 dashboard.py +15 行+test_dashboard.py +21 行+文档/证据日志)——与声明改动面一致。
- 新命令 `mloop board` 为规格 F6.2 点名功能所必需(第 15 命令，docs/api_contract.md 契约登记);`compare --last`=D-16 明文授权收编；goal new/run 缺省值模板种子=D-15 收编且契约注记——均规格授权内，非漂移。
- pyproject.toml 零改动(dependencies=[] 保持)；新模块 import 面经本人扫描纯 stdlib+mloop 自身(AC-G-1 不破)；规格 §7 验收条目零改写(本区间仅行 3 收尾的 D-14..D-16 登记，用户批准入库)。
- tmp/ 证据日志随提交入库=行 1-3 既定证据惯例非杂物；无删除文件(diff-filter=D 空);F5.4 worktree 未实装(记债待人，无 AC 承载——正确不越界);F-15 init 四问再延(D-16 授权)。
- 未发现规格外功能、被改写验收条目、新增依赖或与红线冲突改动。

## 返工核对

- 不适用(返工依据=「无」，本次非返工后的初审)。

## 盲区

- AC-M3-2/4 宿主会话腿：装真插件+/mloop 入口、Codex 会话内工具调用，需真宿主环境与用户级配置，本环境不可验且无留档(验收包 #8① 留人)。
- 看板页面 JS 视觉行为无浏览器级断言(library 形态显式披露；端点面/payload 同源性已断言；是否升级浏览器门=验收包 #8④ 待人裁)。
- runner 侧冒烟失败留档 logs/s002-smoke.log 位于禁碰的执行过程目录内，本验收不可读——r2 返工根因改以 tmp/repro-r2-post-rst-split-before/after.log(0/50 全挂同签名 10053→50/50 绿)+mutation 三连(tmp/mutation-173546-postrace-*)+回归测试 test_post_405_survives_late_arriving_body 旁证成立(返工核对不适用，不影响判定)。
- CI 腿本轮未复跑(D-13 裁定 Windows 本地为验收基准；AC-M3-1..5 无 CI 依赖项；本地 gate 与 CI 同一入口 scripts/gate.py)。
- doc_drift exit 1=FastAPI 布局误配单项(library 形态，声明缓办先例同)；test_dashboard.py:105-107 源码文本存在性断言(评审纪律边缘命中，已声明列债)。

## 红线扫描

- 无(区间内无删除文件；夹具全在系统 %TEMP% 合成仓，树内 .mloop 文件均属 tmp/bb-verify-r1/ 行 2 合成验证夹具，非真实数据；密钥零命中——唯一 sk- 命中为笔记对 M1 存量离线哑值 tests/test_llm_config.py:42 的描述文字，该文件本行零改动；无 .env/__pycache__/coverage 混入；src/scripts/integrations/tests 无密钥形态文件名；本人验收会话收尾 git status tracked 改动=0)。

## 返工清单

- AC-M3-2 宿主会话腿未闭合：现象=规格验证方式「宿主内冒烟记录」零留档(装插件后 /mloop 入口+skills 分发+三只读工具在真 Claude Code 会话内可用)，执行者自评亦标 ⏳ 留人；期望=真实 Claude Code 会话内按 integrations/claude-code/README.md 步骤安装插件、执行 /mloop 并调用三工具各一次，输出留档且与 `mloop status --json` 同源一致；最小修复建议=非代码返工——按验收包 #8① 由人/交互会话执行宿主腿并归档记录(可自动化腿已全绿，代码侧无缺陷指征)。
- AC-M3-4 Codex 会话腿未闭合：现象=「goal_status 查询与 should_run 决策在 Codex 会话内可用——冒烟记录」零留档；期望=按 integrations/codex/README.md 将 config-snippet.toml 并入 ~/.codex/config.toml 后在仓库根起真 Codex 会话，调用 goal_status 与 should_run 各一次留档；最小修复建议=非代码返工——同上由人执行(改用户级宿主配置超无人值守与验收授权，不可由执行者自动闭合)。
