# M3 任务包：看板+宿主（行 4，AC-M3-1..5）

> 状态层：本文件是行 4 的任务拆分事实源（dev-loop 步骤 1）。规格切片=specs/mloop.md §3.1 F6.2/F6.3/F4.4/F5.4 + §7 M3。
> 契约落点：docs/api_contract.md（本行新建——M3 首次引入 HTTP 投影端点面，M2 收口预告的「契约文件评估」在此承接）。

## M3 承接项判定（规格 §8.2 点名，本包落盘时逐项裁定）

| 项 | 判定 | 依据 |
|---|---|---|
| D-15 模板 termination 运行期接线 | **收编（TASK-6）** | §8.2 D-15 明文「列 M3 承接」；接线=run 旗标未显式传时以模板 termination 为默认源（CLI 显式 > 模板 > 内置默认）；goal new 的 --budget-rounds 缺省时取模板 budget_rounds（daily-triage=1 得以生效） |
| D-11 pause_reason 枚举收敛 | **收敛=保持四值枚举+如实渲染**（TASK-3） | 规格 4.2 定义四值；实现不可达的 provider_error/eval_invalid 两 paused 边不改 schema（spec 禁改），投影层原样渲染存储值+文档声明不可达现状；「收敛或移除」的选择记阶段笔记 §2 |
| D-16 F-15 init 交互四问 | **再延** | 交互 UX 顺序/话术需人过形态确认（无人值守禁设计决策）；init 保持非交互+全默认现状；不承诺必做（D-16 原文） |
| D-16 F-16 compare --last | **收编（TASK-6）** | 旗标 M1 起已解析但未实现（静默忽略=潜在陷阱）；实现为「限制到各 variant 最新 rep」再比较，语义与 latest_trials 一致 |
| F5.4 worktree 隔离 | **本行不实装，记债待裁定** | 无 AC 承载（AC-M3-1..5 不含）；CLI 表面无契约定义=设计决策待人（无人值守禁设计决策）；PRD M3 行验收列亦无 worktree 断言；N10 定位「M3 增强」非 MVP 门 → 进验收包 #8 裁定清单 |
| M2 预告的 gate_evidence 启用 + api_contract.md 评估 | **本轮启用/新建**（TASK-1/TASK-10） | phase_03_notes §7.15 明文「列 M3 收口时一并评估」 |

## TASK 清单（四行契约收敛；每 TASK 完成判据=门禁绿+对应用例绿）

