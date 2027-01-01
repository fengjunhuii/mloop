# 第 1 行 机器验收初审(run autopilot-20270101-115455,第 1 次)

结论: PASS

AC 总数: 4

## 逐条验收

| AC | 结果 | 证据 | 备注 |
|---|---|---|---|
| AC-M0-1 | PASS | `git status` 干净(main);`git show --stat 8e67f0f` 含 src/mloop/、tests/、.github/workflows/ci.yml;本地 `ls` 现存 | 仓库独立 git 仓、三目录骨架在根提交与 HEAD 均在 |
| AC-M0-2 | PASS | gh 独立核实 run 53084212858:gate (windows-latest) success 2m7s + gate (ubuntu-latest) success，两腿均跑 `python scripts/gate.py`；本人复跑本地 gate：312 passed + ruff clean + mypy clean → gate PASSED | workflow 矩阵 [windows-latest, ubuntu-latest] 与规格同；绿跑落在 commit 601d401（M0 期计费 blocked，人解除链+D-13 认可），该 run 总 conclusion=failure 仅由 g3-timing(ubuntu) 腿致，属行 3 AC-M2-2 作业、不在本条「pytest+ruff+mypy 两 job」口径 |
| AC-M0-3 | PASS | THIRD_PARTY.md 存在（登记零第三方+dev 工具）；LICENSE 为 Apache License Version 2.0 全文（grep 命中）；docs/adr/0001-route.md、0002-tech-stack.md、0003-license.md 三篇实文存在且自根提交零改动 | `ls`+`grep` 断言口径满足 |
| AC-M0-4 | PASS | pyproject.toml 第 11 行 `dependencies = []`（dev extras=pytest/ruff/mypy 属允许 dev 依赖）；tests/test_zero_deps.py（fresh subprocess + sys.stdlib_module_names 过滤断言为空）本人实跑 PASSED；该测试随 gate 进 CI 双腿全绿 | run_smoke `import mloop` → 0.0.1 亦通过 |

## 范围漂移

- 无（行 1 交付 = 仓库根提交 8e67f0f，18 个文件全部为规格骨架所需：pyproject/src/tests/CI/LICENSE/THIRD_PARTY/三 ADR/README/.gitignore/.harness profile/阶段笔记，无规格外功能、无验收条目改写、无新增运行时依赖）
- 8e67f0f 之后的提交属行 2/3 范围（按大纲各自 SHA 与评审记录，本行不重验）；M0 核心产物（LICENSE/THIRD_PARTY/三 ADR/test_zero_deps/test_version）自根提交零改动；ci.yml 增 g3-timing 作业、pyproject 增入口与 package-data、gate.py 增 ruff scripts 目录，均属后续行规格内增改

## 返工核对

- 不适用（返工依据=无）

## 盲区

- AC-M0-2 的 CI 绿证据产生在 commit 601d401（M2 期树）而非 M0 根提交——M0 期 workflow 因 GitHub 计费 blocked 从未实跑，按 ROADMAP 行 1 人解除记录与 D-13 口径判定成立；严格意义上「M0 当时树上」的双平台绿未发生，属已裁定接受的证据时点偏差
- 任务输入所列验收包 docs/phases/phase_01_package.md 不存在；M0 实际证据载体为 docs/phases/phase_00_skeleton.md（AC 对账 4 行）+ ROADMAP 行 1 证据列，四条 AC 均有独立可复核证据，不影响判罚，记录在案
- run_smoke 仅为 import+版本输出（M0 无 CLI，phase notes §3 已声明裁剪；行为级冒烟自 M1 起）
- phase notes 称执行者曾对 test_zero_deps 做变异抽查（初版被打红后修正）；规格未将变异检查派给本初审，未复做；现行测试为 fresh subprocess 断言、逻辑直观，且变异检查留档要求（写克隆外日志、禁 git restore）本行不触发
- run 53084212858 中 g3-timing(ubuntu) failure 及其后续 windows-latest 绿读数，归行 3（AC-M2-2/D-13）复核，本行不判

## 红线扫描

- 无（根提交全文 grep api_key/secret/passw/token 零命中；.gitignore 覆盖 .env/缓存/.harness/autopilot/；18 文件全部为新增骨架、无删除、无缓存/日志杂物混入；M0 测试无 fixture、不涉真实数据目录；后续行提交的 tmp/ 证据日志为大纲显式引用的留档策略，属行 2/3 范围不计入本行）

## 返工清单

- 无
