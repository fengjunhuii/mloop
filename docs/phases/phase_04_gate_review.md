# 门 2 记录：行 4 M3 看板+宿主（委托专家评审·收官行）

日期：2027-01-01 ｜ 行：#4（AC-M3-1..5）｜ 机器初审：PASS 第 1 次（run autopilot-20270101-211621，verdict=docs/phases/phase_04_verdict.md 正文 PASS 5/5；验证窗 15→30 分钟合同级修正后首轮即过）
委托依据（授权 --note 用户原话）：「委托专家评审连续推进」「每行初审后 push」「全自动执行后续任务」「你直接操作」
评审态：HEAD 0501faf（verdict 基准 45c4d1d + 收官文档批）。**本行追认后 M0-M3 四行全部闭环。**

## 1. 自验重跑读数（主会话，追认前）

| 检查 | 结果 | 读数 |
|---|---|---|
| gate（scripts/gate.py） | passed | pytest+ruff+mypy 全绿（39 src files），gate PASSED |
| 协议级冒烟 | passed | `python -I scripts/m3_smoke.py` 17/17 |
| 看板安全面抽查 | passed | 回环独占绑定（127.0.0.1，D-4）、405 前排空请求体（r2 返工点在位）、GET-only 强制 |
| 独立专家复跑 | passed | R-B：M3 五文件 50/50 + 冒烟 17/17 + 全量 gate 371 passed（1 例已知抖动族单发按台账协议聚焦复跑 4/4 绿收敛）；R-A：真 stdio 12 类畸形输入注入零崩溃 |

## 2. 主会话逐条复核（阻断项必须亲自复现或证伪）

### 2.1 R-A 中低项（dashboard 异常网不对称）——读码证实

dashboard.py:65-72 except 链仅四类（ProjectionError/FileNotFoundError/JSONDecodeError/OperationalError），无兜底网；UnicodeDecodeError/KeyError/DatabaseError 逃逸致该 GET 无 HTTP 响应（与 mcp.py:194-196 的 -32603 兜底不对称）。**非阻断**（损坏只读文件才触发，本机回环面）；列后续返工清单（新返工清单见 §3）。

### 2.2 R-B 文档瑕疵两条——亲自证实并当场修复

① run-summary 引用的 goal-list-cli-crosscheck.json 因当时 cwd 漂移被重定向到仓外——已重新生成（ws2 目标 goal 01a2d12b，与两腿转录同 goal）并入库；② api_contract.md §2 未同步 mloop-mcp 入口——已同步（标注兼容形态与 README 环境注指引）。

### 2.3 宿主腿证据链（AC-M3-2/4）——三专家交叉审计

R-B 以 projection 同码路径对 ws2 独立复算，两腿返回 JSON 与转录**逐字节一致**（键序+值全同）；R-C 确认用户级配置痕迹实存（codex 备份/插件缓存/venv exe）；R-A 从清单形态面复核（mloop-mcp 两形态语义等价+README 披露）。失败轮 r1-r6 全留档，五态如实。**本会话自身亦为活体证据：mloop:mloop 与 mloop:mloop-loop 两 skill 已在本交互会话技能列表生效。**

### 2.4 承接与欠账（无新增未登记项）

R-C 承接对账 13 条：1 条达标/1 条部分/11 条原样登记——**首修级为零**（与行 3 门 2「应修项全部顺手/缓办」定性一致）。R-C 发现 1-7 文档面缺口已随收官文档批+本记录处置闭合（README 四处/文档地图两行/211621 handoff/规格锚点终态/ROADMAP SHA 随本批 ratify 提交刷新）；发现 8-12 代码面欠账全部登记在案（心跳线程/denylist 大小写/审计行×2/wrapup/traversal 批/F1.7/口径批）→ **下一轮返工清单**（见 §5）；发现 13 坑回写缺口（cmd 中文代码页/cwd 漂移未登记）→ 收官回写判定承接。

