# Loop 模板编写指南（Authoring Rubric）

本指南面向编写与维护 MLoop 循环模板的用户与工程团队，说明模板装载顺序、五要素结构规范（X13 机检）、常见反模式及其背后的设计原因，以及上线前自检清单。

---

## 1. 模板目录、装载顺序与覆盖规则

### 1.1 双来源目录

MLoop 从两处发现 JSON 模板文件（仅识别 `*.json`）：

| 来源 | 路径 | 标识（`source`） | 说明 |
|---|---|---|---|
| 工作区用户模板 | `<mloop_dir>/templates/*.json`（即 `.mloop/templates/<id>.json`） | `workspace` | 项目自建或定制模板，随工作区管理，按需创建目录即可 |
| 内置包模板 | `mloop/assets/templates/*.json` | `package` | 随 MLoop 发布的六套内置模板：`auto-experiment`、`claim-verify`、`daily-triage`、`data-analysis`、`optimize-loop`、`pr-babysitter` |

### 1.2 解析优先级与同名覆盖

执行 `mloop goal new --template <id>`、`mloop run` 或调用 `load_template(<id>)` 时，解析顺序固定为：

1. **工作区优先**：先查找 `<mloop_dir>/templates/<id>.json`。
2. **包内兜底**：工作区不存在该文件时，回退至内置包模板目录。
3. **同名覆盖（全量替换，失败关闭）**：若工作区放置了与内置模板同名的文件（例如 `.mloop/templates/optimize-loop.json`），工作区版本**完全覆盖**包内版本，而不会与包内字段做深度合并。**特别注意**：若工作区同名文件本身格式非法或缺失必填要素，装载器会直接拒绝并报错该文件路径，**不会**静默回退到包内模板，防止错误配置被掩盖。
4. **列表合并与来源标注**：`available_templates(mloop_dir)` 合并两源并按 `template_id` 排序返回 `[{"template_id": ..., "source": "workspace" | "package"}, ...]`；同名模板仅出现一次，来源标为 `"workspace"`。

### 1.3 零代码执行与路径安全边界

