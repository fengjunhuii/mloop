from prd_tools import Part

p = Part("03", guard="mloop unhalt")

# B文4: 场景→模板映射
p.sub("首次使用引导四问（`mloop init`）",
      "场景→模板映射：优化→optimize-loop、实验→auto-experiment、运维→daily-triage、核验→claim-verify。\n\n首次使用引导四问（`mloop init`）")

# B用2/C用1: worktree 里程碑标注
p.sub("③ 跑在哪（本地命令/worktree）",
      "③ 跑在哪（本地命令；worktree 为 M3 能力，此前一律本地执行）")

# A技1: X1 统一口径 + B技12 成本账
p.sub("| X1 | 模型 API 超时/断连 | 指数退避重试（默认 2 次封顶 4s `[估算]`）→ 仍失败则本轮记 crash、预算不扣（失败不消费） | 台账行 `status=crash` + 原因；Goal 状态 `paused:provider-error` | `mloop run --resume` 续跑 |",
      "| X1 | 模型 API 超时/断连 | 指数退避重试（默认 2 次封顶 4s `[估算]`）→ 仍失败则本轮记 crash、护栏预算不扣（已发生的 API 消耗如实记账，护栏账与实际账分列） | 台账行 `status=crash` + 原因；Goal 状态 paused（pause_reason=provider_error） | `mloop run --resume` 续跑 |")

# B技6: X2 重跑幂等语义
p.sub("| 修 runner 后重跑该 trial（幂等，只补缺失） |",
      "| 修 runner 后重跑：原 error 行标记 superseded、新增 rep 行（幂等只补缺失，保审计） |")

# B技1: X6 拆两级
p.sub("| X6 | 工具请求危险操作（命中 denylist） | 拦截 + 审批门（typed preview） | 预览内容 + `[y] 允许一次 / [n] 拒绝 / [a] 本 Goal 永远拒绝` | 审批记录入审计日志 |",
      "| X6a | 工具请求命中硬 denylist（F2.7） | 机械拒绝、不可审批越过 | 拒绝原因 + denylist 条目 | 调整 safety.yaml 后重试（入审计） |\n| X6b | 危险动作（未命中 denylist 的写/外部发布） | 拦截 + 审批门（typed preview） | 预览内容 + `[y] 允许一次 / [n] 拒绝 / [a] 本 Goal 永远拒绝` | 审批记录入审计日志 |")

# B用1: X7 文案去术语
p.sub("「检测到未完成迭代，凭据：settlement id xxx」",
      "「检测到未完成迭代（恢复凭据 R-xxxx）」")

# A技1/B技2: X8 统一 kill switch 口径 + unhalt
p.sub("| X8 | kill switch 触发时正在运行 | 当前轮执行完（不中断单步内部操作）后停止；不再领取新迭代 | `PAUSED (kill switch)` 状态与时间戳 | `mloop resume` |",
      "| X8 | kill switch 触发时正在运行 | 立即停止领取新迭代（≤5s）；进行中迭代不中断单步内部操作、在单步超时上限内收尾 | `PAUSED (kill switch)` 状态与时间戳 | `mloop unhalt` |")

# B测1: X4 计数窗口
p.sub("熔断：Goal 转 `blocked`，停止消耗预算",
      "熔断（计数窗口默认 Goal 生命周期累计，见 Q-05）：Goal 转 `blocked`，停止消耗预算")

# B测2: X5 → Goal blocked 边由 04 状态机承载；此处补追溯语义 + repair 形态
p.sub("| 红色警告 + 改动 diff + `--begin-repair` 指引 | 受控修复流程（3.3） |",
      "| 红色警告 + 改动 diff + `mloop eval repair --reason` 指引；失效自改动时刻起向后生效，历史报告保留原文并加盖「判据已失效」戳 | 受控修复流程（3.3） |")

# B测4: X9 指向登记命令
p.sub("| 修信号解析配置 |",
      "| 修信号解析配置后 `mloop eval check` 重校验 |")

# B技3④: approve 子命令形态
p.sub("（预览：mloop approve --show 482）",
      "（预览：mloop approve show 482）")

# B技8: 预算池措辞
p.sub("MLoop v0.1.0 ｜ 3 goals ｜ 1 running ｜ 预算池健康",
      "MLoop v0.1.0 ｜ 3 goals ｜ 1 running ｜ 预算健康（per-goal）")

# C技4: TTY 机制
p.sub("5. 新用户路径（G3）每一步都有默认值与跳过选项；`mloop doctor` 在任何卡壳场景给出 top-3 修复建议（借 le doctor 交互，le E-016）`[已核实]`。",
      "5. 新用户路径（G3）每一步都有默认值与跳过选项；`mloop doctor` 在任何卡壳场景给出 top-3 修复建议（借 le doctor 交互，le E-016）`[已核实]`；\n6. 审批裁决（approve y/n）仅接受交互式终端（TTY）执行，宿主 agent 的非交互调用一律拒绝——「人裁决」由机制保证而非仅字段声明。")

# C技7: 破坏性操作清单移除 eval unfreeze
p.sub("1. 一切 CLI 破坏性操作（goal delete、eval unfreeze、budget raise）必须二次确认并留审计记录；",
      "1. 一切 CLI 破坏性操作（goal delete、goal archive、budget raise）必须二次确认并留审计记录；")

p.save()
