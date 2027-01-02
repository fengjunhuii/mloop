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

## DEBT-4 运行期模板重载失败静默降级（人裁定件 #8⑦）

- 日期：2027-01-02；来源：行 7 门 2 R-A-1（应修，与 verdict 盲区/验收包 #8⑦ 同点）
- 现象：cli.py:795-810（except TemplateError: template=None）、cli.py:678-691、projection.py:97-105 的 M3 既有静默回退，被 M6 工作区模板首次激活：goal new 已校验、运行中模板被删/打坏 → resume 以默认 direction="up" 比对 down 指标，best 指针与 keep 判定反向，projection 同源翻转，零警告。
- 期望（裁定选项）：A=收紧为硬拒（resume 遇 TemplateError 即停）；B=direction/patience 落库（budget_rounds 先例 cli.py:464），运行期不依赖模板文件重读。选择归人（验收包 #8⑦）。
- 级别：应修（下一行立项清偿；未裁定前 avoid 编辑运行中 goal 的模板文件）。

## DEBT-5 深嵌套 JSON 递归护栏

- 日期：2027-01-02；来源：行 7 门 2 R-A-2（建议）
- 现象：loop.py:110-122 深等值 ~500 层即 RecursionError 逃逸 main() 类型化兜底（裸栈 exit 1）；assets/__init__.py:341-344 load_template 仅捕 JSONDecodeError。provider json.loads 2000 层可过，两侧深度不齐。
- 期望：deep_equal 迭代化或深度上限（超限判冲突失败关闭）；load_template 捕 RecursionError。
- 级别：建议（触发需恶意模型+深嵌套参数，现实面窄）。

## DEBT-6 熔断闩锁被批内 waiting/interrupt 短路

- 日期：2027-01-02；来源：行 7 门 2 R-A-3（建议）
- 现象：loop.py:352-358,416-424 在 raise FuseTrigger（:427-432）前若遇 WaitingForUserInput/interrupt 即先行返回，已闩FuseTrigger 丢失（三连同错后接 waiting → 无 crash ledger/calibration 行）。
- 期望：返回前检查闩锁或 waiting/interrupt 收尾时补 crash 家族行；规格明文该交叉语义。
- 级别：建议（人为盯防仍在 waiting 场景在场，安全面无损）。
