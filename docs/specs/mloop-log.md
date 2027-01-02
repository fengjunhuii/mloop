# 规格台账 — 已登记债务与演进项（mloop-log）

> 行规：任务包「遗留与承接」指定的新发现登记处（docs/tasks/M5-final-package-tasks.md「遗留与承接」节）。
> 每条：编号 / 日期 / 来源 / 现象 / 期望 / 级别。行 6 门 2（phase_06_gate_review.md）建议项无下一行可承接，按本行规落此。

## DEBT-1 judge 沙箱 env 白名单 `PROCESSOR_` 前缀通配收敛显式枚举

- 日期：2027-01-02；来源：行 6 门 2 R-A-1（探针自证）
- 现象：`src/mloop/evals/runner.py:44` `_SANDBOX_ENV_KEEP_PREFIX=("PROCESSOR_",)` 为白名单唯一通配族；`judge_sandbox_env({'PROCESSOR_TOKEN':'leaky'})` 实测保留该键。
- 期望：收敛为 OS 已知五键显式枚举（PROCESSOR_ARCHITECTURE/IDENTIFIER/LEVEL/REVISION/PROCESSOR_LEVEL 等实际存在集）。
- 级别：建议（当前 OS 五键均非敏感；触发前提=宿主会话被第三方注入 PROCESSOR_ 前缀敏感变量，现实面窄）。

## DEBT-2 B5 spawn 链 env 断言补伪 judge 打印 environ

- 日期：2027-01-02；来源：行 6 门 2 R-B-1
- 现象：「judge 看到的 env 无敏感键」在真实 spawn 链上仅由 PYTHONDONTWRITEBYTECODE 探针钉住（tests/test_evals_runner.py:71），敏感键剥离断言为函数级（tests/test_judge_sandbox.py:49-55）；任务包 B5 已披露为 F-4 形态偏差非静默。
- 期望：补一条伪 judge 打印 `os.environ` 的 spawn 链断言（敏感键/MLOOP_* 零出现）。
- 级别：建议（函数级断言已绿；漏网前提=调用点回退 env=None 且宿主无该变量）。

## DEBT-3 变异脚本 t2/t3/t4 归档

- 日期：2027-01-02；来源：行 6 门 2 R-B-2
- 现象：M5 五三连变异 15 件日志齐全，但复现脚本仅 t1/t6 在库（tmp/m5_t6_mutation_t1.py、tmp/m5_t6_mutation_snapmap.py）；验收包 #8⑤ 复现指引恰只覆盖有脚本两件。
- 期望：补 t2（judge env 恒真）/t3（dashboard 结构断言）/t4（mcp 版本集）三脚本或指引说明，复现面 5/5 闭合。
- 级别：建议（日志读档已可核验，脚本缺失仅碍复跑）。
