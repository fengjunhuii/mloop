# 第 7 行 机器验收初审(run autopilot-20270102-174544,第 1 次)

结论: PASS

AC 总数: 5

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-1 | PASS | tests/test_loop_dedup.py(9/9 passed); 独立内存黑盒探针(键序无关 JSON 深等值/三元冲突组/错误重放不双计熔断/双 wire 校验全过); src/mloop/loop.py:110-145,316-415 | 同 id 同名同参单次 dispatch 并复用信封,冲突组零 dispatch 统一收 duplicate_tool_call_conflict 且循环继续自愈,对话历史 1:1 唯一 wire 配对,零 LLM 判定确定性 |
| AC-2 | PASS | tests/test_loop_fuse.py(9/9 passed); 独立内存黑盒探针(异 error_type 重置/独立 run 隔离/TOOL_ERROR_FUSE_LIMIT=3); src/mloop/loop.py:71-96,385-432; src/mloop/cli.py:959-999,1180-1181; src/mloop/storage.py:32 | 同一 run 内连续同指纹 3 错在完成批内 envelope-all 后抛 FuseTrigger,CLI 走 crash 家族收尾(回滚未评分写+ledger crash+calibration 不计分+用量记账+审计+pause_reason=tool_error_fuse+exit 2),异错与成功均重置 |
| AC-3 | PASS | tests/test_judge_parse_first.py(8/8 passed); tests/test_evals_runner.py(全量 gate 通过); 独立黑盒探针(非零退出 NaN/Infinity/非 dict JSON/多行日志尾行 verdict 均通过); src/mloop/evals/runner.py:196-293 | 非零退出先解析 stdout verdict JSON,合法 SCORED/RUNTIME_FAILURE/UNSCORED 语义不变,非法回退 EVALUATOR_ERROR 且 detail 保留 judge exit 码与诊断详情,exit 0 路径不变 |
| AC-4 | PASS | tests/test_evals_stats.py(14/14 passed); tests/acceptance/test_m1_end_to_end.py(全量 gate 通过); m3_smoke.py 实跑 verdict_level=leaning; 独立内存黑盒探针(10/9 任务阈值与小样本重叠/双空边界); src/mloop/evals/stats.py:22-40,143-173,211,234-235; src/mloop/cli.py:1216-1255,1599-1601 | 四级 verdict_level(clear/leaning/too_close/no_evidence)均可离线构造,四级独立推荐文案互异,unclear 严格派生为 too_close 或 no_evidence,报告文本与人类输出同源含级别,退出码族 0/1/2 与 M1 快照零回退 |
| AC-5 | PASS | tests/test_templates_workspace.py(10/10 passed); tests/test_zero_deps.py(2/2 passed); docs/loop-authoring.md 示例实测过 validate_template; 独立黑盒探针(--json goal new 非法模板 exit 2 含路径); src/mloop/assets/__init__.py; src/mloop/budget.py:74,99-102; src/mloop/cli.py:427-457,795-826,869-871; src/mloop/projection.py | 工作区 templates/*.json 优先并覆盖包内(非法失败关闭不回退),过同源 X13 五要素机检且报错含文件路径,单源扫描防穿越与逃逸,纯 json.loads 零代码执行,配套 docs/loop-authoring.md 含五要素/7 条反模式/checklist 与 direction=down 阈值端到端生效 |

附独立复跑全量门禁与冒烟验证: `python scripts/gate.py` 469 passed in 594.06s + ruff All checks passed + mypy 40 source files 0 issues(gate PASSED, exit 0); `python -I scripts/m3_smoke.py` 17/17 exit 0; `python -I scripts/m2_smoke.py` 24/24 exit 0; 复核后 `git status --short` 干净无副作用。

## 范围漂移

- 无(核查 `b5d0c44..54da078`: `b5d0c44..64e6042` 为行 6 M5 收口/真机腿/门 2/人追认/v0.2.0 release/调研与 M6 立项; `64e6042..54da078` 全部改动收敛于 AC-M6-1..5、独立评审 F-1..F-9/F-11 修复及阶段收口文档与留档; 无规格外功能、无被改写的既有验收条目、无新增运行时或 dev 依赖、看板与 MCP 零新增写路径或工具)

## 返工核对

- 不适用

## 盲区

- 规格文本跨节未同步(执行者已披露为 F-10 / 验收包 #6②/#8③): `docs/specs/mloop.md:111,131` 中 `pause_reason` 枚举仍列四值,未同步写入 AC-M6-2 新增的 `tool_error_fuse`(`src/mloop/storage.py:32` 已扩为五值;因无人值守禁改规格留人追认同步)
- 真实 OS 符号链接逃逸分支未在 Windows 非提权环境实建(`os.symlink` 报 `WinError 1314`),仅通过 `Path.resolve` monkeypatch 模拟与代码路径审查验证
- 真实远端付费 LLM 与 Anthropic/OpenAI HTTP 调用未测(D-6 离线范围,通过 FakeModelClient 配合真实 `request_to_wire` 序列化器离线验证)
- 运行期工作区模板事后损坏处置未在规格明文约定: `src/mloop/cli.py:795-798` 捕获 `TemplateError` 回退默认 `termination`/`direction="up"`(既有 M3 契约),是否收紧为硬拒留验收包 #8⑦ 人裁定
- 文档微瑕: `docs/phases/phase_07_notes.md:77` 将 `tests/test_evals_stats.py` 记为 16 用例,实际为 14 用例(11 旧 + 3 新;M6 五文件专项 50 用例与全量 469 用例实跑总数均准确)

## 红线扫描

- 无(正则扫描 `64e6042..HEAD` 全部 5144 新增行零密钥命中且 `tmp/secrets-audit-m6-t6-r2.log` exit 0; 无触碰真实数据或凭证目录; fixture 未用真实用户文件; 零删除用户文件; 无 `.gitignore` 外杂物误提交)

## 返工清单

- 无
