# 文档地图

| 目录/文件 | 内容 | 状态与地位 |
|---|---|---|
| `specs/mloop.md` | 产品规格（八要素，37 条 AC 按 M0-M4 切片） | **已确认（2027-01-01）——实现唯一依据** |
| `prd/03-prd-mloop.md` | 产品需求文档 V1.2（规划级，Q 表 11 项全确认） | 上游叙事与决策记录 |
| `prd/qa/` | PRD 三份分段独立评审报告 + 处理记录（62 条发现全处理） | R1 已闭环 |
| `research/mloop-deep-compare-report.md` | 六候选深度对比调研报告（30 维矩阵/12 组评分/三案） | 已独立核查（0 Critical） |
| `research/profiles/` | 六份候选画像（329 条证据，E-xxx 登记） | 调研证据登记表 |
| `research/report-review.md` | 调研报告独立事实核查登记（1 Major+6 Minor 已修） | 已闭环 |
| `adr/` | 架构决策记录（0001 路线/0002 技术栈/0003 License） | 随实现增长 |
| `loop-authoring.md` | Loop 模板编写指南（authoring rubric：工作区装载顺序与同名覆盖/五要素 X13/用户向反模式/上线 checklist，M6） | 在档（2027-01-02） |
| `judge-adopt-policy.md` | 第三方判据接入执行语义声明+沙箱化设计要点（M4） | 在档 |
| `tasks/` | 里程碑任务包（M1 内核评测门/M2 控制面资产/M3 看板宿主，含承接清单） | 每里程碑一份（含 M4 硬化清偿包） |
| `plan/ROADMAP.md` | 开发大纲（程序级进度总账，标准 6 列含备注格） | 每阶段收口回填 |
| `phases/phase_*.md` | 阶段笔记（AC 对账/证据/踩坑/遗留）+ autopilot-*-handoff.md 交接报告 | 每阶段一份；handoff 每次无人值守 run 一份 |
| `api_contract.md` | M3 用户面契约：`mloop board` + 投影端点 + MCP 三只读工具 + 校准台账（含安全三问） | M3 新建（2027-01-01）；14 命令逐条契约仍以 `specs/mloop.md` §5.3 为准 |
| `../tmp/prd-parts/` | PRD 分段源（事实源，成稿由 prd_tools 拼装） | 进 git |
| `../tmp/tools/` | PRD fix 脚本与机械检查基线（审计轨迹） | 进 git |

上下游：调研（research/）→ PRD（prd/）→ 规格（specs/）→ 实现（src/，以 specs 为唯一依据）。
