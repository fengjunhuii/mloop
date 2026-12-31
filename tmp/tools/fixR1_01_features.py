from prd_tools import Part

p = Part("01", guard="F5.5 产出复核")

# B技2/C 相关: F2.6 改 halt + 补 F2.7 denylist（P0 承载，C技3）
p.sub("│   └── F2.6 Kill switch：`mloop pause` 一键全停（生效目标 ≤5s `[估算，M2 实测]`）",
      "│   ├── F2.6 Kill switch：`mloop halt` 一键全停（触发后 ≤5s 停止领取新迭代 `[估算，M2 实测]`；进行中迭代按单步超时上限收尾）\n│   └── F2.7 路径 denylist 门：机读 YAML 硬 denylist，命中即拒、不可审批越过 ── P0")

# B技1: 边界声明两级化
p.sub("2. 不做全自动无门控自主运行——所有写操作与外部发布必须过审批门或 denylist（回应调研 R6 教训：无人监督 loop 必须终止+预算+kill switch 三件套）；",
      "2. 不做全自动无门控自主运行——所有写操作与外部发布必须过审批门；命中硬 denylist（F2.7）的动作一律拒绝、不可被审批越过，denylist 之外的危险动作走审批门（回应调研报告 R6 教训：无人监督 loop 必须终止+预算+kill switch 三件套）；")

# A运1/B运1: 零遥测声明 + Q-11
p.sub("4. 本期不做多租户与企业治理（F7 全部 P2）。",
      "4. 本期不做多租户与企业治理（F7 全部 P2）；\n5. 默认零遥测：MLoop 不上传任何使用数据；采纳/留存度量仅靠本地计时脚本与自愿开启的匿名统计开关 `[待确认]`（Q-11）。")

# C技3: F5.2 改增强项，注明与熔断两机制
p.sub("│   ├── F5.2 安全资产：路径 denylist、超预算自动降级 report-only、修复尝试上限台账、guardrail 注入演练 ── P1（denylist 与预算本体在 F2/F3 为 P0）",
      "│   ├── F5.2 安全资产增强：超预算自动降级 report-only、修复尝试上限台账（默认 3 次；与 F1.4 熔断为两个机制——台账计改动尝试、熔断计运行崩溃）、guardrail 注入演练 ── P1（硬 denylist 本体在 F2.7 为 P0）")

# A技2: F5.5 产出复核
p.sub("│   └── F5.4 worktree 隔离执行：无人值守写操作独立 worktree + 验证失败即弃 ── P1",
      "│   ├── F5.4 worktree 隔离执行：无人值守写操作独立 worktree + 验证失败即弃 ── P1\n│   └── F5.5 产出复核：第二上下文（独立会话）验证 loop 产出，REJECT 即弃 ── P1（场景 2 依赖项）")

# B文1: F6.1 清单指向 6.3
p.sub("│   ├── F6.1 CLI 全套（P0）：init/goal/eval/run/compare/status/doctor/pause",
      "│   ├── F6.1 CLI 全套（P0，完整清单见 6.3）：init/doctor/eval/goal/run/compare/status/approve/budget/halt/audit")

# A技3: 流程图补 dry
p.sub("L{终止条件检查<br/>budget/patience/threshold}",
      "L{终止条件检查<br/>budget/patience/threshold/dry}")

# A测2: 台账路径占位符统一
p.sub("统一写 `.mloop/ledgers/<goal>/ledger.jsonl`",
      "统一写 `.mloop/ledgers/<goal_id>/ledger.jsonl`")

p.save()