- 模板文件只通过标准库 `json.loads` 解析为静态声明对象，**绝不执行**模板目录中的任何脚本、表达式或模块；目录内的 `.py` 等非 JSON 文件会被完全忽略。
- `template_id` 必须是单一文件名词干（不含 `/`、`\`、`..` 或空白填充），且解析后的真实路径必须留在目标 `templates/` 目录内（禁止路径穿越与符号链接逃逸）。

### 1.4 模板参数在运行期的生效优先级

`goal new` 与 `run` 会消费模板中的 `termination` 与 `signals`（如 `metric` 的 `direction: "down"` 用于判定越小越好的 keep 指针）：

- 预算轮数：`CLI --budget-rounds` > `模板 termination.budget_rounds` > `.mloop/mloop.toml [budget]` > 规格默认 `8`
- 终止条件：`CLI --termination/--patience/--threshold` > `模板 termination` > 默认按 `budget` 收尾、`patience=3`；其中 `threshold` 自动遵循模板 `metric` 信号的 `direction`（`"up"` 判定 `best_score >= threshold`，`"down"` 判定 `best_score <= threshold`）
- 演练模板：若模板声明 `termination.dry = true` 且 CLI 未显式传 `--termination`，`mloop run` 默认以演练模式执行（跑确定性门但不落盘、不推进生命周期）

---

## 2. 五要素规范与机检（X13）

每个模板 JSON 必须完整声明以下五项要素（`REQUIRED_ELEMENTS = ("program", "artifact_slot", "signals", "ledger", "termination")`），缺任一项即触发 `TemplateError`（X13），并在 CLI 中以退出码 `2` 拒载且打印具体文件路径与缺失要素名。

| # | 要素 | JSON 字段 | 类型与约束 | 作用 |
|---|---|---|---|---|
| 1 | 程序说明 | `program` | 非空字符串 | 描述每轮迭代的执行步骤与目标 |
| 2 | 产物槽位 | `artifact_slot` | 非空字符串 | 声明被修改或被评估的工作区产物边界 |
| 3 | 反馈信号 | `signals` | 非空对象数组 | 每项含非空 `name`、`role ∈ {"gate", "metric"}`、`direction ∈ {"up", "down"}`（默认 `"up"`） |
| 4 | 运行台账 | `ledger` | 非空字符串 | 声明台账落盘位置与每轮证据留痕约定 |
| 5 | 终止策略 | `termination` | 对象（至少一项生效） | `patience`（正整数）、`budget_rounds`（正整数）、`threshold`（有限数值）、`dry`（布尔值）；禁止全空/全假 |

另外可选字段 `template_id`（字符串）：省略或留空时默认采用文件名词干；推荐显式填写并与文件名保持一致。

### 信号双角色说明

- `role: "gate"`：硬门信号（例如测试通过、构建成功、判据可执行）。门控未过时，迭代绝不可判定为 `keep`。
- `role: "metric"`：优化指标信号（例如准确率 `direction: "up"`，或延迟/错误率 `direction: "down"`）。台账 `best_pointer` 与对比排序按此方向决定优劣。

### 最小合法工作区模板示例

保存为 `.mloop/templates/latency-tune.json`：

```json
{
  "template_id": "latency-tune",
  "program": "Iteratively optimize request handler hot paths while keeping all unit tests green.",
  "artifact_slot": "src/handlers/ and tests/bench/",
  "signals": [
    {"name": "unit_tests", "role": "gate", "direction": "up"},
    {"name": "p95_latency_ms", "role": "metric", "direction": "down"}
  ],
  "ledger": ".mloop/ledgers/<goal_id>/ledger.jsonl append-only; each keep cites benchmark output digest",
  "termination": {
    "budget_rounds": 6,
    "patience": 2,
    "threshold": 50.0,
    "dry": false
  }
}
```

使用方式：

```bash
mloop goal new --title "lower p95 latency" --template latency-tune --eval <eval_id>
```

---

## 3. 用户向反模式与机检背后的为什么

机检规则不是为了增加填表负担，而是为了在无人值守运行中拦住最常见、代价最高的失控模式。

### 反模式 1：永不停止模板（`termination` 缺失、全 `null` 或 `dry: false`）

- **典型写法**：省略 `termination`，或写成 `{"budget_rounds": null, "patience": null, "threshold": null, "dry": false}`。
- **为什么机检直接拒载（X13 / N4）**：无人值守循环没有人工实时盯盘，缺少明确终止条件的模板必然演变为无限烧 token 或死循环。强制至少一项停止条件，是把「一定停得下来」前移到 `goal new` 装载期。

### 反模式 2：信号可以从输入直接抄出（评判泄漏 / Verifier Theater）

- **典型写法**：评测任务把标准答案留在工作区输入文件或注释里，或者 `judge.py` 只检查输出文件是否存在、不验证内容正确性，导致模型无需真正解决问题即可拿满分。
- **为什么危险**：循环会迅速「刷出」满分并全部 `keep`，产出的变更在真实环境毫无价值。
- **正确做法**：确保判据所需信号**不可从任务输入直接读出或拼接**；所有评测集在投入循环前必须通过 `mloop eval check <eval_id>` 三对照（参考解满分、起步态达标、**捷径覆盖必须失败**）并经 `mloop eval freeze <eval_id> --yes` 冻结摘要。

### 反模式 3：把硬门与指标揉成一个分数，或写反 `direction`

- **典型写法**：用单个加权分同时表达「测试是否全过」和「性能提升多少」，或者对延迟/错误率指标沿用默认的 `direction: "up"`。
- **为什么危险**：加权分允许模型以「破坏正确性换取速度」的方式骗取更高分；方向写反会让 `best_pointer` 与 `keep/revert` 判定持续保留更差的迭代。
- **正确做法**：拆分为独立的 `gate` 信号（必须过）与 `metric` 信号（按真实优劣标 `"up"` 或 `"down"`），在 `mloop status` / 看板中核对 `best` 指针方向符合预期。

### 反模式 4：小样本或重叠区间下直接宣称改进成立

- **典型写法**：只跑 3–5 个任务或单次 rep，看到候选均值略高就下结论「已优化」。
- **为什么危险**：小样本下模型波动极易制造假阳性。MLoop 在 `mloop compare` 中以 Wilson 95% 置信区间与 `SMALL_SAMPLE_TASKS = 10` 阈值将结论分为四档（`verdict_level`）：
  - `clear`：双侧 CI 完全分离且样本充足（明确结论）
  - `leaning`：双侧 CI 分离但样本数 `< 10`（倾向性结论，需加 reps 复核）
  - `too_close`：双侧 CI 重叠（`unclear=true`，需双侧加 reps 再比）
  - `no_evidence`：任一侧可评分任务数为 0（`unclear=true`，先补跑再比）
- **正确做法**：对照 `verdict_level` 与推荐建议决策；仅在 `clear`（或补足样本后确认）时采纳变更。

### 反模式 5：用残缺的工作区同名文件「微调」内置模板

- **典型写法**：以为在 `.mloop/templates/optimize-loop.json` 里只写一个 `{"termination": {"budget_rounds": 12}}` 就能继承包内其余字段。
- **为什么机检直接拒载**：同名覆盖是**整文件替换**而非字段合并；残缺文件会在加载时触发 X13 报错（附具体文件路径），且不会静默回退到包内版本，确保你看到的配置就是实际生效的完整声明。
- **正确做法**：从包内模板复制完整五要素 JSON 到 `.mloop/templates/` 后再修改目标字段。

### 反模式 6：在模板目录塞脚本或试图动态执行代码

- **典型写法**：在 `.mloop/templates/` 下放 `.py` 文件，或期待模板支持表达式求值。
- **为什么禁止**：MLoop 坚持运行时零第三方依赖与声明式模板零代码执行边界；动态逻辑只允许放在经 `eval check` / `freeze` 审计并受沙箱约束的 `judge.py` 中，避免模板装载变成任意代码执行入口。

### 反模式 7：把无限重试当容错，忽视同错熔断与副作用审批

- **典型写法**：给模板设置极大 `budget_rounds` 却不修工具报错根因，或在未配置 `.mloop/safety.yaml` 的情况下放任写工具改动敏感路径。
- **为什么有护栏**：同一 run 内连续出现相同错误指纹达到 `TOOL_ERROR_FUSE_LIMIT = 3` 时，循环会在完成当前批信封配对后自动熔断（走 crash 家族收尾、回滚未评分写、Goal 置 `pause_reason=tool_error_fuse`、退出码 `2`），防止静默烧光预算；破坏性动作另受 `safety.yaml` 硬拒与 TTY 审批门约束。
- **正确做法**：新模板首次上线先设 `"dry": true` 演练验证流程与工具面，再设定克制的 `budget_rounds` 与 `patience` 投入正式运行。

---

## 4. 上线前自检清单（Authoring Checklist）

在把自定义模板投入无人值守 `mloop run` 之前，逐条核对：

- [ ] **目录与命名**：文件位于 `.mloop/templates/<id>.json`，`<id>` 为单一文件名词干（无 `/`、`\`、`..`），且不包含无关脚本文件。
- [ ] **五要素齐全**：`program`、`artifact_slot`、`signals`（非空且 `name`/`role`/`direction` 合法）、`ledger`、`termination` 五项完整，无 `null`/空串占位。
- [ ] **停止条件有效**：`termination` 至少包含一项有效条件（正整数 `budget_rounds`/`patience`、有限数值 `threshold` 或 `dry: true`），不触碰 X13 拒载线。
- [ ] **覆盖意图明确**：通过 `available_templates(mloop_dir)` 核对 `source`（`workspace` / `package`）；若为同名覆盖，已完整复制并核验全部五要素，确认未误遮内置模板。
- [ ] **信号诚实防泄漏**：`gate` 与 `metric` 分离、`direction` 与业务优劣一致；评测任务信号不可从输入直接抄出，已通过 `mloop eval check`（含捷径必败）与 `mloop eval freeze --yes`。
- [ ] **装载与干跑验通**：执行 `mloop goal new --title "..." --template <id>` 退出码 `0` 且入库 `budget_rounds` 符合预期；新模板先以 `dry: true` 或小预算试跑一次，确认 `mloop status` 与 `mloop compare` 四级结论输出正常。