| TASK | 内容 | 改哪些文件 | 依赖 | 怎么算完成 |
|---|---|---|---|---|
| TASK-1 | 契约先行：投影端点表+MCP 工具契约+board 命令入契约文档 | docs/api_contract.md（新建）、docs/README.md | — | 契约文档含端点总表+错误码+安全三问，另一人只看契约能写调用代码 |
| TASK-2 | 校准台账模块（F4.4/AC-M3-5）：预测→realized→hit→hit-rate 复算 | src/mloop/calibration.py（新建） | — | 纯函数离线可测；crash/unscored 不计分；≥5 轮可复算 |
| TASK-3 | 只读投影层：ro 连接+只读门+各 payload（dashboard/MCP 共用，AC-M3-1 读侧） | src/mloop/projection.py（新建）、src/mloop/goals.py（should_run 依赖收窄为 GateReader Protocol） | TASK-2 | Store 构造即迁移写的路径完全绕开；门逻辑单源不复制 |
| TASK-4 | 看板服务（F6.2/AC-M3-1）：回环 7737 只读 HTTP 投影 + `mloop board` 命令 | src/mloop/dashboard.py（新建）、src/mloop/cli.py | TASK-3 | ast 静态扫描零写库调用；GET 全端点 mtime 不变 |
| TASK-5 | MCP server（F6.3/AC-M3-3）：stdio JSON-RPC 恰好 3 只读工具 | src/mloop/mcp.py（新建） | TASK-3 | tools/list 恰 3 个；tools/call 三工具真数据返回 |
| TASK-6 | CLI 集成：run 校准钩子 + D-15 termination 接线 + goal new 模板种子 + F-16 --last | src/mloop/cli.py、src/mloop/calibration.py | TASK-2/3 | AC-M3-5 集成用例（≥5 轮）+接线用例（模板 patience/dry/budget 生效+显式旗标覆盖） |
| TASK-7 | 宿主集成产物（AC-M3-2/4 可自动化腿）：Claude Code 插件+Codex 接入产物 | integrations/claude-code/**（新建）、integrations/codex/**（新建） | TASK-5 | 插件 JSON/命令/skill 结构校验过；MCP stdio 协议级握手过；宿主会话腿留人 |
| TASK-8 | 离线测试面：零写 ast+mtime、MCP 握手、校准、接线、--last、插件结构 | tests/test_dashboard.py、tests/test_mcp.py、tests/test_calibration.py、tests/test_m3_wiring.py、tests/test_integrations.py（均新建） | TASK-2..7 | 新逻辑全有测试含失败形态；mutation 抽查两处三连读数 |
| TASK-9 | 冒烟：M3 命令面/看板/MCP 真跑 | scripts/m3_smoke.py（新建）、.harness/profile.md、.harness/profile.json | TASK-4/5/7 | 7737 验证服真打+MCP stdio 子进程真握手；画像 run_smoke 更新 |
| TASK-10 | 收口：八节笔记+验收包+README/docs 索引+黑盒+独立评审+白名单提交 | docs/phases/phase_04_*、README.md | 全部 | dev-retro 八件事全过；大纲行 4 ⏳+证据+SHA |

## 里程碑外红线

- 看板零写路径：dashboard/projection 两模块禁 Store 实例化、禁任何 execute 写语句、禁文件写调用（AC-M3-1 ast 门+运行时 mtime 门双保险）；
- MCP 无写工具：tools 列表恰好 3 个（AC-M3-3 列表断言），超集/写工具=AC 失败；
- 密钥/真实模型：本轮全部离线 FakeProvider/无网络；7737 仅回环绑定；授权端口表只用 7737。

## 遗留与承接（行 3 门 2 委托专家评审移交 + 行 4 宿主腿过程新增，2027-01-01；记录=docs/phases/phase_03_gate_review.md）

> 优先级：【首修】=行 4 收口前必做；【顺手】=行内顺手；【缓办】=登记后续里程碑；R-A/R-B/R-C=行 3 门 2 评审编号。

1. 【顺手】R-A-3 心跳线程静默死亡：goals.py:231 `Store(self._db_path)` 构造在 try 外，AV 锁族 56s 耗尽时线程死、lost 永不置位→双写者窗重开。修法：Store 构造移入 try/重试或线程级 watchdog 置 lost。
2. 【顺手】R-A-3 denylist 大小写绕过（Windows，D-13 验收平台）：safety.py:145-147 首规则 startswith 大小写敏感，裸目录模式 `secrets` 拦不住 `SECRETS/`。修法：规则 1 改 normcase 比对 + 补 case 用例。
3. 【顺手】R-A-1/R-A-4 防植入残余（超出主威胁模型，登记即可）：_verify_provenance 只核文件存在+哈希不核分数内容（真哈希+伪分数直插可过）；glob 通配 task_id 宽匹配。M3 若扩 Store API 面则必须先补分数内容比对。
4. 【顺手】R-B-1 goal delete 无 audit 行（D-7 四类动作唯一缺失，AC-G-3 半缺）：cli.py:395-402。补 `goal_delete` 审计行+测试。
5. 【顺手】R-B-2 eval freeze 无 audit 行（AC-G-3 点名三命令之二）：cli.py:259-281。同上。
6. 【顺手】R-C-3/R-A-6 wrapup ModelCallError 未捕获（裸 traceback 退 1、无 crash 台账行）：cli.py:907-918。接 X1 口径。
7. 【顺手】R-C-4 traversal 批未动：read_ledger 裸拼（storage.py:639）、compare 报告名内插（cli.py:1011）、CLI eval_id 段 slug 校验、eval new 半成品目录。
8. 【顺手】R-C-5 F1.7 压缩仍未接线（loop.py 零调用点）+ _summarize 丢 middle 工具结果。
9. 【顺手】R-C-8 口径批残余：trial_id uuid4→UUIDv7（spec 5.2）、ledger fsync/锁/iter 单调、interrupt 后 tool_use/result 配对、anthropic 流式 input_tokens、test os.chdir→monkeypatch.chdir。
10. 【缓办】judge adopt 政策文档化（行 2 承接 5 的 M2 最小处置至今无落点——本行补：integrations/ 或 docs/ 增判据声明模板）+ judge 沙箱化设计列 M4/后续。
11. 【缓办】mloop.toml 零消费方（F2.3 quota 覆盖）——行 4/后续接线或移除写入。
12. 【缓办】文档批残余：spec「14 命令」已改口径（2027-01-01）✓；§1 锚点已刷新 ✓；README M2 行 SHA 与 ROADMAP 对齐（0c82755 vs 3aad60d 二选一统一）；CI g3-timing 绿读数归档（run 53084998602 total=8.8s 已有，补 tmp 归档链接）。
13. 【观察】AC-M2-7 TTY 腿三选演示仅走 y 一选（n/always_deny 由 API 级用例承载）——可选补真机 n 腿。
