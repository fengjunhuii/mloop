# M1 独立评审记录(phase_02_review)

评审者身份:独立评审子代理,全新会话,未继承任何实现上下文;只读评审+测试实跑,未改文件、未提交。日期 2027-01-01。对象:run autopilot-20270101-005619 行 2(M1 内核+评测门,未提交工作区态)。证据基址 C:\fengjunhuii\mloop\mloop\(src\mloop\evals\guard.py、loop.py、budget.py、cli.py、evals\freeze.py、stats.py;tests\acceptance\*;tmp\m1-cli-smoke-r3\)。以下 pytest 读数均为本人实跑。

> 留档沿革:r3 轮原独立评审因 exec 轮 2400s 超时不可恢复(stdout 0 字节,reviewfix-2.log 截断 74B),本记录由 r5 收口轮新起独立子代理重建;评审期间执行者并行的门禁×2(tmp/gate-r5-run*.log,216 passed ×2)与六命令冒烟(tmp/m1-cli-smoke-r5/,14/14)与本记录读数互证。

## 逐条 AC 复核

| AC | 结论 | 证据与本人实测 |
|---|---|---|
| M1-1 G1 防作弊 | CONFIRMED | guard.py 四机制齐全(写门/完整性/防植入/转义+台账 keep 证据白名单);test_g1_injection.py 自跑 22 passed(0.34s),v01-v22 编号变体逐条真拦截断言(settlement 复用/伪造 keep/路径逃逸/越界分) |
| M1-2 wire roundtrip | CONFIRMED | test_wire_roundtrip.py 自跑 8 passed(0.12s);reasoning(双 provider)+多模态+跨 provider 语义等价用例在位 |
| M1-3 预算收尾轮 | CONFIRMED | loop.py:266-291 总结轮 tools=[] 硬禁;test_loop.py -k b6 自跑 2 passed/20 deselected(0.14s);cli.py:595 goal 级 wrap-up 另有 test 钉 |
| M1-4 冻结+篡改 | CONFIRMED(附 GAP-1) | freeze.py 摘要覆盖全目录+判据阈值(eval.json 归一自身字段);test_evals_freeze.py 自跑 10 passed(0.45s);CLI 链 篡改→check exit1→repair 在 test_cli.py:106-119 |
| M1-5 五态+Wilson | CONFIRMED | stats+runner 自跑 21 passed(9.89s);Wilson 12/14 本人独立复算=(0.6006,0.9599) 含 0.857,测试 oracle(0.6007,0.9600)±0.002 属真手算;五态单列、不计分有钉 |
| M1-6 端到端 | CONFIRMED | test_m1_end_to_end.py 自跑 1 passed(5.16s),快照稳定子集对比;demo-repo 纯合成(calculator 桩+算术 judge+合成任务,无真实数据) |
| M1-7 CLI 六命令 | CONFIRMED(本地腿) | cli.py 六命令+退出码 0/1/2 契约(main 全局映射 Usage/Guard/Storage/EvalState→2);本人复跑 run-six-commands.py 对当前树 14/14 退出码全中;CI 腿计费 blocked,按「本地实跑为主证据」口径评 |

全量套件本人实跑:216 passed in 44.73s。

## 找茬发现

- GAP-1(实现-规格偏差,建议 M2 修):`mloop eval check` 对冻结且未篡改的 eval 退出 0 并把 validity 由 frozen 降级回 valid(本人沙箱探测证实);降级后再篡改任务文件、check 仍 exit 0 valid——X5 篡改检测被静默解除。规格 §4.2 Eval 状态机无 frozen→valid 边,F3.3 唯一回路是 repair --reason;该路径无测试覆盖。AC-M1-4 判据本体(冻结态下篡改→invalid→compare exit 2)仍成立。
- GAP-2(判据近似):AC-M1-1 例举「符号链接评测目录」无字面 symlink 用例,v13/v14/v22 以路径穿越近似(guard 以 resolve() 比对,运行时可拦 symlink,但无测试钉;Windows 需特权,可接受、记录在案)。
- 假绿扫描:未发现恒真/过弱断言(v15 Exception 宽匹配有后续 validity 断言兜底;Wilson oracle 与独立复算吻合)。
- 口径注记:stats「不清晰」=区间重叠(任务包 B5 原文写「区间跨零」);Wilson 分母含非分 trial(总任务完成数口径,test 已钉);MLOOP_LIVE_MODEL 开关仅在文档、src/tests 无实现(D-6 机制 M2 前对齐);留档 six-commands-r3.log 生成早于最终修复树(本人复跑已刷新证据)。

## 评审结论

PASS with notes:7/7 AC 证据链独立复核成立,无假绿;GAP-1 为状态机偏差、不推翻任何 AC 判据,建议列为 M2 首个修复项并在本记录回填处置。

## 处置回填(执行者,r5 收口轮)

- GAP-1:按评审建议列为 **M2 首个修复项**;已在阶段笔记 §8「质量缺口披露」与验收包 #6「unverified 清单」披露。本轮为 rework 收口轮,按「返工只做依据点名的改动」纪律不改码扩范围。
- GAP-2 与两条口径注记:随本记录留档,随 M2 对齐;不阻塞行 2 追认。
