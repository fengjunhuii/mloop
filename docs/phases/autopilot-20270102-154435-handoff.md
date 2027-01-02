# 无人值守交接报告 — run autopilot-20270102-154435

**停机:executor_error** —— 行 #7:执行轮连续 3 次 timeout

**要人做什么**:执行轮连续 3 次报错 / 超时——看 transcripts/rNNN-exec.stderr.txt 与 logs/;多半是执行轮超时给得太短或环境问题。被结束的执行者可能留下未提交的半截改动(不删,看清后提交或收起)。

| 项 | 值 |
|---|---|
| 项目 / 分支 | C:\fengjunhuii\mloop\mloop / main |
| 授权 | autopilot-20270102-154431(范围 #7;记录 .harness/auto-run.json) |
| 起止 | 2027-01-02T15:44:35 → 2027-01-02T17:44:36(120 分钟) |
| 轮数 | 执行轮 3 / 验证轮 0(预算 40 轮);墙钟预算 8.0 h |
| 费用 | $$0.00(执行 $$0.00 / 验证 $$0.00;另有 3 轮超时或报错,会话被结束、没有费用数据,实际花费高于此数);逐轮明细见 rounds.csv |
| 起始 HEAD → 结束 HEAD | 64e6042 → f061e41 |
| 过程记录 | .harness/autopilot/autopilot-20270102-154435/(autopilot.log / rounds.csv / transcripts/ / verdicts/ / logs/) |

## 可追认的行(机器初审 PASS,等你自验后翻 ✅)

(无)

自验路径是 verdict 证据列的节选(全文在 verdict 文件);至少重跑一遍 gate / test,抽看截图或笔记节。看完再追认,不要看着 PASS 就追认。

## 未通过或卡住的行

| 行 | 名称 | 停在哪 |
|---|---|---|
| #7 | M6 信任补强包（AC-M6-1..5） | blocked(初审 0 次;看 logs/ 与 transcripts/) |

## 跳过的行

(无)

## 本次运行产生的提交

- f061e41 feat(assets): AC-M6-5 工作区自定义模板装载面与 authoring rubric——支持 <mloop_dir>/templates/*.json 工作区优先→包内兜底解析与同名覆盖（非法失败关闭不静默回退）、五要素 X13 机检带文件路径报错、available_templates 两源合并标注 source（workspace/package）、纯 json.loads 零代码执行与路径穿越防护；cli goal new/run/status 与 projection 同步消费工作区模板；新增 docs/loop-authoring.md 与 README/docs 索引行
- f464978 feat(evals): AC-M6-4 compare 四级判定——CompareReport 增 verdict_level（clear/leaning/too_close/no_evidence）与四级独立推荐文案表 VERDICT_RECOMMENDATIONS，unclear 保留为派生布尔（too_close|no_evidence），report_to_json/render_report/cli.render_human 同步输出级别与建议且 compare 退出码族（0/1/2）与 M1 快照零回退
- 043ef8a feat(evals): AC-M6-3 judge parse-first——退出码非零时先解析 stdout verdict JSON，合法 verdict 按其 outcome（SCORED/RUNTIME_FAILURE/UNSCORED）处置；不可解析或越界评分仍回退 EVALUATOR_ERROR 且 detail 保留 judge exit <code> 与 stderr 摘要；exit 0 路径不变
- 96ef8f2 feat(loop): AC-M6-2 同错误指纹熔断——TOOL_ERROR_FUSE_LIMIT=3 同指纹连击在信封全量后 raise FuseTrigger，cli 走 crash 家族收尾（revert 未评分写+ledger crash+calibration realized=crash）+goal 暂停 tool_error_fuse+退出码 2；异指纹/成功信封重置，阈值内恢复不触发；补提 TASK-1 变异与门禁证据日志（r1 遗留 tmp/m6-t1-*）
- 4db0d68 feat(loop): AC-M6-1 同 id 重复工具调用归一——identical 重放组单次 dispatch+信封复用，冲突组（同 id 名/参不一致）零 dispatch 统一 duplicate_tool_call_conflict error 信封

## 你接下来做的三件事

1. 自验:对上面每个可追认行,按「自验路径」抽查;
2. 追认或打回(在交互会话里说,会话会先结构化确认再执行):
   - 追认:`python autopilot.py ratify --root C:\fengjunhuii\mloop\mloop --rows <行号,如 1> --confirm`
   - 打回:`python autopilot.py ratify --root C:\fengjunhuii\mloop\mloop --reject <行号> --reason "<原因>" --confirm`
3. 打回的行:重新授权该行(`python authorize.py create --root C:\fengjunhuii\mloop\mloop --branch main --rows <行号> …`)
   后 `python autopilot.py run --root C:\fengjunhuii\mloop\mloop`,或直接走 dev-loop 返工。

授权时你说的是:「用户原话(2027-01-02)：『可以』——批准 docs/research/mloop-improvement-survey-r1.md §3 建议落点立项开工（D-19：AC-M6-1 同 id 重复工具调用归一/AC-M6-2 同错 N 连击熔断/AC-M6-3 judge parse-first/AC-M6-4 compare 四级判定/AC-M6-5 自定义模板装载面+rubric）。沿用既有委托：『委托专家评审连续推进』『每行初审后 push』。范围=AC-M6-1..5+任务包 docs/tasks/M6-hardening-tasks.md 6 TASK；本包零付费调用（paid 0：全离线 FakeProvider）」
