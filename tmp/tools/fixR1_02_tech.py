from prd_tools import Part

p = Part("02", guard="五态永不合并")

# B文5: A7 证据补 le E-030
p.sub("| A7 | 不可信输入是数据不是指令：外部文本（issue/PR/网页）永不直接进入指令通道 | le 不可信输入纪律（le E-029）+ rel 原则 33（rel E-063） |",
      "| A7 | 不可信输入是数据不是指令：外部文本（issue/PR/网页）永不直接进入指令通道 | le 不可信输入纪律（le E-029、le E-030）+ rel 原则 33（rel E-063） |")

# B技1: safety 模块两级安全门
p.sub("| `mloop.safety` | denylist 门、预算降级、修复尝试台账、注入演练、报告注入防御 | denylist 机读（YAML）；数据出名字进报告前转义 | le（le E-024、le E-027）+ kit（kit E-030） |",
      "| `mloop.safety` | 两级安全门：硬 denylist（命中即拒、不可审批越过）与软危险动作（送审批门）；预算降级、修复尝试台账、注入演练、报告注入防御 | denylist 机读（YAML，文件名 `.mloop/safety.yaml` `[推断]`）；数据出名字进报告前转义 | le（le E-024、le E-027）+ kit（kit E-030） |")

# B技5: trial 五态 + judge 花费单列
p.sub("trial 分类互斥（scored/evaluator error/runtime failure/unscored 永不合并）；<10 任务自动警告",
      "trial 分类互斥（scored/judge_pending/evaluator error/runtime failure/unscored 五态永不合并）；judge 花费单列累计；<10 任务自动警告")

# B技11/C技5: CJK 证据等级修正
p.sub("CJK 感知 token 估算（修正 rt chars/4 对中文低估问题，rt E-043）",
      "CJK 感知 token 估算（rt 的 chars/4 算法已证实〔rt E-034〕，对中文低估的后果为画像推断〔rt E-043，E 级〕，MLoop 直接做 CJK 感知估算规避）")

# B技4: 时序图补 mloop run
p.sub("    U->>C: mloop goal new（目标+绑定模板）\n    C->>E: 检查冻结 eval 绑定",
      "    U->>C: mloop goal new（目标+绑定模板）\n    U->>C: mloop run（显式启动迭代）\n    C->>E: 检查冻结 eval 绑定")

# B技13: 写路径主体统一
p.sub("    CMP -->|keep/revert 证据| STO",
      "    LOOP -->|台账与证据写入| STO")

# B技7: 写路径纪律措辞
p.sub("**写路径纪律**：台账与状态写操作只发生在 `mloop` 进程内（CLI/看板只读）；",
      "**写路径纪律**：看板只读；写仅经 CLI 与审批门，台账与状态写操作全部发生在 `mloop` 进程内；")

# B技10: HTTP 客户端行入 Q-02
p.sub("| HTTP 客户端 | 标准库 urllib（零运行时依赖起步） | rt 零依赖先例（rt E-008、rt E-025）；第三方依赖白名单机制见 8.2 | 默认方案，评审后定 |",
      "| HTTP 客户端 | 标准库 urllib（零运行时依赖起步） | rt 零依赖先例（rt E-008、rt E-025）；第三方依赖白名单机制见 8.2 | `[待确认]`（Q-02） |")

p.save()