## 3. 新返工清单（收官后遗留，供后续里程碑/发版前消化）

1. dashboard do_GET 兜底网（R-A-1，catch-all→500）+ 连接超时/线程上限（R-A-7）+ 405 排空 >1MB/chunked 边界（R-A-6）；
2. 行 3 门 2 移交 11 条登记项原样（心跳 Store 构造/denylist normcase/审计行×2/wrapup/traversal 批/F1.7/口径批/judge adopt 政策/mloop.toml 消费方）；
3. 零依赖哨兵扩面至子模块（R-A-14/R-B 前轮观察）；
4. integrations README 步骤 1 表述与清单对齐（R-A-4/5）；
5. mcp initialize 版本协商校验/id 类型校验（R-A-2/3，规范容忍级）。

## 4. 专家评审报告（逐字附录）

### 4.1 R-A 代码与数据安全（独立只读）

（R-A 报告全文逐字保留于会话记录；骨架：发现 14 条=1 中低（dashboard do_GET 异常网不设防，主会话读码证实）+6 低+7 信息；真 stdio 12 类畸形注入零崩溃；dashboard 安全面/mcp 健壮性/calibration 数学/integrations 面四重点全达标；红线 grep 全过；总体判断：可追认，发现 1 建议记入下一轮返工清单。发现全文与本记录 §2.1/§3 处置一一对应。）

### 4.2 R-B 规格与测试（独立只读）

（R-B 报告全文逐字保留于会话记录；骨架：逐 AC 表 5/5 PASS（M3 五文件 50/50+冒烟 17/17+全量 371 passed 含 1 例抖动族单发按台账协议收敛）；宿主腿证据审计表两腿全 PASS（转录实存/三源逐字节一致/五态如实——r1-r7 全过程留档含失败轮）；D-14/15/16 符合性全过；发现 11 条全低/观察（crosscheck 文件错位与 api_contract 未同步已当场修复见 §2.2）；测试纪律与测试总数自洽（365+6 参数化=371）；总体判断：可追认，建议发现 1-5 列随批文档回填（已做）+AC-G-3 半缺带入下轮承接（已列）。）

### 4.3 R-C 红线与运维（独立只读·终点归档健康）

（R-C 报告全文逐字保留于会话记录；骨架：红线五条全过；承接 13 条对账（首修为零）；终点归档检查 a-f（ROADMAP/文档地图/README/规格锚点/阶段笔记/坑回写盘点）——文档面缺口已随收官文档批闭合（README 四处/地图两行/handoff 入库/锚点终态）；坑回写判定清单（已登记 5/部分登记 3/未登记 2——未登记两坑已由主会话记入收官回写，见下）；总体判断：可追认。）

### 坑回写判定（收官，承接 R-C 发现 13）

已登记在案：Defender 排除族（台账 5 行+phase_03_notes §7.19）、runner 解析伪影（D-14）、POST RST 竞态（phase_04_notes §10）、MCP GBK/UTF-8（phase_04_review+修复）、AV 全史。本次收官补登记两坑至本记录：①cmd.exe 代码页吞中文长提示词→提示词一律走 stdin 文件管道（本日 r1 冒烟截断实证）；②无人值守多命令链 cwd 漂移→关键写路径用绝对路径或显式 cd（本日 venv 误建 ws/插件清单相对路径读失败/crosscheck 重定向仓外三连实证）。venv -I 用户区坑已随产品修复（mloop-mcp 入口）+README 环境注落档；codex exec 审批策略与内存回收根因已在 run-summary/phase_03_notes 登记。技能层回写（dev-known-pitfalls/autopilot SKILL 实测记录）由交互会话在收官后处置（AC_ID_RE 修复已先行落地）。

## 5. 追认

`ratify --rows 4 --via "委托专家评审:docs/phases/phase_04_gate_review.md" --confirm`（本记录提交后执行；行 4 翻 ✅ 后 ROADMAP 四行全 ✅，M0-M3 项目级收官）。
